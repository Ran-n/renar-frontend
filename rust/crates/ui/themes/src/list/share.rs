/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.623120
+ Revised: 	2026/12/27 23:47:10.037936
*/

//! Handing a theme to somebody else, as a code or a file.

use dioxus::prelude::*;
use renar_model_i18n::fill;
use renar_model_theme::{Custom, Mode};
use renar_platform_files::File;
use renar_ui_profile::save_file;
use renar_ui_shared::{Dialog, Icon, Symbol, Toasts, copy, use_words};

use super::fingerprint::{Fingerprint, symbol};
use crate::share_code::{code, file};
use crate::store::name_of;

const SHARE: &str = r#"Share "{label}""#;

/// The file's name for a theme called `label`: some characters can't be in one.
fn file_name(label: &str) -> String {
    let clean = label.trim().replace(
        |letter: char| r#"/\:*?"<>|"#.contains(letter) || letter.is_control(),
        "_",
    );
    let name = if clean.is_empty() { "theme" } else { &clean };
    format!("{name}.json")
}

/// The theme's code, to copy, and its file.
#[component]
pub fn Share(theme: Custom, onclose: EventHandler) -> Element {
    let words = use_words();
    let shared = use_hook(|| code(&theme));
    let name = name_of(&theme, words);
    let title = fill(words.tr(SHARE), &[("label", &name)]);
    let mode = match theme.mode {
        Mode::Light => words.tr("Light"),
        Mode::Dark => words.tr("Dark"),
    };
    let shown = shared.clone();
    rsx! {
        Dialog { title, onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
            },
            div { class: "themes-row",
                Fingerprint { theme: theme.clone() }
                div {
                    p { class: "dim", {words.tr("Anyone can import this code to get an identical theme.")} }
                    small { class: "themes-row", Icon { symbol: symbol(theme.mode), size: 12 } {mode} }
                }
            }
            textarea { class: "themes-code", readonly: true, rows: "4", aria_label: name, initial_value: shown }
            CopyCode { code: shared }
            Download { theme }
        }
    }
}

#[component]
fn CopyCode(code: String) -> Element {
    let words = use_words();
    let press = move |_: MouseEvent| {
        let code = code.clone();
        spawn(async move {
            let toasts = consume_context::<Toasts>();
            if copy(&code).await {
                toasts.say(words.tr("Copied to clipboard"));
            } else {
                toasts.complain(words.tr("Something went wrong"));
            }
        });
    };
    rsx! {
        button { class: "themes-button themes-wide", r#type: "button", onclick: press,
            Icon { symbol: Symbol::Copy, size: 18 }
            {words.tr("Copy code")}
        }
    }
}

/// Lets the reader choose where to save the file.
#[component]
fn Download(theme: Custom) -> Element {
    let words = use_words();
    let save = move |_: MouseEvent| {
        let file = File {
            name: file_name(&theme.name),
            bytes: file(&theme),
        };
        spawn(async move {
            if let Err(problem) = save_file(file, "application/json", words).await {
                consume_context::<Toasts>().complain(problem);
            }
        });
    };
    rsx! {
        button { class: "themes-button themes-wide", r#type: "button", onclick: save,
            Icon { symbol: Symbol::Download, size: 18 }
            {words.tr("Download .json")}
        }
    }
}

#[cfg(test)]
mod tests {
    use super::file_name;

    #[test]
    fn a_file_is_named_after_its_theme() {
        assert_eq!(file_name(" Mar "), "Mar.json");
        assert_eq!(file_name("day/night"), "day_night.json");
        assert_eq!(file_name("  "), "theme.json");
    }
}
