/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.943144
+ Revised: 	2026/12/25 02:50:44.943144
*/

//! The colours readers pick for their names, made to be read on every page.

use renar_model_theme::{Hex, Mode};
use renar_ui_shared::Theme;

/// The hardest surface a name is drawn on, in a light theme and in a dark one (the theme crate's own two).
const LIGHT_SURFACE: Hex = Hex([0xda; 3]);
const DARK_SURFACE: Hex = Hex([0x39; 3]);

/// Whether a colour can vanish into the page: black, white and the greys, or nearly so.
pub fn is_faint(colour: Hex) -> bool {
    let [r, g, b] = colour.0.map(|channel| f64::from(channel) / 255.0);
    let (max, min) = (r.max(g).max(b), r.min(g).min(b));
    let lightness = f64::midpoint(max, min);
    let spread = if lightness <= 0.5 {
        max + min
    } else {
        2.0 - max - min
    };
    let saturation = if spread > 0.0 {
        (max - min) / spread
    } else {
        0.0
    };
    saturation < 0.15 || !(0.15..=0.9).contains(&lightness)
}

/// The colour a reader picked, when it is one.
pub fn parsed(colour: Option<&String>) -> Option<Hex> {
    colour.and_then(|colour| colour.parse().ok())
}

/// The style of a name in `colour`, moved until it reads on the page. No colour, or one that isn't, has none.
pub fn name_style(colour: Option<&String>, surface: Hex) -> Option<(String, bool)> {
    let colour = parsed(colour)?;
    Some((
        format!("color: {}", colour.readable_on(surface)),
        is_faint(colour),
    ))
}

/// The surface names are drawn on in `theme`.
pub fn surface(theme: &Theme) -> Hex {
    let light = match theme {
        Theme::BuiltIn(theme) => theme.light,
        Theme::Custom(theme) => theme.mode == Mode::Light,
    };
    if light { LIGHT_SURFACE } else { DARK_SURFACE }
}

#[cfg(test)]
mod tests {
    use renar_model_theme::Hex;

    use super::{DARK_SURFACE, LIGHT_SURFACE, is_faint, name_style};

    #[test]
    fn a_name_is_readable_on_both_kinds_of_page() {
        for colour in ["#000000", "#ffffff", "#ff0000", "#336699"] {
            for surface in [LIGHT_SURFACE, DARK_SURFACE] {
                let (style, _) = name_style(Some(&colour.to_owned()), surface).expect("a colour");
                let shown: Hex = style
                    .trim_start_matches("color: ")
                    .parse()
                    .expect("a colour");
                assert!(shown.contrast(surface) >= 4.5, "{colour} on {surface}");
            }
        }
    }

    #[test]
    fn what_is_no_colour_never_reaches_the_page() {
        for wrong in ["red; background: url(x)", "", "#12"] {
            assert_eq!(name_style(Some(&wrong.to_owned()), DARK_SURFACE), None);
        }
    }

    #[test]
    fn only_a_colour_that_could_vanish_gets_the_glow() {
        assert!(is_faint(Hex([0; 3])) && is_faint(Hex([255; 3])) && is_faint(Hex([128; 3])));
        assert!(!is_faint(Hex([200, 40, 40])));
    }
}
