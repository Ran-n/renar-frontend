/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.830927
+ Revised: 	2026/12/25 02:50:50.293008
*/

//! The signed-in reader's session, for as long as its screens are open: checked while the first screen already loads,
//! then kept up to date by the server's news.

use dioxus::prelude::*;
use futures_util::StreamExt;
use futures_util::future::join;
use renar_platform_api::{Api, Event};
use renar_ui_auth::{ended, kept_account, refresh};
use renar_ui_shared::{Account, Change, Changes, Nav, Screen};
use renar_ui_stats::{BadgeCards, BadgeQueue};

/// Whether this is the check the session starts with.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Check {
    First,
    Later,
}

/// Runs the session. Signing out takes it away, and the open connection with it.
#[component]
pub fn Session() -> Element {
    use_future(|| async {
        let api = consume_context::<Api>();
        let (news, mut heard) = futures_channel::mpsc::unbounded();
        recall();
        let following = async {
            check_account(&api, Check::First).await;
            while let Some(event) = heard.next().await {
                act_on(event, &api).await;
            }
        };
        let listening = async {
            api.listen(move |event| drop(news.unbounded_send(event)))
                .await;
        };
        join(listening, following).await;
        check_account(&api, Check::Later).await; // the server refused the session
    });
    rsx! { BadgeCards {} }
}

/// Until the server answers, the account is as it last said.
fn recall() {
    let account = consume_context::<Account>();
    if account.now().is_none() {
        account.set(kept_account());
    }
}

/// Brings this device up to date with one of the server's events.
async fn act_on(event: Event, api: &Api) {
    let own_echo = matches!(event, Event::Library | Event::Comments) && api.wrote_recently();
    if own_echo {
        return;
    }
    let changes = consume_context::<Changes>();
    match event {
        Event::Settings | Event::Returned => check_account(api, Check::Later).await,
        Event::Library | Event::Notifications | Event::Comments => changes.note(Change::Everything),
        Event::Reconnected => {
            check_account(api, Check::Later).await;
            changes.note(Change::Everything);
        }
        Event::Badge => consume_context::<BadgeQueue>().check(),
    }
}

/// Asks the server who is signed in: a refused session goes to signing in, and the account's language and theme are taken
/// over. An unreachable server changes nothing.
async fn check_account(api: &Api, check: Check) {
    match refresh(api).await {
        Ok((user, other_language)) => {
            if other_language {
                consume_context::<Changes>().note(Change::Everything); // titles are in the reader's language
            }
            if check == Check::First && !user.has_seen_welcome {
                consume_context::<Nav>().go(Screen::Welcome);
            }
        }
        Err(error) if ended(&error) => {}
        Err(error) => tracing::warn!(%error, "could not check the session"),
    }
}
