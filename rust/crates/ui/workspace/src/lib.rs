/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:21:54.012259
+ Revised: 	2026/12/28 04:18:26.951248
*/

//! The app's frame: it draws the open screen and the ones kept under it, keeps the tab bar, and runs the session.

mod back;
mod bars;
mod links;
mod returns;
mod screens;
mod session;

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_ui_auth::opening_screen;
use renar_ui_explore::Handed;
use renar_ui_library::Library;
use renar_ui_shared::{
    Account, Changes, Dialogs, Nav, STYLES, Screen, Theme, ToastLayer, Toasts, Trail, Words,
    painted, painted_as_the_system, saved_language, use_dialog_focus, use_marked_page,
    use_status_colours, use_the_region_s_portuguese,
};
use renar_ui_social::Social;
use renar_ui_stats::{BadgeQueue, Numbers};

use back::BackGesture;
use returns::Returns;
use screens::OneScreen;
use session::Session;

/// Every screen's styles, for the page before its first frame.
#[must_use]
pub fn styles() -> String {
    [
        STYLES,
        renar_ui_auth::STYLES,
        renar_ui_security::STYLES,
        renar_ui_home::STYLES,
        renar_ui_lists::STYLES,
        renar_ui_library::STYLES,
        renar_ui_explore::STYLES,
        renar_ui_upcoming::STYLES,
        renar_ui_watch::STYLES,
        renar_ui_title::STYLES,
        renar_ui_talk::STYLES,
        renar_ui_book::STYLES,
        renar_ui_stats::STYLES,
        renar_ui_profile::STYLES,
        renar_ui_themes::STYLES,
        renar_ui_about::STYLES,
        renar_ui_data::STYLES,
        renar_ui_social::STYLES,
        renar_ui_update::STYLES,
        renar_ui_share::STYLES,
    ]
    .concat()
}

/// The whole app. It finds the server ([`Api`]) and this device's [`Settings`] in the context. `children` show nothing:
/// they are the platform's own parts, which follow the theme and the open screen from in here.
#[component]
pub fn App(children: Element) -> Element {
    let api = use_context::<Api>();
    let settings = use_context::<Settings>();
    let theme = use_signal(|| Theme::saved(&settings));
    use_context_provider(|| theme);
    let lang = use_signal(|| saved_language(&settings));
    use_context_provider(|| Words::new(lang));
    use_marked_page();
    use_the_region_s_portuguese();
    use_context_provider(Account::new);
    use_status_colours();
    use_context_provider(Changes::new);
    use_context_provider(Dialogs::new);
    use_dialog_focus();
    use_context_provider(Toasts::new);
    use_context_provider(Library::new);
    use_context_provider(Handed::new);
    use_context_provider(Numbers::new);
    use_context_provider(BadgeQueue::new);
    use_context_provider(Social::new);
    renar_ui_share::use_sharer();
    renar_ui_update::use_updates();
    session::use_saved_server();
    let first = if api.has_session() {
        opening_screen(&settings)
    } else {
        Screen::SignIn
    };
    let trail = use_signal(|| Trail::new(first));
    let nav = use_context_provider(|| Nav::new(trail));
    links::use_links();
    let colours = use_memo(move || {
        let theme = theme.read(); // watched even while it isn't shown: picking one ends following the system
        if nav.follows_the_system() {
            painted_as_the_system()
        } else {
            painted(&theme)
        }
    });
    use_effect(move || bars::paint(nav, &theme.read()));
    rsx! {
        style { {colours()} }
        if !nav.is_signed_out() {
            Session {}
            Returns {}
        }
        for layer in nav.layers() {
            div {
                key: "{layer.key}", class: if layer.open { "layer" } else { "layer under" },
                "data-screen": cfg!(debug_assertions).then(|| layer.screen.name()),
                OneScreen { number: layer.key, screen: layer.screen.clone() }
            }
        }
        renar_ui_update::UpdateBanner {}
        renar_ui_share::ShareSheet {}
        ToastLayer {}
        BackGesture {}
        {children}
    }
}
