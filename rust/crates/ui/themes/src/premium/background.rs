/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.881388
+ Revised: 	2026/12/27 23:47:10.356629
*/

//! The picture behind the reader's header.

use dioxus::prelude::*;
use renar_model_api::{CropBox, ProfileUpdate, User};
use renar_ui_auth::ended;
use renar_ui_profile::{Behind, IMAGES, Photo, PositionPhoto, aside, pick_file, save};
use renar_ui_shared::{Icon, Picture, Symbol, Toasts, Words, use_words};

use super::Part;

/// The line under the buttons.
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
    /// The picture to place behind the header.
    picked: Signal<Option<Photo>>,
    applying: Signal<bool>,
    removing: Signal<bool>,
    words: Words,
}

impl Change {
    fn pick(mut self) {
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

    fn apply(mut self, photo: &Photo, part: Option<CropBox>) {
        self.picked.set(None);
        if *self.applying.peek() {
            let line = self.words.tr("An image is still being applied.");
            return consume_context::<Toasts>().complain(line); // the line stays with the one being applied
        }
        self.applying.set(true);
        self.line.set(Line::News(self.words.tr("Applying…")));
        let change = ProfileUpdate {
            background_b64: Some(photo.base64()),
            background_crop: part,
            ..ProfileUpdate::default()
        };
        let sent = save(change);
        spawn(async move {
            let answer = sent.await;
            self.applying.set(false);
            match answer {
                Ok(_) => self.line.set(Line::Nothing),
                Err(error) if ended(&error) => {}
                Err(error) => self.line.set(Line::Wrong(self.words.error(&error))),
            }
        });
    }

    /// Whether the picture is being changed or taken away; the caller is redrawn when that ends.
    fn is_busy(self) -> bool {
        (self.applying)() || (self.removing)()
    }

    fn remove(mut self) {
        if self.is_busy() {
            return;
        }
        self.removing.set(true);
        let change = ProfileUpdate {
            background_b64: Some(String::new()),
            ..ProfileUpdate::default()
        };
        let sent = save(change);
        spawn(async move {
            let answer = sent.await;
            self.removing.set(false);
            match answer {
                Ok(_) => self.line.set(Line::Nothing),
                Err(error) if ended(&error) => {}
                Err(error) => consume_context::<Toasts>().complain(self.words.error(&error)),
            }
        });
    }
}

/// The picture now, and the ways to change it.
#[component]
pub fn Background(user: User) -> Element {
    let words = use_words();
    let change = Change {
        line: use_signal(Line::default),
        picked: use_signal(|| None),
        applying: use_signal(|| false),
        removing: use_signal(|| false),
        words,
    };
    let mut picked = change.picked;
    let path = user.background.filter(|path| !path.is_empty());
    let has_one = path.is_some();
    rsx! {
        Part { label: "Background image",
            p { class: "dim", {words.tr("Upload an image to show behind your profile header.")} }
            if has_one {
                div { class: "themes-background", Picture { path, fallback: Symbol::Image } }
            }
            div { class: "themes-buttons",
                button { class: "themes-button", r#type: "button", onclick: move |_| change.pick(),
                    Icon { symbol: Symbol::UploadArrow, size: 18 }
                    {words.tr("Upload background image")}
                }
                button { class: "text", r#type: "button", disabled: !has_one || change.is_busy(),
                    onclick: move |_| change.remove(),
                    {words.tr("Remove background")}
                }
            }
            Said { line: (change.line)() }
        }
        if let Some(photo) = picked() {
            PositionPhoto { photo, behind: Behind::Avatar, onclose: move |()| picked.set(None),
                onsave: move |(photo, part): (Photo, Option<CropBox>)| change.apply(&photo, part),
            }
        }
    }
}

#[component]
fn Said(line: Line) -> Element {
    match line {
        Line::Nothing => rsx! {},
        Line::News(line) => rsx! { p { class: "dim", role: "status", {line} } },
        Line::Wrong(why) => rsx! { p { class: "profile-wrong", role: "alert", {why} } },
    }
}

#[cfg(test)]
mod tests {
    use dioxus::prelude::*;
    use renar_ui_shared::testing::use_app;
    use renar_ui_shared::use_words;

    use super::{Change, Line};

    #[test]
    fn a_picture_is_not_taken_away_while_another_is_applied() {
        fn app() -> Element {
            use_app();
            let words = use_words();
            use_context_provider(|| Change {
                line: Signal::new(Line::Nothing),
                picked: Signal::new(None),
                applying: Signal::new(true),
                removing: Signal::new(false),
                words,
            });
            rsx! {}
        }
        let mut dom = VirtualDom::new(app);
        dom.rebuild_in_place();
        dom.in_scope(ScopeId::APP, || {
            let mut change = consume_context::<Change>();
            change.remove();
            assert!(!*change.removing.peek());
            change.applying.set(false);
            change.remove();
            assert!(*change.removing.peek());
        });
    }
}
