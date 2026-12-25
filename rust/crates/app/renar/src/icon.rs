/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:07.779688
+ Revised: 	2026/12/25 13:57:07.779688
*/

//! The icon of the window and of its button on the taskbar, which wears the colours of the theme on screen. The pictures
//! are the Flet app's (its `assets/`), whose `themes.py` picks them by the same rule.

use dioxus::desktop::tao::event::{Event, WindowEvent};
use dioxus::desktop::tao::window::{Icon, Theme as Mode, Window};
use dioxus::desktop::{icon_from_memory, use_wry_event_handler, window};
use dioxus::prelude::*;
use renar_ui_shared::{Nav, Theme};

/// An `.ico` file of the old app's, by the end of its path.
macro_rules! old {
    ($name:expr) => {
        include_bytes!(concat!(
            "../../../../../src/renar_frontend/assets/icon",
            $name,
            ".ico"
        ))
    };
}

macro_rules! themed {
    ($name:expr) => {
        old!(concat!("-theme-", $name))
    };
}

/// The built-in themes' icons, by the theme's name.
static THEMED: [(&str, &[u8]); 17] = [
    ("ayu_dark", themed!("ayu_dark")),
    ("ayu_light", themed!("ayu_light")),
    ("catppuccin", themed!("catppuccin")),
    ("catppuccin_latte", themed!("catppuccin_latte")),
    ("dracula", themed!("dracula")),
    ("everforest", themed!("everforest")),
    ("everforest_light", themed!("everforest_light")),
    ("gruvbox", themed!("gruvbox")),
    ("gruvbox_hard", themed!("gruvbox_hard")),
    ("gruvbox_light", themed!("gruvbox_light")),
    ("light", themed!("light")),
    ("midnight", themed!("midnight")),
    ("monokai", themed!("monokai")),
    ("nord", themed!("nord")),
    ("one_dark", themed!("one_dark")),
    ("solarized_dark", themed!("solarized_dark")),
    ("solarized_light", themed!("solarized_light")),
];
/// For a theme without one, as every custom theme.
static DARK: &[u8] = old!("");
static LIGHT: &[u8] = old!("-light");

/// A window's icon before scaling: 16 pixels in its corner, 32 on the taskbar.
const CORNER: f64 = 16.0;
#[cfg(windows)]
const TASKBAR: f64 = 32.0;

/// The icon file for `theme`.
pub fn of(theme: &Theme) -> &'static [u8] {
    if let Theme::BuiltIn(theme) = theme
        && let Some(icon) = named(theme.name)
    {
        return icon;
    }
    if theme.look().light { LIGHT } else { DARK }
}

fn named(name: &str) -> Option<&'static [u8]> {
    let found = THEMED.iter().find(|(theme, _)| *theme == name);
    found.map(|(_, icon)| *icon)
}

/// The icon file for the screens that follow the system, which is in `mode`.
pub fn of_the_system(mode: Mode) -> &'static [u8] {
    match mode {
        Mode::Light => named("gruvbox_light").unwrap_or(LIGHT),
        _ => named("gruvbox").unwrap_or(DARK),
    }
}

/// Puts `icon`, an `.ico` file, on `window`.
pub fn show(window: &Window, icon: &[u8]) {
    let scale = window.scale_factor();
    window.set_window_icon(drawn(icon, CORNER * scale));
    #[cfg(windows)]
    {
        use dioxus::desktop::tao::platform::windows::WindowExtWindows;
        window.set_taskbar_icon(drawn(icon, TASKBAR * scale));
    }
}

fn drawn(icon: &[u8], side: f64) -> Option<Icon> {
    let Some(picture) = picture(icon, side) else {
        tracing::warn!("an icon file holds no picture");
        return None;
    };
    icon_from_memory(picture)
        .inspect_err(|error| tracing::warn!(%error, "an icon couldn't be drawn"))
        .ok()
}

