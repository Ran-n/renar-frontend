/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.221735
+ Revised: 	2026/12/28 07:30:14.508822
*/

//! Choosing which part of a picture shows, by dragging it inside its frame. The page moves it by itself; the app only
//! asks where it was left.

use dioxus::prelude::*;
use renar_model_api::CropBox;
use renar_ui_shared::{Dialog, Icon, IconButton, Symbol, Words, use_words};

use crate::photo::{Cover, Photo};

/// The frame's width in pixels.
const WIDTH: f64 = 280.0;
const DRAGGED: &str = "profile-dragged";
/// How far an arrow key moves the picture, in pixels.
const STEP: u32 = 10;
/// The keys that move it, for screen readers.
const KEYS: &str = "ArrowLeft ArrowRight ArrowUp ArrowDown";

/// What is drawn over the picture, to show how it will be seen.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Behind {
    /// A round picture: only what is in the circle stays.
    Circle,
    /// A header's background: the person's picture covers its middle.
    Avatar,
}

impl Behind {
    /// The frame's height: a square, or the server's 1280 by 480.
    const fn height(self) -> f64 {
        match self {
            Self::Circle => WIDTH,
            Self::Avatar => WIDTH * 480.0 / 1280.0,
        }
    }

    fn line(self, words: Words) -> &'static str {
        match self {
            Self::Circle => words.tr("Drag to choose what part is visible"),
            Self::Avatar => words
                .tr("Your profile photo sits in the circle — drag to choose what shows behind it"),
        }
    }
}

/// Lets the finger and the arrow keys move the picture by at most `x` and `y`, from the middle.
fn drag((x, y): (f64, f64)) -> String {
    format!(
        "const photo = document.getElementById('{DRAGGED}');
         const frame = photo.parentElement;
         const most = [{x}, {y}];
         let left = [{x} / 2, {y} / 2], last = null;
         const show = () => {{
             photo.style.transform = `translate(${{-left[0]}}px, ${{-left[1]}}px)`;
             photo.dataset.left = JSON.stringify(left);
         }};
         const move = by => {{
             left = left.map((from, at) => Math.min(most[at], Math.max(0, from - by[at])));
             show();
         }};
         const ways = {{ ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }};
         frame.onkeydown = event => {{
             const way = ways[event.key];
             if (!way || event.altKey || event.ctrlKey || event.metaKey) return;
             event.preventDefault();
             move(way.map(one => one * {STEP}));
         }};
         frame.onpointerdown = event => {{
             last = [event.clientX, event.clientY];
             frame.setPointerCapture(event.pointerId);
         }};
         frame.onpointermove = event => {{
             if (!last) return;
             const now = [event.clientX, event.clientY];
             move(now.map((place, at) => place - last[at]));
             last = now;
         }};
         frame.onpointerup = frame.onpointercancel = () => {{ last = null; }};
         show();"
    )
}

/// Where the picture was left, or its middle when the page can't tell.
async fn left(cover: &Cover) -> (f64, f64) {
    let ask = format!("return JSON.parse(document.getElementById('{DRAGGED}').dataset.left)");
    let answer = document::eval(&ask).join::<(f64, f64)>().await;
    answer.unwrap_or_else(|error| {
        tracing::warn!(%error, "the page couldn't tell where the picture was left");
        let (x, y) = cover.spare();
        (x / 2.0, y / 2.0)
    })
}

/// Asks which part of `photo` shows, and hands it on with the picture. One that needs no choice is handed on at once,
/// whole.
#[component]
pub fn PositionPhoto(
    photo: Photo,
    behind: Behind,
    onsave: EventHandler<(Photo, Option<CropBox>)>,
    onclose: EventHandler,
) -> Element {
    let cover = photo.over(WIDTH, behind.height());
    let whole = cover.is_none().then(|| photo.clone());
    use_effect(move || {
        if let Some(photo) = whole.clone() {
            onsave.call((photo, None));
        }
    });
    match cover {
        Some(cover) => rsx! { Position { photo, cover, behind, onsave, onclose } },
        None => rsx! {},
    }
}

#[component]
fn Position(
    photo: Photo,
    cover: Cover,
    behind: Behind,
    onsave: EventHandler<(Photo, Option<CropBox>)>,
    onclose: EventHandler,
) -> Element {
    let words = use_words();
    let address = use_hook(|| photo.address());
    let save = move |_: MouseEvent| {
        let photo = photo.clone();
        spawn(async move {
            let (x, y) = left(&cover).await;
            onsave.call((photo, Some(cover.cut(x, y))));
        });
    };
    let (width, height) = cover.shown;
    rsx! {
        Dialog { title: words.tr("Position your photo"), onclose,
            actions: rsx! {
                IconButton { symbol: Symbol::Clear, label: "Cancel", onclick: move |_| onclose.call(()) }
                IconButton { symbol: Symbol::Tick, label: "Save", onclick: save }
            },
            p { class: "dim", {behind.line(words)} }
            div { class: "profile-placing",
                div {
                    class: "profile-frame", style: "width: {WIDTH}px; height: {behind.height()}px;", tabindex: "0",
                    role: "application", aria_label: behind.line(words), aria_keyshortcuts: KEYS,
                    img { id: DRAGGED, src: "{address}", alt: "", draggable: false,
                        style: "width: {width}px; height: {height}px;",
                        onmounted: move |_| {
                            document::eval(&drag(cover.spare()));
                        },
                    }
                    Over { behind }
                }
            }
        }
    }
}

#[component]
fn Over(behind: Behind) -> Element {
    match behind {
        Behind::Circle => rsx! { div { class: "profile-hole" } },
        Behind::Avatar => rsx! {
            div { class: "profile-sitter", Icon { symbol: Symbol::Person } }
        },
    }
}

#[cfg(test)]
mod tests {
    use super::{Behind, KEYS, WIDTH, drag};

    #[test]
    fn a_background_is_framed_as_wide_as_the_server_cuts_it() {
        assert!((WIDTH / Behind::Avatar.height() - 1280.0 / 480.0).abs() < 1e-9);
        assert!((Behind::Circle.height() - WIDTH).abs() < 1e-9);
    }

    #[test]
    fn every_arrow_key_a_screen_reader_is_told_of_moves_the_picture() {
        let script = drag((93.5, 0.0));
        for key in KEYS.split(' ') {
            assert!(script.contains(&format!("{key}: [")), "{key}");
        }
    }

    #[test]
    fn the_page_is_told_how_far_the_picture_goes() {
        assert!(drag((93.5, 0.0)).contains("const most = [93.5, 0];"));
    }
}
