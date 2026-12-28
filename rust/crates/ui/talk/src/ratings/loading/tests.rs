/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:27:31.725282
+ Revised: 	2026/12/28 09:27:31.725282
*/

//! Answers about the reader's own watches that come late.

use std::sync::atomic::{AtomicBool, AtomicI32, Ordering};
use std::sync::{Arc, Mutex};
use std::thread;
use std::time::Duration;

use dioxus::prelude::*;
use renar_model_api::{Kind, Ratings};
use renar_platform_api::{Api, ApiError, Thread, TitleRef};
use renar_ui_shared::testing::{live, serve, use_app_on};
use renar_ui_shared::write_entry;

use super::super::store::{Rated, use_rated};

/// How long a late answer gets to do harm.
const WHILE: Duration = Duration::from_millis(300);

/// A server that says how often it was asked where a number goes, and whose first answers wait for the test.
#[derive(Clone, Default)]
struct Slow {
    watched: Arc<AtomicI32>,
    ratings: Arc<AtomicI32>,
    lets_go: Arc<AtomicBool>,
    /// The first answers that went out.
    late: Arc<Mutex<u32>>,
}

impl Slow {
    fn answer(&self, asked: &str) -> (u16, String) {
        let is_watched = asked == "GET /media/7/episodes";
        if !is_watched && !asked.starts_with("GET /media/ratings") {
            return (404, "{}".into());
        }
        let asked = if is_watched {
            &self.watched
        } else {
            &self.ratings
        };
        let number = asked.fetch_add(1, Ordering::SeqCst) + 1;
        while number == 1 && !self.lets_go.load(Ordering::SeqCst) {
            thread::sleep(Duration::from_millis(5));
        }
        if number == 1 {
            *self.late.lock().expect("whole") += 1;
        }
        let body = if is_watched {
            format!(
                r#"{{"rated_episodes": 0, "rewatch_count": {number}, "item_status": "completed", "item_episodes_watched": 0}}"#
            )
        } else {
            format!(r#"{{"average": {number}, "count": 1}}"#)
        };
        (200, body)
    }

    fn asked(&self) -> (i32, i32) {
        let count = |of: &AtomicI32| of.load(Ordering::SeqCst);
        (count(&self.watched), count(&self.ratings))
    }

    fn let_go(&self) {
        self.lets_go.store(true, Ordering::SeqCst);
    }
}

#[component]
fn Film(server: String) -> Element {
    use_app_on(&server);
    let title = TitleRef {
        kind: Kind::Film,
        id: Some(1),
        name: "Winter Meridian".into(),
    };
    let film = Thread {
        title,
        episode: None,
    };
    let rated = use_rated(&film, None);
    use_context_provider(|| rated);
    rsx! {}
}

/// The ratings of a film in the library, whose first answers are on their way.
async fn film(slow: &Slow) -> (VirtualDom, Rated) {
    let answers = slow.clone();
    let server = serve(move |asked| answers.answer(asked));
    let mut dom = VirtualDom::new_with_props(Film, FilmProps { server });
    dom.rebuild_in_place();
    let rated = dom.in_scope(ScopeId::APP, || {
        let rated = consume_context::<Rated>();
        rated.take_entry(Some(7), None);
        rated
    });
    live(&mut dom, |_| slow.asked() == (1, 1)).await;
    (dom, rated)
}

fn again(dom: &VirtualDom, rated: &Rated) -> Option<i32> {
    dom.in_scope(ScopeId::APP, || *rated.again.peek())
}

/// The older of two answers came last, and the count and the average went back.
#[tokio::test]
async fn an_answer_to_an_older_question_changes_nothing() {
    let slow = Slow::default();
    let (mut dom, rated) = film(&slow).await;
    dom.in_scope(ScopeId::APP, || {
        spawn(async move {
            let api = consume_context::<Api>();
            // after a write of anything a read no longer shares the answer of the same one before
            drop(api.read_all_notifications().await);
            rated.load_mine();
            rated.load_renar();
        });
    });
    let average = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || {
            let Ratings { average, .. } = *rated.renar.peek();
            average
        })
    };
    let newer = |dom: &VirtualDom| again(dom, &rated) == Some(2) && average(dom) == Some(2);
    live(&mut dom, newer).await;
    slow.let_go();
    live(&mut dom, |_| *slow.late.lock().expect("whole") == 2).await;
    let rested = tokio::time::Instant::now() + WHILE;
    live(&mut dom, |_| tokio::time::Instant::now() >= rested).await;
    assert_eq!((again(&dom, &rated), average(&dom)), (Some(2), Some(2)));
}

/// It was asked before the reader's write, and the write changed what it says.
#[tokio::test]
async fn an_answer_from_before_a_write_is_asked_for_again() {
    let slow = Slow::default();
    let (mut dom, rated) = film(&slow).await;
    let written = dom.in_scope(ScopeId::APP, || {
        let mut written = Signal::new(false);
        let writing = write_entry(7, async { Ok::<_, ApiError>(()) }, |()| None);
        spawn(async move {
            writing.await.expect("written");
            written.set(true);
        });
        written
    });
    live(&mut dom, |dom| {
        dom.in_scope(ScopeId::APP, || *written.peek())
    })
    .await;
    slow.let_go();
    live(&mut dom, |dom| again(dom, &rated).is_some()).await;
    assert_eq!(again(&dom, &rated), Some(2));
}
