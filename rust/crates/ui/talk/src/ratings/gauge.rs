/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.364248
+ Revised: 	2026/12/28 05:51:22.991811
*/

//! Giving a rating: a half circle to drag along, and its number, which can be typed.

use dioxus::html::input_data::MouseButton;
use dioxus::prelude::*;
use renar_ui_shared::{Toasts, Words, use_words};

use super::scale::{Arc, shown, typed};

/// The drawing's own size; on a narrow screen it is drawn smaller.
const WIDTH: f64 = 300.0;
const ARC: Arc = Arc {
    middle: (150.0, 128.0),
    radius: 110.0,
};
/// Where the gauge starts for something not rated yet.
const START: i32 = 70;

/// The rating being given.
#[derive(Clone, Copy, PartialEq)]
pub struct Grade {
    value: Signal<i32>,
    /// The number as it is in its field: it can be half typed.
    text: Signal<String>,
    /// Counts the times the number was written from here: the field keeps its own text, so a new one takes its place.
    round: Signal<u32>,
}

/// The number the field starts with for something rated `current`.
pub fn number_of(current: Option<i32>) -> String {
    let start = current.filter(|&rating| rating != 0).map_or(START, shown);
    start.to_string()
}

/// A rating that starts at `current`.
pub fn use_grade(current: Option<i32>) -> Grade {
    use_grade_from(&number_of(current))
}

/// A rating that starts with `number` in its field.
pub fn use_grade_from(number: &str) -> Grade {
    Grade {
        value: use_signal(|| typed(number).unwrap_or(START)),
        text: use_signal(|| number.to_owned()),
        round: use_signal(|| 0),
    }
}

impl Grade {
    /// The number as it is in its field; the caller is redrawn when it changes.
    pub fn number(self) -> String {
        self.text.read().clone()
    }

    /// The rating the field shows, put into 1 to 100. Without a number there it says so and answers `None`.
    pub fn to_save(self) -> Option<i32> {
        let rating = typed(&self.text.peek());
        if let Some(rating) = rating {
            self.write(rating);
        } else {
            let words = consume_context::<Words>();
            consume_context::<Toasts>().complain(words.tr("Enter a rating from 1 to 100"));
        }
        rating
    }

    /// Moves the gauge and its number to `rating`.
    fn write(mut self, rating: i32) {
        if *self.value.peek() != rating {
            self.value.set(rating);
        }
        let text = rating.to_string();
        if *self.text.peek() != text {
            self.text.set(text);
            *self.round.write() += 1;
        }
    }

    /// The gauge follows a number as it is typed; the text stays as it is.
    fn follow(mut self, text: String) {
        if let Some(rating) = typed(&text)
            && *self.value.peek() != rating
        {
            self.value.set(rating);
        }
        self.text.set(text);
    }

    /// The number is typed: a number outside the scale is put into it. No number stays, for saving to say why.
    fn settle(self) {
        let rating = typed(&self.text.peek());
        if let Some(rating) = rating {
            self.write(rating);
        }
    }
}

/// The half circle and the number of `grade`.
#[component]
pub fn Gauge(grade: Grade) -> Element {
    let words = use_words();
    let mut width = use_signal(|| WIDTH);
    let point = move |event: &Event<PointerData>| {
        let at = event.element_coordinates();
        let scale = WIDTH / width();
        grade.write(ARC.value_at((at.x * scale, at.y * scale)));
    };
    rsx! {
        div { class: "talk-gauge",
            onmounted: move |gauge| async move {
                match gauge.get_client_rect().await {
                    Ok(place) if place.size.width > 0.0 => width.set(place.size.width),
                    _ => tracing::warn!("the rating gauge's size isn't known; a drag may be a little off"),
                }
            },
            Dial { value: grade.value }
            div {
                class: "talk-gauge-touch",
                onpointerdown: move |event| point(&event),
                onpointermove: move |event| {
                    if event.held_buttons().contains(MouseButton::Primary) {
                        point(&event);
                    }
                },
            }
            label { class: "talk-gauge-number",
                Number { grade }
                span { {words.tr("Your rating")} }
            }
        }
    }
}

#[component]
fn Dial(value: ReadSignal<i32>) -> Element {
    let (x, y) = ARC.point(value());
    rsx! {
        svg { view_box: "0 0 300 180", "aria-hidden": "true",
            path { class: "talk-track", d: ARC.path(100), stroke_width: "12" }
            path { class: "talk-line", d: ARC.path(value()), stroke_width: "12" }
            circle { class: "talk-ring", cx: "{x}", cy: "{y}", r: "12" }
            circle { class: "talk-knob", cx: "{x}", cy: "{y}", r: "10" }
        }
    }
}

#[component]
fn Number(grade: Grade) -> Element {
    let round = (grade.round)();
    rsx! {
        for round in [round] {
            input {
                key: "{round}", r#type: "text", inputmode: "numeric", maxlength: "3", autocomplete: "off",
                initial_value: grade.text.peek().clone(), oninput: move |event| grade.follow(event.value()),
                onblur: move |_| grade.settle(),
                onkeydown: move |event| if event.key() == Key::Enter { grade.settle() },
            }
        }
    }
}
