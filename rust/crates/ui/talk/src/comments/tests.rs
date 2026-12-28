/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 12:03:42.758372
+ Revised: 	2026/12/28 12:37:32.171396
*/

//! What the reader does in a discussion while the server hasn't answered yet.

use std::sync::{Arc, Condvar, Mutex};

use dioxus::prelude::*;
use renar_model_api::Kind;
use renar_platform_api::{Mark, Thread, TitleRef};
use renar_platform_settings::Settings;
use renar_ui_shared::testing::{live, serve, told, use_app_on};

use super::rows::find;
use super::store::{Talk, use_talk};
use super::{Writer, use_given_ratings};
use crate::ratings::tell;
use crate::reactions::Press;

/// A comment, and the reply to it.
const ROOT: i64 = 1;
const REPLY: i64 = 2;

/// What was asked, and whether the answers to what isn't a question wait for the test.
#[derive(Default)]
struct Kept {
    asked: Vec<String>,
    is_shut: bool,
}

#[derive(Clone, Default)]
struct Server(Arc<(Mutex<Kept>, Condvar)>);

impl Server {
    fn change<T>(&self, change: impl FnOnce(&mut Kept) -> T) -> T {
        let changed = change(&mut self.0.0.lock().expect("whole"));
        self.0.1.notify_all();
        changed
    }

    fn open(&self) -> String {
        let there = self.clone();
        serve(move |asked| {
            there.change(|kept| kept.asked.push(asked.to_owned()));
            if asked.starts_with("GET") {
                return (200, format!("[{}]", comment(ROOT, &comment(REPLY, ""))));
            }
            let kept = there.0.0.lock().expect("whole");
            drop(
                there
                    .0
                    .1
                    .wait_while(kept, |kept| kept.is_shut)
                    .expect("whole"),
            );
            (200, comment(3, ""))
        })
    }

    /// What was sent, without the questions.
    fn sent(&self) -> Vec<String> {
        self.change(|kept| {
            let sent = kept.asked.iter().filter(|asked| !asked.starts_with("GET"));
            sent.cloned().collect()
        })
    }
}

fn comment(id: i64, replies: &str) -> String {
    format!(
        r#"{{"id": {id}, "user_id": 5, "username": "ana", "text": "Quiet", "created_at": "2026-01-01T00:00:00Z",
        "likes": 0, "dislikes": 0, "liked_by_me": false, "disliked_by_me": false, "mine": true, "author_rating": 70,
        "reported_by_me": false, "seen_by_author": false, "replies": [{replies}]}}"#
    )
}

fn thread() -> Thread {
    let title = TitleRef {
        kind: Kind::Film,
        id: Some(1),
        name: "Winter Meridian".into(),
    };
    Thread {
        title,
        episode: None,
    }
}

/// The reply, pressed twice as soon as it is drawn and hidden right after.
#[component]
fn Hidden(talk: Talk, onpressed: EventHandler) -> Element {
    use_hook(|| {
        talk.react(REPLY, Press::Give(Mark::Like));
        talk.react(REPLY, Press::Give(Mark::Dislike));
        onpressed.call(());
    });
    rsx! {}
}

/// Whether [`Hidden`] is drawn.
#[derive(Clone, Copy)]
struct Shows(Signal<bool>);

#[component]
fn App(server: String) -> Element {
    use_app_on(&server);
    use_context_provider(Settings::default);
    let talk = use_talk(&thread());
    use_context_provider(|| talk);
    let mut shows = use_context_provider(|| Shows(Signal::new(false)));
    rsx! {
        Writer { talk }
        if (shows.0)() {
            Hidden { talk, onpressed: move |()| shows.0.set(false) }
        }
    }
}

/// The discussion once its comments are there.
async fn opened(server: &Server) -> (VirtualDom, Talk) {
    let mut dom = VirtualDom::new_with_props(
        App,
        AppProps {
            server: server.open(),
        },
    );
    dom.rebuild_in_place();
    let talk = dom.in_scope(ScopeId::APP, consume_context::<Talk>);
    let is_there = |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || talk.rows.peek().is_some());
    live(&mut dom, is_there).await;
    (dom, talk)
}

/// The two pills sent a request each, in no order, and the answer was lost with the row.
#[tokio::test]
async fn a_reply_is_liked_once_also_when_it_is_hidden_before_the_answer() {
    let server = Server::default();
    let (mut dom, talk) = opened(&server).await;
    server.change(|kept| kept.is_shut = true);
    dom.in_scope(ScopeId::APP, || {
        consume_context::<Shows>().0.set(true);
    });
    live(&mut dom, |_| !server.sent().is_empty()).await;
    server.change(|kept| kept.is_shut = false);
    let liked = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || {
            let rows = talk.rows.peek();
            find(rows.as_deref().unwrap_or_default(), REPLY).map(|row| (row.liked_by_me, row.likes))
        })
    };
    live(&mut dom, |dom| liked(dom) == Some((true, 1))).await;
    assert_eq!(server.sent(), ["POST /comments/2/like"]);
}

/// A second comment sent before the first was there went nowhere, without a word.
#[tokio::test]
async fn nothing_can_be_posted_while_a_comment_is_on_its_way() {
    let server = Server::default();
    let (mut dom, talk) = opened(&server).await;
    server.change(|kept| kept.is_shut = true);
    let write = |dom: &VirtualDom, text: &str| {
        dom.in_scope(ScopeId::APP, || {
            talk.writing.type_text(text.to_owned());
            talk.send();
        });
    };
    write(&dom, "one");
    assert_eq!(told(&dom.render_immediate_to_vec(), "disabled"), ["true"]);
    write(&dom, "two");
    server.change(|kept| kept.is_shut = false);
    let is_free = |dom: &VirtualDom| {
        let job = crate::home::Job::Post(None);
        dom.in_scope(ScopeId::APP, || !talk.home.is_busy(job))
    };
    live(&mut dom, is_free).await;
    assert_eq!(server.sent().len(), 1);
    let left = dom.in_scope(ScopeId::APP, || talk.writing.text());
    assert_eq!(left, "two", "it is still in the box");
}

/// A discussion of a title that was rated here before.
#[component]
fn Rated(server: String) -> Element {
    use_app_on(&server);
    use_context_provider(Settings::default);
    use_hook(|| tell(&thread(), Some(80)));
    let talk = use_talk(&thread());
    use_given_ratings(&talk);
    use_context_provider(|| talk);
    rsx! {}
}

/// Another device has changed the rating since the last one given here.
#[tokio::test]
async fn only_a_rating_given_after_the_discussion_was_opened_is_put_on_its_comments() {
    let server = Server::default();
    let address = server.open();
    let mut dom = VirtualDom::new_with_props(Rated, RatedProps { server: address });
    dom.rebuild_in_place();
    let talk = dom.in_scope(ScopeId::APP, consume_context::<Talk>);
    let rated = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || {
            let rows = talk.rows.peek();
            find(rows.as_deref().unwrap_or_default(), ROOT).and_then(|row| row.author_rating)
        })
    };
    live(&mut dom, |dom| rated(dom).is_some()).await;
    assert_eq!(rated(&dom), Some(70), "the server's");
    dom.in_scope(ScopeId::APP, || tell(&thread(), Some(90)));
    live(&mut dom, |dom| rated(dom) == Some(90)).await;
    assert_eq!(server.change(|kept| kept.asked.len()), 1, "loaded once");
}
