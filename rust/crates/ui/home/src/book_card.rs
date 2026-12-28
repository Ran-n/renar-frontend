/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.185349
+ Revised: 	2026/12/28 07:30:13.326074
*/

//! A book being read: its cover, the page it is at, a field to type another one, and quick taps to move on.

use dioxus::prelude::*;
use renar_model_api::{Entry, Status};
use renar_model_i18n::fill;
use renar_platform_api::{PictureSize, sized};
use renar_ui_shared::{Account, Icon, Nav, Picture, Symbol, symbol_of, use_words};

use crate::item::title_screen;
use crate::reading::{Reading, use_reading};
use crate::store::Home;
use crate::wording::books::{percent, progress_line};
use crate::wording::media::shown_title;

/// The pages each quick button adds.
const STEPS: [i32; 2] = [10, 25];

/// The card of a book, the same as the large card and as a row.
#[component]
pub fn BookCard(entry: Entry) -> Element {
    let nav = use_context::<Nav>();
    let account = use_context::<Account>();
    let words = use_words();
    let reading = use_reading(&entry);
    let user = account.user();
    let title = shown_title(&entry, user.as_ref()).to_owned();
    let author = entry.authors.first().map(|author| author.name.clone());
    let author = author.filter(|name| !name.is_empty());
    let page = title_screen(&entry, user.as_ref());
    let pages = reading.pages();
    let linked = entry.title_id.filter(|_| entry.status == Status::Watching);
    rsx! {
        article { class: "home-book",
            div { class: "home-cover", Picture { path: cover(&entry), fallback: symbol_of(entry.media_type) } }
            div { class: "home-book-words",
                button { class: "home-book-title", r#type: "button", dir: "auto",
                    onclick: move |_| nav.go(page.clone()), {title}
                }
                if let Some(author) = author {
                    small { dir: "auto", {author} }
                }
                p { {progress_line(pages.shown(), pages.total(), words.lang())} }
                if let Some(title) = linked {
                    Hint { title }
                }
                PageField { reading }
                Buttons { reading }
            }
        }
    }
}

/// The edition's cover, else the title's, in the size covers are drawn.
fn cover(entry: &Entry) -> Option<String> {
    let edition = entry.edition.as_ref();
    let edition = edition.and_then(|edition| edition.poster_url.as_deref());
    let path = edition.filter(|path| !path.is_empty());
    let path = path.or(entry.poster_url.as_deref())?;
    Some(sized(path, PictureSize("w185")).into_owned())
}

/// What the book became on screen, if anything.
#[component]
fn Hint(title: i64) -> Element {
    let home = use_context::<Home>();
    let words = use_words();
    use_effect(move || {
        if home.is_open() {
            home.ask_hint(title);
        }
    });
    rsx! {
        if let Some(hint) = home.hint(title) {
            p { class: "home-hint", {words.tr(hint)} }
        }
    }
}

/// The page's field and its bar. The field keeps its own text: writing it back while somebody types loses letters, so
/// another page builds it again.
#[component]
fn PageField(reading: Reading) -> Element {
    let words = use_words();
    let pages = reading.pages();
    let total = pages.total().map(|total| total.to_string());
    let of_total = total.map(|total| fill(words.tr("of {total}"), &[("total", &total)]));
    let problem = reading.problem();
    let is_wrong = !problem.is_empty();
    rsx! {
        form { class: "home-page", novalidate: true,
            onsubmit: move |event| {
                event.prevent_default();
                reading.submit();
            },
            label { class: if is_wrong { "wrong" },
                span { {words.tr("Page")} }
                for round in [reading.round()] {
                    input {
                        key: "{round}", r#type: "text", inputmode: "numeric", enterkeyhint: "done", autocomplete: "off",
                        aria_invalid: is_wrong, initial_value: reading.text(),
                        oninput: move |event| reading.typing(event.value()), onblur: move |_| reading.submit(),
                    }
                }
                span { {of_total} }
            }
            if is_wrong {
                p { class: "home-problem", role: "alert", {problem} }
            }
        }
        if let Some(percent) = percent(pages.shown(), pages.total()) {
            div { class: "home-book-bar", i { width: "{percent}%" } }
        }
    }
}

/// The quick taps, or "Mark as read" on the last page.
#[component]
fn Buttons(reading: Reading) -> Element {
    let words = use_words();
    let is_last = reading.pages().at_the_end();
    let is_busy = reading.is_finishing();
    rsx! {
        div { class: "home-steps",
            if is_last {
                button { class: "tonal home-with-icon", r#type: "button", disabled: is_busy, aria_busy: is_busy,
                    onclick: move |_| reading.finish(),
                    Icon { symbol: Symbol::Tick, size: 18 }
                    {words.tr("Mark as read")}
                }
            } else {
                for step in STEPS {
                    button { key: "{step}", class: "home-outlined", r#type: "button", onclick: move |_| reading.tap(step),
                        "+{step}"
                    }
                }
            }
        }
    }
}
