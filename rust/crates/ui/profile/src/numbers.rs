/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.004383
+ Revised: 	2026/12/25 10:20:09.883350
*/

//! What the profile asks the server for: the account again, the numbers under the name, and the server's version.

use dioxus::prelude::*;
use futures_util::future::{join, join3};
use renar_model_api::{PublicUser, Stats, User};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_shared::{Account, use_words};

use crate::account::refresh;
use crate::wording::watch_time;

/// What the server said of its version.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum ServerVersion {
    /// This one.
    Is(String),
    /// It couldn't be asked.
    Unavailable,
}

/// What has been answered so far.
#[derive(Clone, Copy, PartialEq)]
pub struct Numbers {
    stats: Signal<Option<Stats>>,
    social: Signal<Option<PublicUser>>,
    /// The server's version; `None` until it answered.
    pub server: Signal<Option<ServerVersion>>,
    /// The account couldn't be loaded, and nothing is known of it.
    pub failed: Signal<bool>,
    /// Counts the loads: an older one that answers late is dropped.
    loads: Signal<u32>,
}

/// Nothing answered yet.
pub fn use_numbers() -> Numbers {
    Numbers {
        stats: use_signal(|| None),
        social: use_signal(|| None),
        server: use_signal(|| None),
        failed: use_signal(|| false),
        loads: use_signal(|| 0),
    }
}

/// `answer`, or `None` once what went wrong is in the log: the profile shows without it.
fn or_none<T>(answer: Result<T, ApiError>, what: &'static str) -> Option<T> {
    answer
        .inspect_err(|error| tracing::warn!(%error, what, "a part of the profile didn't load"))
        .ok()
}

impl Numbers {
    /// Asks for everything at once. What is on screen stays until the answers come.
    pub fn load(mut self) {
        let load = *self.loads.peek() + 1;
        self.loads.set(load);
        self.failed.set(false);
        spawn(async move {
            let api = consume_context::<Api>();
            let known = consume_context::<Account>().now().map(|user| user.id);
            let ((account, social), stats, server) = join3(
                join(refresh(), social(&api, known)),
                api.stats(None),
                api.server(),
            )
            .await;
            if *self.loads.peek() != load {
                return;
            }
            match account {
                Err(error) if ended(&error) => return,
                Err(error) => self.account_failed(&error),
                Ok(()) => {}
            }
            self.take(
                or_none(stats, "stats"),
                social.or(self.first_social(&api, known).await),
            );
            let version = or_none(server, "server").map(|server| server.version);
            self.server.set(Some(
                version.map_or(ServerVersion::Unavailable, ServerVersion::Is),
            ));
        });
    }

    fn account_failed(mut self, error: &ApiError) {
        tracing::warn!(%error, "the profile didn't load");
        let nobody = consume_context::<Account>().now().is_none();
        self.failed.set(nobody);
    }

    /// The counters, when who the reader is was only just answered.
    async fn first_social(self, api: &Api, known: Option<i64>) -> Option<PublicUser> {
        let id = consume_context::<Account>().now()?.id;
        if known == Some(id) {
            return None;
        }
        social(api, Some(id)).await
    }

    fn take(mut self, stats: Option<Stats>, social: Option<PublicUser>) {
        if stats.is_some() {
            self.stats.set(stats);
        }
        if social.is_some() {
            self.social.set(social);
        }
    }
}

async fn social(api: &Api, user: Option<i64>) -> Option<PublicUser> {
    or_none(api.user(user?).await, "followers")
}

/// The row of numbers, with those known.
#[component]
pub fn NumbersRow(numbers: Numbers, user: User) -> Element {
    let words = use_words();
    let stats = numbers.stats.read();
    let social = numbers.social.read();
    let social = social.as_ref().filter(|social| social.id == user.id);
    if stats.is_none() && social.is_none() {
        return rsx! {};
    }
    rsx! {
        div { class: "profile-numbers",
            if let Some(stats) = &*stats {
                Number { value: "{stats.total_items}", label: "Saved" }
                Number { value: watch_time(stats.total_watch_minutes, words.lang()), label: "Watched" }
            }
            if let Some(social) = social {
                Number { value: "{social.followers}", label: "Followers" }
                Number { value: "{social.following}", label: "Following" }
            }
        }
    }
}

#[component]
fn Number(value: String, label: &'static str) -> Element {
    let words = use_words();
    rsx! {
        div {
            b { {value} }
            small { {words.tr(label)} }
        }
    }
}
