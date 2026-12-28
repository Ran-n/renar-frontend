/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:34.659578
+ Revised: 	2026/12/28 12:03:42.161650
*/

//! Picking one of the app's themes, which the account keeps.

mod listed;

use dioxus::prelude::*;
use renar_model_api::{ProfileUpdate, User};
use renar_model_theme::{BUILT_IN, BuiltIn, Mode};
use renar_platform_settings::Settings;
use renar_ui_auth::ended;
use renar_ui_shared::{
    Dialog, Icon, Nav, Screen, Symbol, Theme, Toasts, Words, outlive, use_words,
};

use crate::account::save;
use crate::person::{Badge, PREMIUM};
use crate::tiles::Tile;
use listed::{FILTER, Listed};

const fn symbol(mode: Mode) -> Symbol {
    match mode {
        Mode::Light => Symbol::Sun,
        Mode::Dark => Symbol::Moon,
    }
}

/// The theme's name, if it is one of the app's.
fn use_own() -> Option<&'static str> {
    match &*use_context::<Signal<Theme>>().read() {
        Theme::BuiltIn(theme) => Some(theme.name),
        Theme::Custom(_) => None,
    }
}

/// Paints the app with `theme` once the account has it, unless the reader put on a custom one meanwhile: that is the
/// newer choice, and "Switch back" then returns to this one.
fn pick(theme: &'static BuiltIn, words: Words) -> impl Future<Output = ()> {
    let shown = consume_context::<Signal<Theme>>();
    let before = shown.peek().clone();
    let saving = save(ProfileUpdate {
        theme: Some(theme.name.to_owned()),
        ..ProfileUpdate::default()
    });
    async move {
        match saving.await {
            Ok(_) => put_on(theme, &before, shown),
            Err(error) if ended(&error) => {}
            Err(error) => consume_context::<Toasts>().complain(words.error(&error)),
        }
    }
}

/// The account has `theme`, which was picked while the app was painted with `before`. The account's theme never replaces
/// one made on this device by itself: here the reader asked for it.
fn put_on(theme: &'static BuiltIn, before: &Theme, mut shown: Signal<Theme>) {
    let settings = consume_context::<Settings>();
    let theme = Theme::BuiltIn(theme);
    theme.save(&settings);
    let now = shown.peek().clone();
    if matches!(now, Theme::Custom(_)) && now != *before {
        now.save(&settings);
    } else {
        shown.set(theme);
    }
}

/// The row that opens the picker.
#[component]
pub fn ThemeTile(user: User) -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    let mut saving = use_signal(|| false);
    let about = (!user.is_premium).then(|| words.tr("Unlock more themes with Premium").to_owned());
    let picked = move |theme: &'static BuiltIn| {
        open.set(false);
        if saving() {
            let line = words.tr("Still saving the last change.");
            return consume_context::<Toasts>().complain(line);
        }
        saving.set(true);
        // also when the screen is left meanwhile: over a custom theme nothing else would paint it
        let picking = outlive(pick(theme, words));
        spawn(async move {
            picking.await;
            saving.set(false);
        });
    };
    rsx! {
        Tile { lead: Symbol::Palette, title: words.tr("Theme"), about, onclick: move |()| open.set(true) }
        if open() {
            Picker { user, onpick: picked, onclose: move |()| open.set(false) }
        }
    }
}

#[component]
fn Picker(user: User, onpick: EventHandler<&'static BuiltIn>, onclose: EventHandler) -> Element {
    let words = use_words();
    let nav = use_context::<Nav>();
    let settings = use_context::<Settings>();
    let listed = use_signal(|| Listed::saved(&settings, user.id));
    let current = use_own();
    let press = move |theme: &'static BuiltIn| {
        if theme.premium && !user.is_premium {
            onclose.call(());
            nav.go(Screen::Premium);
        } else if current == Some(theme.name) {
            onclose.call(());
        } else {
            onpick.call(theme);
        }
    };
    rsx! {
        Dialog { title: words.tr("Theme"), onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Close")} }
            },
            Filter { listed, user: user.id }
            div { class: "profile-themes",
                for theme in BUILT_IN.iter().filter(|theme| listed().has(theme)) {
                    Row {
                        key: "{theme.name}", theme: theme.name, selected: current == Some(theme.name),
                        locked: theme.premium && !user.is_premium, onpress: press,
                    }
                }
            }
        }
    }
}

#[component]
fn Filter(listed: Signal<Listed>, user: i64) -> Element {
    let words = use_words();
    let mut listed = listed;
    rsx! {
        div { class: "profile-filter",
            for choice in Listed::CHOICES {
                button { key: "{choice.code()}", r#type: "button", aria_pressed: listed() == choice,
                    class: if listed() == choice { "profile-on" },
                    onclick: move |_| {
                        listed.set(choice);
                        consume_context::<Settings>().set(&format!("{FILTER}.{user}"), &choice.code());
                    },
                    if let Listed::Only(mode) = choice {
                        Icon { symbol: symbol(mode), size: 12 }
                    }
                    {choice.label(words)}
                }
            }
        }
    }
}

/// One theme, by its saved name.
#[component]
fn Row(
    theme: &'static str,
    selected: bool,
    locked: bool,
    onpress: EventHandler<&'static BuiltIn>,
) -> Element {
    let words = use_words();
    let Some(theme) = BuiltIn::named(theme) else {
        return rsx! {};
    };
    let (mode, name) = if theme.light {
        (Mode::Light, words.tr("Light theme"))
    } else {
        (Mode::Dark, words.tr("Dark theme"))
    };
    let look = match (selected, locked) {
        (true, _) => "profile-on",
        (false, true) => "profile-locked",
        (false, false) => "",
    };
    rsx! {
        button { r#type: "button", aria_pressed: selected, onclick: move |_| onpress.call(theme),
            class: look,
            span { class: "profile-theme-name", {words.tr(theme.label)} }
            if theme == BuiltIn::default_one() {
                em { title: words.tr("Default theme"), {words.tr("Default")} }
            }
            span { class: if theme.light { "profile-sun" } else { "profile-moon" }, role: "img", aria_label: name,
                Icon { symbol: symbol(mode), size: 14 }
            }
            span { class: "profile-crown",
                if locked {
                    Badge { art: PREMIUM, size: 14, label: words.tr("Requires Premium") }
                }
            }
        }
    }
}

#[cfg(test)]
mod tests;
