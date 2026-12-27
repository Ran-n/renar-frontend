/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.830927
+ Revised: 	2026/12/25 14:19:39.576612
*/

//! The signed-in reader's session, for as long as its screens are open: checked while the first screen already loads,
//! then kept up to date by the server's news.

use dioxus::prelude::*;
use futures_util::StreamExt;
use futures_util::future::join;
use renar_platform_api::{Api, ApiError, Event};
use renar_platform_settings::Settings;
use renar_ui_auth::{SERVER, ended, kept_account, refresh};
use renar_ui_shared::{Account, Change, Changes, Nav, Screen, Toasts, Words};
use renar_ui_stats::{BadgeCards, BadgeQueue};

/// Whether this is the check the session starts with.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Check {
    First,
    Later,
}

/// What is said about a saved server this build may not talk to.
const REMOVED: &str = "A plain-http server address saved by an older version was removed: this app uses https servers only.";

/// Forgets a saved server that this build may not talk to, which an older version could save, and says so once. The
/// client never used it ([`Api::open`]).
pub fn use_saved_server() {
    let settings = use_context::<Settings>();
    let (toasts, words) = (use_context::<Toasts>(), use_context::<Words>());
    use_effect(move || {
        let saved = settings.get::<String>(SERVER);
        if saved.is_some_and(|address| !Api::may_use(&address)) {
            settings.remove(SERVER);
            toasts.say(words.tr(REMOVED));
        }
    });
}

/// What came of asking the server.
#[derive(Clone, Copy, PartialEq, Eq)]
enum Server {
    Answered,
    /// It can't be reached, or has nothing more to say to this session.
    Silent,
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
        Event::Settings | Event::Returned => {
            check_account(api, Check::Later).await;
        }
        Event::Library | Event::Notifications | Event::Comments => changes.note(Change::Everything),
        Event::Reconnected => {
            check_account(api, Check::Later).await;
            changes.note(Change::Everything);
        }
        Event::Unheard => catch_up(api).await,
        Event::Badge => consume_context::<BadgeQueue>().check(),
    }
}

/// Brings every screen up to date without the server's news, which didn't come. Offline they stay as they are: asking
/// would only fill them with complaints.
pub async fn catch_up(api: &Api) {
    if check_account(api, Check::Later).await == Server::Answered {
        api.note_caught_up();
        consume_context::<Changes>().note(Change::Everything);
    }
}

/// Asks the server who is signed in: a refused session goes to signing in, and the account's language and theme are
/// taken over. An unreachable server changes nothing, and the first check says so.
async fn check_account(api: &Api, check: Check) -> Server {
    match refresh(api).await {
        Ok((_, other_language)) => {
            if other_language {
                consume_context::<Changes>().note(Change::Everything); // titles are in the reader's language
            }
            if check == Check::First {
                welcome();
            }
            Server::Answered
        }
        Err(error) if ended(&error) => Server::Silent,
        Err(error) => {
            tracing::warn!(%error, "could not check the session");
            if check == Check::First {
                say_why(&error);
            }
            Server::Silent
        }
    }
}

/// Opens the tour for an account that hasn't seen it. One that is under way goes on: a new account starts with it.
fn welcome() {
    let (account, nav) = (consume_context::<Account>(), consume_context::<Nav>());
    let is_new = account.now().is_some_and(|user| !user.has_seen_welcome);
    if is_new && !nav.has(&Screen::Welcome) {
        nav.go(Screen::Welcome);
    }
}

fn say_why(error: &ApiError) {
    let mut layers = consume_context::<Nav>().layers().into_iter();
    let open = layers.find(|layer| layer.open).map(|layer| layer.screen);
    if let Some(line) = notice(error, open.as_ref()) {
        consume_context::<Toasts>().complain(consume_context::<Words>().tr(line));
    }
}

/// What the reader is told when the first check fails with `error` under the screen `open`. The library fails at the
/// same moment and says itself that the server is away; Home keeps trying for a while before it says anything.
fn notice(error: &ApiError, open: Option<&Screen>) -> Option<&'static str> {
    match error {
        ApiError::Unreachable | ApiError::Refused { status: 500.., .. } => {
            (open != Some(&Screen::Library)).then_some("Cannot reach server")
        }
        ApiError::Refused { status: 429, .. } => {
            Some("Too many attempts — please wait a moment and try again")
        }
        ApiError::Refused { status: 403, .. } => {
            Some("Access blocked — contact support if this persists")
        }
        _ => None,
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_model_api::User;
    use renar_platform_api::ApiError;
    use renar_ui_shared::testing::use_app;
    use renar_ui_shared::{Account, Nav, Screen};

    use super::{notice, welcome};

    fn refused(status: u16) -> ApiError {
        ApiError::Refused {
            status,
            detail: String::new(),
        }
    }

    /// The first check drew the tour afresh, back at its first step.
    #[test]
    fn a_tour_under_way_is_not_started_again() {
        fn app() -> Element {
            use_app();
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let (account, nav) = (consume_context::<Account>(), consume_context::<Nav>());
            // the only one built, with its number
            let open = || nav.layers().swap_remove(0);
            account.set(Some(User {
                has_seen_welcome: true,
                ..User::default()
            }));
            welcome();
            assert_eq!(open().screen, Screen::Library, "it was seen");
            account.set(Some(User::default()));
            welcome();
            let first = open();
            assert_eq!(first.screen, Screen::Welcome);
            welcome();
            assert_eq!(open(), first);
        });
    }

    #[test]
    fn a_start_without_the_server_is_said_once() {
        for error in [ApiError::Unreachable, refused(500), refused(503)] {
            let line = notice(&error, Some(&Screen::Home));
            assert_eq!(line, Some("Cannot reach server"));
            assert_eq!(notice(&error, Some(&Screen::Library)), None);
        }
    }

    #[test]
    fn a_blocked_reader_is_told_why_on_every_screen() {
        for open in [Screen::Home, Screen::Library] {
            let line = |status| notice(&refused(status), Some(&open)).unwrap_or_default();
            assert!(line(429).starts_with("Too many attempts"));
            assert!(line(403).starts_with("Access blocked"));
            assert_eq!(line(404), "");
        }
        assert_eq!(notice(&ApiError::Malformed, Some(&Screen::Home)), None);
    }
}
