/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 01:24:02.616246
+ Revised: 	2026/12/25 02:17:12.667677
*/

//! The phone's bars in the colour of the page between them.

use renar_ui_shared::{Nav, Theme};

/// Paints them for the open screen: the ones before a theme is picked follow the phone's mode, the rest have the theme's colour.
#[cfg(target_os = "android")]
pub fn paint(nav: Nav, theme: &Theme) {
    use renar_platform_android::{Bars, paint_bars};

    let bars = (!nav.follows_the_system()).then(|| {
        let look = theme.look();
        Bars {
            colour: look.get("page").to_string(),
            light: look.light,
        }
    });
    if let Err(error) = paint_bars(bars.as_ref()) {
        tracing::warn!(%error, "the phone's bars couldn't be painted");
    }
}

/// Only a phone has bars.
#[cfg(not(target_os = "android"))]
pub const fn paint(_nav: Nav, _theme: &Theme) {}
