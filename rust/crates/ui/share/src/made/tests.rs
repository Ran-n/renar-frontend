/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 08:39:20.765255
+ Revised: 	2026/12/28 08:39:20.765255
*/

//! What the sheet waits for, and grades that couldn't be loaded.

use std::cell::Cell;
use std::rc::Rc;

use dioxus::prelude::*;
use renar_share::{GridCard, TitleCard};
use renar_ui_shared::Toasts;
use renar_ui_shared::testing::{settle, use_app};

use super::{Came, Made, Name, Picks, Pictures, use_made};
use crate::asked::{About, Asked, Card, First};
use crate::choices::{Choices, Picture};
use crate::grades::{GradesOf, SeriesGrades, Whose};

/// Whose grades come, each time they are asked for.
type Answers = Rc<Cell<Option<&'static [&'static str]>>>;

fn asked(answers: Answers) -> Asked {
    let whose = ["own", "renar"].map(|key| Whose { key, name: key });
    let load = move || {
        let came = answers.get().map(|came| {
            let grids = came.iter().map(|key| (*key, (GridCard::default(), vec![])));
            grids.collect::<SeriesGrades>()
        });
        Box::pin(std::future::ready(came)) as _
    };
    Asked {
        card: Card::Title(TitleCard::default()),
        about: About::default(),
        grades: Some(GradesOf::new(whose.into(), "renar", load)),
        first: First::Grades,
    }
}

/// A sheet open on the grid of Renar's grades, where `answers` come.
fn sheet(answers: &Answers) -> (VirtualDom, Made, Picks) {
    fn app() -> Element {
        use_app();
        let asked = use_hook(|| Rc::new(asked(consume_context::<Answers>())));
        let picks = Picks {
            choices: use_signal(|| Choices::default().with_picture(Picture::Grades)),
            name: use_signal(|| Name::Ours),
            whose: use_signal(|| "renar"),
        };
        let made = use_made(&asked, picks);
        use_context_provider(|| (made, picks));
        rsx! {}
    }
    let mut dom = VirtualDom::new(app).with_root_context(answers.clone());
    dom.rebuild_in_place();
    settle(&mut dom);
    let (made, picks) = dom.in_scope(ScopeId::APP, consume_context::<(Made, Picks)>);
    (dom, made, picks)
}

/// The sheet waited for them forever, with nothing to press but the other choices.
#[test]
fn grades_that_did_not_come_are_asked_for_again_and_the_others_can_go() {
    let answers = Answers::new(Cell::new(Some(&["own"])));
    let (mut dom, made, mut picks) = sheet(&answers);
    let lacks =
        |dom: &VirtualDom| dom.in_scope(ScopeId::APP, || (made.lacks_grades(), made.is_waiting()));
    assert_eq!(lacks(&dom), (true, false), "Renar's failed");
    dom.in_scope(ScopeId::APP, || picks.whose.set("own"));
    settle(&mut dom);
    assert!(!lacks(&dom).0, "the reader's own are there");
    dom.in_scope(ScopeId::APP, || picks.whose.set("renar"));
    settle(&mut dom);
    for (answer, still_lacks) in [(None, true), (Some(&["renar"][..]), false)] {
        answers.set(answer);
        dom.in_scope(ScopeId::APP, || made.load_again());
        settle(&mut dom);
        assert_eq!(lacks(&dom).0, still_lacks);
    }
    dom.in_scope(ScopeId::APP, || picks.whose.set("own"));
    settle(&mut dom);
    assert!(!lacks(&dom).0, "they stay when only the others came");
}

#[test]
fn without_any_grades_the_reader_is_told_and_the_poster_is_back() {
    let (dom, _, picks) = sheet(&Answers::new(Cell::new(None)));
    dom.in_scope(ScopeId::APP, || {
        assert_eq!(picks.choices.peek().picture, Picture::Poster);
        let said = consume_context::<Toasts>().now();
        assert_eq!(said.as_deref(), Some("Could not load episode grades"));
    });
}

#[test]
fn a_choice_waits_only_for_the_pictures_it_shows() {
    fn app() -> Element {
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    dom.in_scope(ScopeId::APP, || {
        let mut pictures = Pictures {
            poster: Signal::new(None),
            backdrop: Signal::new(None),
        };
        let waits = |pictures: Pictures| {
            Picture::ALL.map(|picture| (picture, pictures.art(picture).is_none()))
        };
        for (picture, waits) in waits(pictures) {
            assert_eq!(waits, picture != Picture::Without, "{picture:?}");
        }
        pictures.poster.set(Some(Came(Some(vec![1]))));
        for (picture, waits) in waits(pictures) {
            let is_large = matches!(picture, Picture::Header | Picture::Grades);
            assert_eq!(waits, is_large, "{picture:?}");
        }
        pictures.backdrop.set(Some(Came(None))); // it couldn't be had: a stand-in is drawn
        assert!(waits(pictures).iter().all(|(_, waits)| !waits));
    });
}
