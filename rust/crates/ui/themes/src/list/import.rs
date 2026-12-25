/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:45.543656
+ Revised: 	2026/12/25 02:50:45.543656
*/

//! Taking in a theme somebody else built, from its code or its file.

use dioxus::prelude::*;
use renar_model_theme::Custom;
use renar_platform_settings::Settings;
use renar_ui_profile::pick_file;
use renar_ui_shared::{Dialog, Icon, IconButton, Symbol, Toasts, use_words};

use super::fingerprint::Fingerprint;
use crate::share_code::{from_code, from_file};
use crate::store::keep;

/// Files without a type of their own are offered too: many apps don't know a `.json` file's.
const KINDS: [&str; 3] = ["application/json", "text/plain", "application/octet-stream"];
/// An Android page can't read the clipboard; the field's own menu pastes there.
const CAN_PASTE: &str = "return !!(navigator.clipboard && navigator.clipboard.readText)";
const PASTE: &str =
    "try { return await navigator.clipboard.readText(); } catch (refused) { return ''; }";

/// The code's field, what it holds, and the way to pick a file instead.
#[component]
pub fn Import(onchange: EventHandler, onclose: EventHandler) -> Element {
    let words = use_words();
    let code = use_signal(String::new);
    let preview = use_memo(move || from_code(&code.read()));
    let take = move |theme: Custom| {
        let toasts = consume_context::<Toasts>();
        if let Err(error) = keep(&consume_context::<Settings>(), theme) {
            tracing::error!(%error, "a theme couldn't be taken in");
            return toasts.complain(words.tr("Could not import this theme"));
        }
        toasts.say(words.tr("Theme imported"));
        onchange.call(());
        onclose.call(());
    };
    let take_code = move |_: MouseEvent| match preview.peek().clone() {
        Some(theme) => take(theme),
        None => consume_context::<Toasts>()
            .complain(words.tr("That doesn't look like a valid theme code")),
    };
    rsx! {
        Dialog { title: words.tr("Import a theme"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
            },
            Intro {}
            Code { code }
            if let Some(theme) = preview() {
                Found { theme }
            }
            button { class: "themes-button themes-wide", r#type: "button", disabled: code.read().trim().is_empty(),
                onclick: take_code,
                Icon { symbol: Symbol::Return, size: 18 }
                {words.tr("Import code")}
            }
            div { class: "themes-or", {words.tr("or")} }
            FromFile { onpick: take }
        }
    }
}

#[component]
fn Intro() -> Element {
    let words = use_words();
    rsx! {
        div { class: "themes-row themes-intro",
            Icon { symbol: Symbol::Inbox, size: 26 }
            p { class: "dim", {words.tr("Paste a code someone shared with you, or pick an exported .json file.")} }
        }
    }
}

#[component]
fn Code(code: Signal<String>) -> Element {
    let words = use_words();
    let mut code = code;
    let mut round = use_signal(|| 0_u32); // the field keeps its own text: a new one in its place holds what was pasted
    let can_paste = use_resource(|| async {
        document::eval(CAN_PASTE)
            .join::<bool>()
            .await
            .unwrap_or(false)
    });
    let paste = move |_: MouseEvent| {
        spawn(async move {
            let text = document::eval(PASTE).join::<String>().await;
            if let Some(text) = text.ok().filter(|text| !text.is_empty()) {
                code.set(text);
                round += 1;
            }
        });
    };
    rsx! {
        div { class: "themes-paste",
            for round in [round()] {
                textarea { key: "{round}", class: "themes-code", rows: "3", placeholder: words.tr("Paste a theme code"),
                    aria_label: words.tr("Paste a theme code"), autocapitalize: "none", autocomplete: "off",
                    spellcheck: "false", initial_value: code.peek().clone(), oninput: move |event| code.set(event.value()),
                }
            }
            if can_paste() == Some(true) {
                IconButton { symbol: Symbol::Paste, label: "Paste from clipboard", onclick: paste }
            }
        }
    }
}

#[component]
fn Found(theme: Custom) -> Element {
    let words = use_words();
    let name = if theme.name.is_empty() {
        words.tr("Untitled theme").to_owned()
    } else {
        theme.name.clone()
    };
    rsx! {
        div { class: "themes-row", role: "status",
            Fingerprint { theme }
            span {
                strong { {name} }
                small { class: "themes-ready", {words.tr("Ready to import")} }
            }
        }
    }
}

#[component]
fn FromFile(onpick: EventHandler<Custom>) -> Element {
    let words = use_words();
    let pick = move |_: MouseEvent| {
        spawn(async move {
            let toasts = consume_context::<Toasts>();
            match pick_file(&KINDS, words).await {
                Ok(Some(file)) => match from_file(&file.bytes) {
                    Some(theme) => onpick.call(theme),
                    None => toasts.complain(words.tr("That doesn't look like a valid theme file")),
                },
                Ok(None) => {}
                Err(why) => toasts.complain(why),
            }
        });
    };
    rsx! {
        button { class: "themes-button themes-wide", r#type: "button", onclick: pick,
            Icon { symbol: Symbol::Upload, size: 18 }
            {words.tr("Pick .json file")}
        }
    }
}
