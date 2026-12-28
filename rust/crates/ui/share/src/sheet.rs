/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:01:45.573106
+ Revised: 	2026/12/28 08:39:24.443595
*/

//! The sheet a title is shared from: a preview, and what goes with it. It opens as it was last sent, so sharing as the
//! last time takes one more tap.

use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_platform_settings::Settings;
use renar_ui_profile::SwitchRow;
use renar_ui_shared::{Account, Dialog, Loading, Symbol, use_words};
use renar_ui_talk::Failure;

use crate::asked::{Asked, First};
use crate::choices::{CHOICES, Choices, Picture};
use crate::grades::GradesOf;
use crate::made::{Made, Name, Picks, use_made};
use crate::send::send;

/// What is being shared, if anything is.
#[derive(Clone, Copy)]
pub(crate) struct Sharing(Signal<Option<Rc<Asked>>>);

impl Sharing {
    /// Nothing yet. Call it inside a component.
    pub(crate) fn new() -> Self {
        Self(Signal::new(None))
    }

    /// Opens the sheet on `asked`.
    pub(crate) fn open(mut self, asked: Asked) {
        self.0.set(Some(Rc::new(asked)));
    }
}

/// The sheet, over whatever screen is open while something is being shared. Draw it once, over the screens.
#[component]
pub fn ShareSheet() -> Element {
    let mut sharing = use_context::<Sharing>().0;
    let asked = sharing.read().clone();
    rsx! {
        if let Some(asked) = asked {
            Sheet { asked, onclose: move |()| sharing.set(None) }
        }
    }
}

/// What the sheet opens with: the last choices, as far as this title has them.
fn first(asked: &Asked) -> (Choices, Name) {
    let settings = consume_context::<Settings>();
    let choices = settings.get::<Choices>(CHOICES).unwrap_or_default();
    let choices = match asked.about.title_id {
        Some(_) => choices,
        None => choices.without_link(), // it has no page
    };
    let choices = match asked.first {
        First::Last => choices,
        First::Grades => choices.with_picture(Picture::Grades),
    };
    let user = consume_context::<Account>().now();
    let of_profile = user.is_some_and(|user| user.show_original_titles);
    let original = choices.original.unwrap_or(of_profile) && asked.about.original.is_some();
    (choices, if original { Name::Original } else { Name::Ours })
}

/// Remembers what was sent. A title without a page or an original name had no say in the link, in going without a picture
/// or in the name, so they stay as they were; a language picked under More and a grid are for that time only.
fn remember(asked: &Asked, choices: Choices, name: Name) {
    let settings = consume_context::<Settings>();
    let before = settings.get::<Choices>(CHOICES).unwrap_or_default();
    let mut kept = choices;
    if asked.about.title_id.is_none() {
        kept = Choices {
            link: before.link,
            picture: before.picture_after(kept.picture),
            ..kept
        };
    }
    if kept.picture == Picture::Grades {
        kept.picture = before.picture;
    }
    kept.original = match name {
        Name::Original => Some(true),
        Name::Ours if asked.about.original.is_some() => Some(false),
        Name::Ours | Name::Of(_) => before.original,
    };
    settings.set(CHOICES, &kept);
}

#[component]
fn Sheet(asked: Rc<Asked>, onclose: EventHandler) -> Element {
    let words = use_words();
    let opened = use_hook(|| first(&asked));
    let mut choices = use_signal(|| opened.0);
    let name = use_signal(|| opened.1);
    let first = asked.grades.as_ref().map_or("", |grades| grades.first);
    let whose = use_signal(|| first);
    let picks = Picks {
        choices,
        name,
        whose,
    };
    let made = use_made(&asked, picks);
    let ready = made.ready();
    let paged = asked.about.title_id.is_some();
    let original = asked.about.original.is_some();
    let offered = pictures(&asked);
    let grades = asked.grades.clone();
    rsx! {
        Dialog { title: words.tr("Share"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Cancel")} }
                button { class: "primary share-send", r#type: "button", disabled: ready.is_none(),
                    onclick: move |_| if let Some(ready) = &ready {
                        remember(&asked, choices(), name());
                        send(ready);
                        onclose.call(());
                    },
                    {words.tr("Share")}
                }
            },
            Preview { made }
            Row { label: words.tr("Picture"),
                for picture in offered {
                    Chip { key: "{picture.label()}", text: words.tr(picture.label()), on: choices().picture == picture,
                        onpick: move |()| choices.set(choices().with_picture(picture)),
                    }
                }
            }
            if choices().picture == Picture::Grades {
                PickWhose { grades, whose }
            }
            PickName { original, others: paged, name }
            if paged {
                div { class: "share-link",
                    SwitchRow { lead: Symbol::Link, title: words.tr("Link to Renar"),
                        about: words.tr("Opens the title in the app, or a page about it"), on: choices().link,
                        onflip: move |_| choices.set(choices().with_link_flipped()),
                    }
                }
            }
        }
    }
}