/// The PNG in the `.ico` file `icon` to show `side` pixels wide: the smallest one that needn't be stretched, or the
/// largest.
fn picture(icon: &[u8], side: f64) -> Option<&[u8]> {
    // a header of 6 bytes, whose last two count the pictures, and 16 bytes about each: its width first (0 is 256), and
    // its length and place last
    let count = u16::from_le_bytes(*icon.get(4..)?.first_chunk()?);
    let about = icon.get(6..)?.chunks_exact(16).take(count.into());
    let width = |about: &[u8]| {
        if about[0] == 0 {
            256.0
        } else {
            f64::from(about[0])
        }
    };
    let best = about.min_by(|one, two| {
        let rank = |about| {
            let missing = side - width(about);
            if missing > 0.0 {
                256.0 + missing
            } else {
                -missing
            }
        };
        rank(one).total_cmp(&rank(two))
    })?;
    let number = |from: usize| {
        let bytes = best.get(from..)?.first_chunk()?;
        usize::try_from(u32::from_le_bytes(*bytes)).ok()
    };
    let (length, start) = (number(8)?, number(12)?);
    icon.get(start..start.checked_add(length)?)
}

/// Keeps the window's icon in the colours on screen. It draws nothing.
#[component]
pub fn WindowIcon() -> Element {
    let nav = use_context::<Nav>();
    let theme = use_context::<Signal<Theme>>();
    let mut mode = use_signal(|| window().theme());
    use_wry_event_handler(move |event, _| {
        if let Event::WindowEvent {
            event: WindowEvent::ThemeChanged(now),
            ..
        } = event
        {
            mode.set(*now);
        }
    });
    let icon = use_memo(move || {
        let (theme, mode) = (theme.read(), mode());
        if nav.follows_the_system() {
            of_the_system(mode)
        } else {
            of(&theme)
        }
    });
    use_effect(move || show(&window(), icon()));
    rsx! {}
}

#[cfg(test)]
mod tests {
    use dioxus::desktop::tao::window::Theme as Mode;
    use renar_platform_settings::Settings;
    use renar_ui_shared::Theme;

    use super::{DARK, LIGHT, THEMED, named, of, of_the_system, picture};

    /// The width a PNG says it has.
    fn width(png: &[u8]) -> u32 {
        assert!(png.starts_with(b"\x89PNG"), "a PNG");
        u32::from_be_bytes(*png[16..].first_chunk().expect("a width"))
    }

    #[test]
    fn every_icon_has_the_picture_for_each_size() {
        let files = THEMED.iter().map(|(_, icon)| *icon);
        for icon in files.chain([DARK, LIGHT]) {
            let widths = [16.0, 20.0, 32.0, 256.0, 400.0]
                .map(|side| width(picture(icon, side).expect("a picture")));
            assert_eq!(widths, [16, 32, 32, 256, 256]);
        }
    }

    #[test]
    fn a_damaged_file_has_no_picture() {
        assert_eq!(picture(b"", 16.0), None);
        assert_eq!(picture(&DARK[..40], 16.0), None);
    }

    #[test]
    fn a_theme_has_its_own_icon_and_a_custom_one_its_mode_s() {
        let settings = Settings::default();
        for (name, icon) in THEMED {
            settings.set("renar.theme", &name);
            assert!(of(&Theme::saved(&settings)) == icon, "{name}");
        }
        for (mode, icon) in [("dark", DARK), ("light", LIGHT)] {
            let spec = format!(r##"{{"name": "Sea", "mode": "{mode}", "seed_color": "#336699"}}"##);
            settings.set("renar.custom_theme", &spec);
            assert!(of(&Theme::saved(&settings)) == icon, "{mode}");
        }
    }

    #[test]
    fn the_system_s_mode_picks_between_the_two_gruvbox() {
        assert!(Some(of_the_system(Mode::Light)) == named("gruvbox_light"));
        assert!(Some(of_the_system(Mode::Dark)) == named("gruvbox"));
    }
}
