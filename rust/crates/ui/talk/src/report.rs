/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.635291
+ Revised: 	2026/12/25 10:20:10.523193
*/

//! Reporting to the moderators. It is undone the same way it is done, so nothing is asked first.

use dioxus::prelude::*;
use renar_platform_api::{Api, Mark, Post};
use renar_ui_shared::{Dialog, Icon, Symbol, Toasts, Words, use_words};

use crate::failure::complain_of_post;
use crate::home::see_through;

/// What was reported, a text to translate.
const fn reported_text(post: Post) -> &'static str {
    match post {
        Post::Comment(_) => "Comment reported",
        Post::Review(_) => "Review reported",
        Post::Profile(_) => "Profile reported",
    }
}

const fn block_text(post: Post) -> &'static str {
    match post {
        Post::Comment(_) | Post::Review(_) => "Block author",
        Post::Profile(_) => "Block",
    }
}

/// Whether the reader reported something.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Reported {
    /// They did.
    Yes,
    /// They didn't, or took it back.
    No,
}

impl From<bool> for Reported {
    fn from(reported: bool) -> Self {
        if reported { Self::Yes } else { Self::No }
    }
}

impl From<Reported> for bool {
    fn from(reported: Reported) -> Self {
        reported == Reported::Yes
    }
}

/// Reports `post`, or takes the report back, and says so. The new state; `None` when it stays as it was.
async fn switch(post: Post, reported: Reported) -> Option<Reported> {
    let (api, words) = (consume_context::<Api>(), consume_context::<Words>());
    let call = async move {
        match reported {
            Reported::Yes => api.unmark(post, Mark::Report).await,
            Reported::No => api.mark(post, Mark::Report).await,
        }
    };
    if let Err(error) = see_through(call).await? {
        complain_of_post(&error);
        return None;
    }
    let (done, now) = match reported {
        Reported::Yes => ("Report removed", Reported::No),
        Reported::No => (reported_text(post), Reported::Yes),
    };
    consume_context::<Toasts>().say(words.tr(done));
    Some(now)
}

/// The menu of something somebody else wrote, or of their profile. "Report" (or "Unreport", when it is `reported`) is
/// sent at once; `onreported` gets the new state. `onblock` adds the way to [`BlockDialog`](crate::BlockDialog), which
/// the caller draws in this one's place. `onclose` runs last: until then a report is on its way and the menu, already
/// out of sight, must stay drawn.
#[component]
pub fn ReportDialog(
    post: Post,
    reported: bool,
    onreported: EventHandler<Reported>,
    onclose: EventHandler,
    onblock: Option<EventHandler>,
) -> Element {
    let words = use_words();
    let mut sending = use_signal(|| false);
    let send = move |()| {
        sending.set(true); // the menu goes, and with it the way to send it twice
        spawn(async move {
            if let Some(now) = switch(post, reported.into()).await {
                onreported.call(now);
            }
            onclose.call(());
        });
    };
    if sending() {
        return rsx! {};
    }
    rsx! {
        Dialog {
            title: words.tr("More options"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
            },
            Options { post, reported, onsend: send, onblock }
        }
    }
}

#[component]
fn Options(
    post: Post,
    reported: bool,
    onsend: EventHandler,
    onblock: Option<EventHandler>,
) -> Element {
    let words = use_words();
    let (symbol, name) = if reported {
        (Symbol::Flag, words.tr("Unreport"))
    } else {
        (Symbol::FlagOutline, words.tr("Report"))
    };
    rsx! {
        div { class: "options",
            button { r#type: "button", onclick: move |_| onsend.call(()),
                Icon { symbol }
                span { {name} }
            }
            if let Some(onblock) = onblock {
                button { r#type: "button", onclick: move |_| onblock.call(()),
                    Icon { symbol: Symbol::Block }
                    span { {words.tr(block_text(post))} }
                }
            }
        }
    }
}