/// The pictures `asked` can go with: the link alone only when it has a page, and a grid only with grades.
fn pictures(asked: &Asked) -> Vec<Picture> {
    let is_there = |picture: &Picture| match picture {
        Picture::Without => asked.about.title_id.is_some(),
        Picture::Grades => asked.grades.is_some(),
        Picture::Poster | Picture::Header => true,
    };
    Picture::ALL.into_iter().filter(is_there).collect()
}

/// Whose grades the grid has.
#[component]
fn PickWhose(grades: Option<GradesOf>, whose: Signal<&'static str>) -> Element {
    let words = use_words();
    let every = grades.map(|grades| grades.whose).unwrap_or_default();
    rsx! {
        Row { label: words.tr("Whose grades"),
            for one in every {
                Chip { key: "{one.key}", text: words.tr(one.name), on: whose() == one.key,
                    onpick: move |()| whose.set(one.key),
                }
            }
        }
    }
}

/// The picture as it will be sent, or the words when they go alone.
#[component]
fn Preview(made: Made) -> Element {
    let words = use_words();
    let ready = made.ready();
    rsx! {
        div { class: "share-preview", aria_busy: made.is_waiting(),
            if made.is_waiting() {
                Loading {}
            }
            if made.lacks_grades() {
                Failure { text: words.tr("Could not load episode grades"), onretry: move |()| made.load_again() }
            }
            if let Some(ready) = &ready {
                if let Some(preview) = &ready.preview {
                    img { src: "{preview}", alt: words.tr("Preview") }
                } else if let Some(text) = &ready.text {
                    p { {text.clone()} }
                }
            }
        }
    }
}

/// The language the title's name is in. More opens the app's other languages.
#[component]
fn PickName(original: bool, others: bool, name: Signal<Name>) -> Element {
    let words = use_words();
    let mut more = use_signal(|| false);
    let picked = match name() {
        Name::Of(lang) => Some(lang),
        Name::Ours | Name::Original => None,
    };
    let rest = move || {
        Lang::ALL
            .into_iter()
            .filter(move |lang| *lang != words.lang())
    };
    if !original && !others {
        return rsx! {};
    }
    rsx! {
        Row { label: words.tr("Title in"),
            Chip { text: words.lang().native_name(), on: name() == Name::Ours, onpick: move |()| name.set(Name::Ours) }
            if original {
                Chip { text: words.tr("Original"), on: name() == Name::Original,
                    onpick: move |()| name.set(Name::Original),
                }
            }
            if others {
                Chip { text: picked.map_or(words.tr("More"), Lang::native_name), on: picked.is_some(),
                    onpick: move |()| more.toggle(),
                }
            }
        }
        if more() {
            Row { label: words.tr("Language"),
                for lang in rest() {
                    Chip { key: "{lang.tag()}", text: lang.native_name(), on: picked == Some(lang),
                        onpick: move |()| {
                            name.set(Name::Of(lang));
                            more.set(false);
                        },
                    }
                }
            }
        }
    }
}

/// Some choices under what they are about.
#[component]
fn Row(label: String, children: Element) -> Element {
    rsx! {
        div { class: "share-row", role: "group", aria_label: "{label}",
            small { "{label}" }
            div { class: "chips", {children} }
        }
    }
}

#[component]
fn Chip(text: String, on: bool, onpick: EventHandler) -> Element {
    rsx! {
        button { class: if on { "on" }, r#type: "button", aria_pressed: on, onclick: move |_| onpick.call(()), {text} }
    }
}
