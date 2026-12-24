/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 09:41:10.989073
+ Revised: 	2026/12/24 09:41:10.989073
*/

//! Opening the app on each platform. The stylesheet is in the page itself, so its first frame is already styled.

use dioxus::prelude::*;

#[cfg(any(feature = "desktop", feature = "mobile"))]
fn index() -> String {
    format!(
        r#"<!DOCTYPE html>
<html lang="en">
    <head>
        <title>Renar</title>
        <meta name="viewport" content="width=device-width, initial-scale=1.0, maximum-scale=1.0, user-scalable=no">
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
