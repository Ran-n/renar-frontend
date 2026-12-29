/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:10.989073
+ Revised: 	2026/12/29 21:51:37.974034
*/

//! Opening the app on each platform. The stylesheet and the theme are in the page itself, so its first frame already
//! looks right.

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_ui_auth::SERVER;
#[cfg(any(feature = "desktop", feature = "mobile", feature = "web"))]
use renar_ui_shared::{Theme, painted, painted_as_the_system};

#[cfg(any(feature = "desktop", feature = "mobile"))]
const STAND_INS: &str = r#"
if (typeof FinalizationRegistry === "undefined")
    window.FinalizationRegistry = class { register() {} unregister() { return false } };
if (typeof WeakRef === "undefined")
    window.WeakRef = class { constructor(target) { this.target = target } deref() { return this.target } };
"#;

/// A picture that fails gives way to the icon under it, instead of showing the browser's torn page. Neither event climbs
/// the page, so they are caught on their way down.
#[cfg(any(feature = "desktop", feature = "mobile", feature = "web"))]
pub const PICTURES: &str = r#"
for (const [event, shown] of [["error", "hidden"], ["load", ""]])
    document.addEventListener(event, ({ target }) => {
        if (target instanceof HTMLImageElement) target.style.visibility = shown;
    }, true);
"#;

/// The page the app starts from, in its `colours`.
#[cfg(any(feature = "desktop", feature = "mobile"))]
fn index(colours: &str) -> String {
    let styles = renar_ui_workspace::styles();
    format!(
        r#"<!DOCTYPE html>
<html lang="en">
    <head>
        <title>Renar</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <!-- Dioxus needs FinalizationRegistry and WeakRef (Chrome 84); without them an older Android WebView draws
             nothing. These stand-ins only keep a removed node's listeners a while longer. -->
        <script>{STAND_INS}{PICTURES}</script>
        <style>{styles} {colours}</style>
        <!-- CUSTOM HEAD -->
    </head>
    <body>
        <div id="main"></div>
        <!-- MODULE LOADER -->
    </body>
</html>
"#
    )
}

/// Puts the styles and the first colours in the page, which `index.html` can't hold: they are the app's own.
#[cfg(feature = "web")]
fn dress(colours: &str) {
    let Some(page) = web_sys::window().and_then(|window| window.document()) else {
        return;
    };
    let styles = format!("{} {colours}", renar_ui_workspace::styles());
    let added = page.create_element("style").and_then(|style| {
        style.set_text_content(Some(&styles));
        page.head()
            .map_or(Ok(()), |head| head.append_child(&style).map(drop))
    });
    if added.is_err() {
        tracing::error!("the styles couldn't be put in the page");
    }
}

/// The colours of the screen the app will open with.
#[cfg(any(feature = "desktop", feature = "mobile", feature = "web"))]
fn first_colours(api: &Api, settings: &Settings) -> String {
    if follows_the_system(api, settings) {
        painted_as_the_system()
    } else {
        painted(&Theme::saved(settings))
    }
}

/// Whether that screen has the system's look: signing in does, until a theme is picked on this device.
#[cfg(any(feature = "desktop", feature = "mobile", feature = "web"))]
fn follows_the_system(api: &Api, settings: &Settings) -> bool {
    !api.has_session() && !Theme::is_picked(settings)
}

/// Right-clicking a text field opens `WebView2`'s own menu, with copy and paste in it. In a release build Dioxus keeps
/// that menu from the whole page, by a listener this one is ahead of; everywhere else it stays away.
#[cfg(all(feature = "desktop", not(feature = "mobile")))]
const FIELD_MENU: &str = r#"
const TYPED = ["button", "checkbox", "color", "file", "image", "radio", "range", "reset", "submit"]
    .reduce((fields, type) => `${fields}:not([type=${type}])`, "input");
window.addEventListener("contextmenu", event => {
    if (event.target instanceof Element && event.target.closest(`${TYPED}, textarea`))
        event.stopImmediatePropagation();
}, true);
"#;

/// The window's title, by which a second start finds the first one's.
#[cfg(all(feature = "desktop", not(feature = "mobile")))]
pub fn title() -> String {
    use renar_platform_vault::{is_trial, rehearsal};

    match rehearsal::name() {
        Some(run) => format!("Renar test {run}"),
        None if is_trial() => "Renar trial".to_owned(),
        None => "Renar".to_owned(),
    }
}

/// The window and the page in it.
#[cfg(all(feature = "desktop", not(feature = "mobile")))]
fn desktop(api: &Api, settings: &Settings) -> dioxus::desktop::Config {
    use dioxus::desktop::{Config, WindowBuilder};

    let window = WindowBuilder::new()
        .with_title(title())
        .with_inner_size(crate::window::FIRST);
    let icon = if follows_the_system(api, settings) {
        None
    } else {
        Some(crate::icon::of(&Theme::saved(settings)))
    };
    let known = settings.clone();
    Config::new()
        .with_window(window)
        .with_menu(None)
        .with_custom_index(index(&first_colours(api, settings)))
        .with_custom_head(format!("<script>{FIELD_MENU}</script>"))
        .with_on_window(move |window, _| {
            crate::window::restore(&window, &known);
            crate::icon::show(
                &window,
                icon.unwrap_or_else(|| crate::icon::of_the_system(window.theme())),
            );
        })
}

/// Starts `app`, which finds the server and this device's settings in its context.
pub fn launch(app: fn() -> Element) {
    let settings = Settings::open();
    let api = Api::open(settings.get::<String>(SERVER).as_deref());
    #[cfg(feature = "mobile")]
    {
        let config =
            dioxus::mobile::Config::new().with_custom_index(index(&first_colours(&api, &settings)));
        dioxus::LaunchBuilder::mobile()
            .with_cfg(config)
            .with_context(api)
            .with_context(settings)
            .launch(app);
    }
    #[cfg(all(feature = "desktop", not(feature = "mobile")))]
    {
        #[cfg(windows)]
        if crate::web_view::is_missing() {
            return crate::web_view::tell(renar_ui_shared::saved_language(&settings));
        }
        dioxus::LaunchBuilder::desktop()
            .with_cfg(desktop(&api, &settings))
            .with_context(api)
            .with_context(settings)
            .launch(app);
    }
    #[cfg(feature = "web")]
    {
        dress(&first_colours(&api, &settings));
        dioxus::LaunchBuilder::web()
            .with_context(api)
            .with_context(settings)
            .launch(app);
    }
    #[cfg(not(any(feature = "desktop", feature = "mobile", feature = "web")))]
    {
        drop((app, api, settings));
        tracing::error!("built without the `desktop`, `mobile` or `web` feature: nothing to open");
    }
}
