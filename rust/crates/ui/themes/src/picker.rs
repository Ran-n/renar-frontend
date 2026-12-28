/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.784749
+ Revised: 	2026/12/28 07:30:17.216957
*/

//! Picking a colour: from the ones offered, or by its six digits.

use dioxus::prelude::*;
use renar_model_theme::Hex;
use renar_ui_shared::{Icon, IconButton, Symbol, colour_name, use_words};

/// One round colour to press. Without a `colour` it is "none of its own".
#[component]
pub fn Swatch(
    colour: Option<String>,
    selected: bool,
    #[props(default = 32)] size: u32,
    onpick: EventHandler<Option<String>>,
) -> Element {
    let words = use_words();
    let fill = colour.clone().unwrap_or_else(|| "transparent".to_owned());
    let name = colour.as_deref().map_or_else(
        || words.tr("Default").to_owned(),
        |colour| colour_name(colour, words),
    );
    let picked = colour.clone();
    rsx! {
        button { r#type: "button", aria_label: name.clone(), title: name, aria_pressed: selected,
            class: if selected { "themes-swatch themes-on" } else { "themes-swatch" },
            style: "width: {size}px; height: {size}px;",
            onclick: move |_| onpick.call(picked.clone()),
            i { style: "background-color: {fill};" }
            if colour.is_none() {
                Icon { symbol: Symbol::Block, size: size / 2 }
            }
        }
    }
}

fn is_same(one: &str, other: &str) -> bool {
    one.eq_ignore_ascii_case(other)
}

/// What the digits typed say.
#[derive(Debug, PartialEq, Eq)]
enum Typed {
    /// There are none.
    Nothing,
    /// A whole colour.
    Colour(String),
    /// They are no colour.
    Wrong,
}

impl Typed {
    /// Tells `onedit` of a whole colour, or that there is none. Digits that are no colour are not told.
    fn tell(self, onedit: EventHandler<Option<String>>) {
        match self {
            Self::Nothing => onedit.call(None),
            Self::Colour(colour) => onedit.call(Some(colour)),
            Self::Wrong => {}
        }
    }
}

/// What `digits` say.
fn read(digits: &str) -> Typed {
    if digits.is_empty() {
        return Typed::Nothing;
    }
    let colour = format!("#{digits}");
    if Hex::whole(&colour).is_some() {
        Typed::Colour(colour)
    } else {
        Typed::Wrong
    }
}

/// The six digits of a colour, starting with those of `start`. `onedit` gets each whole colour typed, and `None` when
/// the field is emptied.
#[component]
pub fn HexField(
    start: Option<String>,
    #[props(default)] label: Option<String>,
    onedit: EventHandler<Option<String>>,
) -> Element {
    let words = use_words();
    let mut digits = use_signal(|| start.unwrap_or_default().trim_start_matches('#').to_owned());
    let mut round = use_signal(|| 0_u32); // the field keeps its own text: a new one in its place is empty
    let name = label.unwrap_or_else(|| words.tr("Or enter a custom hex color").to_owned());
    let wrong = use_memo(move || read(&digits.read()) == Typed::Wrong);
    rsx! {
        span { class: "themes-hex",
            span { class: if wrong() { "themes-digits themes-wrong" } else { "themes-digits" },
                "#"
                for round in [round()] {
                    input { key: "{round}", r#type: "text", maxlength: "6", placeholder: "rrggbb", aria_label: name.clone(),
                        autocapitalize: "none", autocomplete: "off", spellcheck: "false", initial_value: digits.peek().clone(),
                        oninput: move |event| {
                            digits.set(event.value());
                            read(&event.value()).tell(onedit);
                        },
                    }
                }
                IconButton { symbol: Symbol::Clear, label: "Clear", of: name.clone(),
                    onclick: move |_| {
                        digits.set(String::new());
                        round += 1;
                        onedit.call(None);
                    },
                }
            }
            if wrong() {
                small { role: "alert", {words.tr("Must be 6 hex digits")} }
            }
        }
    }
}

/// The colours of `palette`, after "none of its own", for what `name` says.
#[component]
pub fn Swatches(
    name: String,
    palette: Vec<String>,
    current: Option<String>,
    size: u32,
    onpick: EventHandler<Option<String>>,
) -> Element {
    rsx! {
        div { class: "themes-swatches", role: "group", aria_label: name,
            Swatch { selected: current.is_none(), size, onpick }
            for colour in palette {
                Swatch { key: "{colour}", selected: current.as_ref().is_some_and(|current| is_same(current, &colour)),
                    colour, size, onpick,
                }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Typed, read};

    #[test]
    fn only_six_digits_are_a_colour_and_none_clears_it() {
        assert_eq!(read(""), Typed::Nothing);
        assert_eq!(read("33669F"), Typed::Colour("#33669F".to_owned()));
        for wrong in ["369", "33669", "33669g", "#33669"] {
            assert_eq!(read(wrong), Typed::Wrong, "{wrong}");
        }
    }
}
