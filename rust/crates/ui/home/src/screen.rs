/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.779786
+ Revised: 	2026/12/25 14:19:35.874340
*/

//! Home itself: its bar, and the list, the empty state or what went wrong.

use dioxus::prelude::*;
use renar_ui_auth::ConfirmReminder;
use renar_ui_shared::{
    Account, Icon, IconButton, Loading, MARK, Nav, Screen, Symbol, TabBar, use_words,
};

use crate::hero::Place;
use crate::item::Item;
use crate::progress::{rows_alone, rows_under_hero};
use crate::store::{Home, use_home};

/// Tells the window's height, now and when it changes. The keyboard of a field in the list makes the window shorter
/// too: the list then stays, or the card being typed in could leave it.
const HEIGHT: &str = r"
const tell = () => {
    const field = document.activeElement;
    if (field && field.tagName === 'INPUT') return;
    dioxus.send(Math.round(window.innerHeight));
};
window.addEventListener('resize', tell);
tell();
await new Promise(() => {});
";

/// What the reader is in the middle of. None of the bar's tabs is its own.
#[component]
pub fn HomeScreen() -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    let home = use_home();
    use_context_provider(|| home);
    use_future(move || follow_height(home.height));
    rsx! {
        div { class: "screen",
            header { class: "bar",
                Mark {}
                h1 { {words.tr("Home")} }
                IconButton { symbol: Symbol::Bell, label: "Notifications", onclick: move |_| nav.go(Screen::Notifications) }
            }
            Body {}
            ConfirmReminder {}
            TabBar { open: "", onpick: move |name| nav.go(Screen::of_tab(name)) }
        }
    }
}

async fn follow_height(mut height: Signal<i32>) {
    let mut page = document::eval(HEIGHT);
    while let Ok(now) = page.recv::<i32>().await {
        if *height.peek() != now {
            height.set(now);
        }
    }
    tracing::warn!("the page stopped telling its height");
}

/// Renar's mark, which draws itself as Home opens and again when pressed.
#[component]
fn Mark() -> Element {
    let words = use_words();
    let mut round = use_signal(|| 0_u32);
    rsx! {
        button { class: "home-mark", r#type: "button", aria_label: words.tr("Home"), onclick: move |_| round += 1,
            for round in [round()] {
                span { key: "{round}", dangerous_inner_html: MARK }
            }
        }
    }
}

#[component]
fn Body() -> Element {
    let words = use_words();
    let home = use_context::<Home>();
    let is_empty = home.rows.read().as_ref().map(Vec::is_empty);
    match (is_empty, &*home.problem.read()) {
        (Some(true), _) => rsx! { NothingYet {} },
        (Some(false), _) => rsx! { List {} },
        (None, Some(error)) => rsx! {
            main { class: "home-list",
                p { class: "home-problem", role: "alert", {words.error(error)} }
                button { class: "home-text", r#type: "button", onclick: move |_| home.refresh(), {words.tr("Try again")} }
            }
        },
        (None, None) => rsx! { Loading {} },
    }
}

#[component]
fn NothingYet() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    rsx! {
        main { class: "message",
            Icon { symbol: Symbol::PlayOutline, size: 48 }
            strong { {words.tr("Nothing in progress")} }
            div { {words.tr("Pick something up on your library to see it here.")} }
            button { class: "tonal home-with-icon", r#type: "button", onclick: move |_| nav.go(Screen::Library),
                Icon { symbol: Symbol::Library, size: 18 }
                {words.tr("Library")}
            }
        }
    }
}

/// How many entries are shown, and where the first goes.
#[derive(Clone, Copy, PartialEq)]
struct Shape {
    first: Place,
    shown: usize,
}

fn use_shape(height: Signal<i32>) -> Memo<Shape> {
    let account = use_context::<Account>();
    use_memo(move || {
        let height = *height.read();
        if account.user().is_none_or(|user| user.home_hero_enabled) {
            Shape {
                first: Place::Hero,
                shown: 1 + rows_under_hero(height),
            }
        } else {
            Shape {
                first: Place::Row,
                shown: rows_alone(height),
            }
        }
    })
}

/// One list for the large card and the rows: a card that moves up keeps what is typed and tapped on it.
#[component]
fn List() -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let home = use_context::<Home>();
    let Shape { first, shown } = *use_shape(home.height).read();
    let rows = home.rows.read();
    let rows = rows.iter().flatten().take(shown).enumerate();
    rsx! {
        main { class: "home-list",
            for (at , entry) in rows {
                Item {
                    key: "{entry.id}", entry: entry.clone(), place: if at == 0 { first } else { Place::Row },
                    starts_the_rest: at == 1 && first == Place::Hero,
                }
            }
            button { class: "home-text home-all", r#type: "button", onclick: move |_| nav.go(Screen::Library),
                {words.tr("See full library →")}
            }
        }
    }
}
