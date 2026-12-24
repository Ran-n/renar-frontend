/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:10.989073
+ Revised: 	2026/12/24 23:00:17.683035
*/

//! Opening the app on each platform. The stylesheet is in the page itself, so its first frame is already styled.

use dioxus::prelude::*;

#[cfg(any(feature = "desktop", feature = "mobile"))]
const STAND_INS: &str = r#"
if (typeof FinalizationRegistry === "undefined")
    window.FinalizationRegistry = class { register() {} unregister() { return false } };
if (typeof WeakRef === "undefined")
    window.WeakRef = class { constructor(target) { this.target = target } deref() { return this.target } };
"#;

/// The page the app starts from.
#[cfg(any(feature = "desktop", feature = "mobile"))]
fn index() -> String {
    format!(
        r#"<!DOCTYPE html>
<html lang="en">
    <head>
        <title>Renar</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
        <!-- Dioxus needs FinalizationRegistry and WeakRef (Chrome 84); without them an older Android WebView draws
             nothing. These stand-ins only keep a removed node's listeners a while longer. -->
        <script>{STAND_INS}</script>
        <style>{}</style>
        <!-- CUSTOM HEAD -->
    </head>
    <body>
        <div id="main"></div>
        <!-- MODULE LOADER -->
    </body>
</html>
"#,
        renar_ui_shared::STYLES
    )
}

/// Starts `app`.
pub fn launch(app: fn() -> Element) {
    #[cfg(feature = "mobile")]
    {
        let config = dioxus::mobile::Config::new().with_custom_index(index());
        dioxus::LaunchBuilder::mobile().with_cfg(config).launch(app);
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
            .with_custom_index(index());
        dioxus::LaunchBuilder::desktop()
            .with_cfg(config)
            .launch(app);
    }
    #[cfg(not(any(feature = "desktop", feature = "mobile")))]
    dioxus::launch(app);
}
