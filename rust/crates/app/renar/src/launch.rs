/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:10.989073
+ Revised: 	2026/12/25 02:50:49.296042
*/

//! Opening the app on each platform. The stylesheet and the theme are in the page itself, so its first frame already
//! looks right.

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_platform_settings::Settings;
use renar_ui_auth::SERVER;
#[cfg(any(feature = "desktop", feature = "mobile"))]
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
#[cfg(any(feature = "desktop", feature = "mobile"))]
const PICTURES: &str = r#"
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

/// The colours of the screen the app will open with.
#[cfg(any(feature = "desktop", feature = "mobile"))]
fn first_colours(api: &Api, settings: &Settings) -> String {
    if api.has_session() {
        painted(&Theme::saved(settings))
    } else {
        painted_as_the_system()
    }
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
        use dioxus::desktop::{Config, LogicalSize, WindowBuilder};
        let window = WindowBuilder::new()
            .with_title("Renar")
            .with_inner_size(LogicalSize::new(412.0, 892.0));
        let config = Config::new()
            .with_window(window)
            .with_menu(None)
            .with_custom_index(index(&first_colours(&api, &settings)));
        dioxus::LaunchBuilder::desktop()
            .with_cfg(config)
            .with_context(api)
            .with_context(settings)
            .launch(app);
    }
    #[cfg(not(any(feature = "desktop", feature = "mobile")))]
    {
        drop((app, api, settings));
        tracing::error!("built without the `desktop` or `mobile` feature: nothing to open");
    }
}
