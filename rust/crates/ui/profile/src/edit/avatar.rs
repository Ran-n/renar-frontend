/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:32.457293
+ Revised: 	2026/12/27 23:47:02.046873
*/

//! The reader's picture, and changing it.

use dioxus::prelude::*;
use renar_model_api::{CropBox, ProfileUpdate, User};
use renar_ui_auth::ended;
use renar_ui_shared::{Icon, Symbol, Words, use_words};

use crate::account::save;
use crate::files::{IMAGES, aside, pick_file};
use crate::person::{Avatar, Face};
use crate::photo::Photo;
use crate::position::{Behind, PositionPhoto};

/// The line under the picture.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
enum Line {
    #[default]
    Nothing,
    News(&'static str),
    Wrong(String),
}

#[derive(Clone, Copy, PartialEq)]
struct Change {
    line: Signal<Line>,
    /// The picture to place in its circle.
    picked: Signal<Option<Photo>>,
    saving: Signal<bool>,
    words: Words,
}

impl Change {
    fn pick(mut self) {
        if *self.saving.peek() {
            self.line.set(Line::News(self.words.tr("Applying…")));
            return;
        }
        spawn(async move {
            match pick_file(&IMAGES, self.words).await {
                Ok(Some(file)) => {
                    let photo = aside(move || Photo::read(file.bytes)).await;
                    self.picked.set(photo);
                }
                Ok(None) => self.line.set(Line::News(self.words.tr("No file selected"))),
                Err(why) => self.line.set(Line::Wrong(why)),
            }
        });
    }

    fn save(mut self, photo: &Photo, part: Option<CropBox>) {
        self.picked.set(None);
        if *self.saving.peek() {
            return;
        }
        self.saving.set(true);
        self.line.set(Line::News(self.words.tr("Applying…")));
        let change = ProfileUpdate {
            avatar_b64: Some(photo.base64()),
            avatar_crop: part,
            ..ProfileUpdate::default()
        };
        let sent = save(change);
        spawn(async move {
            let answer = sent.await;
            self.saving.set(false);
            match answer {
                Ok(_) => self.line.set(Line::News(self.words.tr("Photo updated ✓"))),
                Err(error) if ended(&error) => {}
                Err(error) => self.line.set(Line::Wrong(self.words.error(&error))),
            }
        });
    }
}

/// The picture; a press picks another.
#[component]
pub fn ChangeAvatar(user: User) -> Element {
    let words = use_words();
    let change = Change {
        line: use_signal(Line::default),
        picked: use_signal(|| None),
        saving: use_signal(|| false),
        words,
    };
    let mut picked = change.picked;
    rsx! {
        button { class: "profile-camera", r#type: "button", aria_label: words.tr("Change photo"), onclick: move |_| change.pick(),
            Avatar { face: Face::from(&user), radius: 56 }
            i { Icon { symbol: Symbol::Camera, size: 18 } }
        }
        match (change.line)() {
            Line::Nothing => rsx! {},
            Line::News(line) => rsx! { p { class: "dim", role: "status", {line} } },
            Line::Wrong(why) => rsx! { p { class: "profile-wrong", role: "alert", {why} } },
        }
        if let Some(photo) = picked() {
            PositionPhoto { photo, behind: Behind::Circle, onclose: move |()| picked.set(None),
                onsave: move |(photo, part): (Photo, Option<CropBox>)| change.save(&photo, part),
            }
        }
    }
}
