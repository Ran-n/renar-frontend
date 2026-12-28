/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.014823
+ Revised: 	2026/12/28 07:30:13.643789
*/

//! Picking a colour: the palette's circles, the theme's own, and a field for any other by its code.

use dioxus::prelude::*;
use renar_ui_shared::{Icon, IconButton, Symbol, colour_name, use_words};

/// `#rrggbb` of the six digits typed; `None` for anything else.
fn hex_of(digits: &str) -> Option<String> {
    let whole = digits.len() == 6 && digits.bytes().all(|byte| byte.is_ascii_hexdigit());
    whole.then(|| format!("#{digits}"))
}

fn is_same(one: Option<&str>, other: &str) -> bool {
    one.is_some_and(|one| one.eq_ignore_ascii_case(other))
}

/// Whether `current` was typed: it is none of the palette's.
fn is_own(current: Option<&str>, palette: &[String]) -> bool {
    current.is_some_and(|current| !palette.iter().any(|colour| is_same(Some(current), colour)))
}

/// A colour called `name`, already translated. `current` is ringed; `None` stands for no colour of one's own, drawn as
/// the `fallback` that then shows. A press hands the colour to `onpick`; typing does only once its circle is pressed,
/// and picking a circle never changes what is typed.
#[component]
pub fn ColourPicker(
    name: String,
    palette: Vec<String>,
    current: Option<String>,
    fallback: String,
    onpick: EventHandler<Option<String>>,
) -> Element {
    let words = use_words();
    let default_name = words.tr("Default");
    let own = is_own(current.as_deref(), &palette);
    let typed = current.clone().filter(|_| own);
    rsx! {
        div { class: "home-picker", role: "group", aria_label: name.clone(),
            h3 { {name.clone()} }
            div { class: "home-swatches",
                button {
                    class: if current.is_none() { "home-swatch faint picked" } else { "home-swatch faint" },
                    r#type: "button", aria_label: default_name, title: default_name, aria_pressed: current.is_none(),
                    onclick: move |_| onpick.call(None),
                    i { style: "background-color: {fallback}" }
                    Icon { symbol: Symbol::Rewatch, size: 16 }
                }
                for colour in palette {
                    Swatch { key: "{colour}", is_picked: is_same(current.as_deref(), &colour), colour, onpick }
                }
                HexField { start: typed, is_picked: own, fallback: fallback.clone(), onpick }
            }
        }
    }
}

#[component]
fn Swatch(colour: String, is_picked: bool, onpick: EventHandler<Option<String>>) -> Element {
    let code = colour.clone();
    let name = colour_name(&colour, use_words());
    rsx! {
        button {
            class: if is_picked { "home-swatch picked" } else { "home-swatch" }, r#type: "button",
            aria_label: name.clone(), title: name, aria_pressed: is_picked,
            onclick: move |_| onpick.call(Some(code.clone())),
            i { style: "background-color: {colour}" }
        }
    }
}

/// The field, and the circle that shows what is typed and applies it. The circle keeps the last colour that could be
/// read while the code is being changed.
#[component]
fn HexField(
    start: Option<String>,
    is_picked: bool,
    fallback: String,
    onpick: EventHandler<Option<String>>,
) -> Element {
    let words = use_words();
    let apply = words.tr("Apply this hex color");
    let mut typed = use_signal(|| {
        start
            .as_deref()
            .unwrap_or_default()
            .trim_start_matches('#')
            .to_owned()
    });
    let mut round = use_signal(|| 0_u32);
    let mut waiting = use_signal(|| start);
    let mut edit = move |digits: String| {
        if digits.is_empty() {
            waiting.set(None);
        } else if let Some(colour) = hex_of(&digits) {
            waiting.set(Some(colour));
        }
        typed.set(digits);
    };
    let is_wrong = !typed.read().is_empty() && hex_of(&typed.read()).is_none();
    let colour = waiting();
    let shown = colour.clone().unwrap_or(fallback);
    rsx! {
        div { class: "home-hex",
            button {
                class: if is_picked { "home-swatch typed picked" } else { "home-swatch typed" }, r#type: "button",
                aria_label: apply, title: apply, aria_pressed: is_picked, onclick: move |_| onpick.call(waiting.peek().clone()),
                i { class: if colour.is_none() { "faint" }, style: "background-color: {shown}" }
                if colour.is_none() {
                    Icon { symbol: Symbol::Rewatch, size: 16 }
                }
                span { Icon { symbol: Symbol::Edit, size: 9 } }
            }
            label { class: if is_wrong { "wrong" },
                "#"
                for round in [round()] {
                    input {
                        key: "{round}", r#type: "text", placeholder: "rrggbb", maxlength: "6", autocomplete: "off",
                        autocapitalize: "none", spellcheck: "false", aria_label: apply, aria_invalid: is_wrong,
                        initial_value: typed.peek().clone(), oninput: move |event| edit(event.value()),
                    }
                }
                IconButton {
                    symbol: Symbol::Clear, label: "Clear",
                    onclick: move |_| {
                        edit(String::new());
                        round += 1;
                    },
                }
            }
            if is_wrong {
                p { class: "home-problem", role: "alert", {words.tr("Must be 6 hex digits")} }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{hex_of, is_own};

    #[test]
    fn only_six_hex_digits_are_a_colour() {
        assert_eq!(hex_of("0a141E").as_deref(), Some("#0a141E"));
        for wrong in ["", "fff", "12345", "1234567", "gggggg", "#12345", "ééé"] {
            assert_eq!(hex_of(wrong), None, "{wrong:?}");
        }
    }

    #[test]
    fn a_colour_of_the_palette_isnt_a_typed_one() {
        let palette = ["#ff0000".to_owned()];
        assert!(!is_own(Some("#FF0000"), &palette));
        assert!(is_own(Some("#00ff00"), &palette));
        assert!(!is_own(None, &palette));
    }
}
