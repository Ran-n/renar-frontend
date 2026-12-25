/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.223132
+ Revised: 	2026/12/25 02:50:29.223132
*/

//! The colours of a series' progress: the reader's own with premium, else the theme's.

use renar_model_api::User;
use renar_model_theme::{Hex, Look};

/// The hardest surface text has to read on, on dark themes and on light ones (the theme crate's own numbers).
const BACKDROPS: (Hex, Hex) = (Hex([0x39; 3]), Hex([0xda; 3]));
/// Under this saturation a colour is black, white or grey to the eye, and so it is outside these lightnesses.
const LEAST_SATURATION: f64 = 0.15;
const DARKEST: f64 = 0.15;
const LIGHTEST: f64 = 0.9;

/// Whether `colour` could vanish on a surface, being nearly black, white or grey: it is drawn with an edge or a glow.
#[must_use]
pub fn is_neutral(colour: Hex) -> bool {
    let [r, g, b] = colour.0.map(|channel| f64::from(channel) / 255.0);
    let (most, least) = (r.max(g).max(b), r.min(g).min(b));
    let (sum, range) = (most + least, most - least);
    let lightness = sum / 2.0;
    let whole = if lightness <= 0.5 { sum } else { 2.0 - sum };
    let saturation = if range > 0.0 { range / whole } else { 0.0 };
    saturation < LEAST_SATURATION || !(DARKEST..=LIGHTEST).contains(&lightness)
}

/// `colour` with an opacity, as CSS.
#[must_use]
pub fn faded(colour: Hex, opacity: f64) -> String {
    let [r, g, b] = colour.0;
    format!("rgb({r} {g} {b} / {opacity})")
}

/// `colour` as text on this look's surfaces: moved in lightness only when it wouldn't read.
#[must_use]
pub fn as_text(colour: Hex, look: &Look) -> Hex {
    let (dark, light) = BACKDROPS;
    colour.readable_on(if look.light { light } else { dark })
}

/// One figure's colour, in every form it is drawn in; all are CSS.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Tint {
    /// The colour itself.
    pub fill: String,
    /// The same, faint, behind text.
    pub soft: String,
    /// The same as text.
    pub text: String,
    /// The colour of the edge a neutral one needs.
    pub rim: Option<String>,
    /// The colour of the glow its text needs when neutral.
    pub glow: Option<String>,
}

impl Tint {
    /// `colour` on the surfaces of `look`.
    #[must_use]
    pub fn new(colour: Hex, look: &Look) -> Self {
        let (text, edge) = (as_text(colour, look), look.get("on_surface"));
        Self {
            fill: colour.to_string(),
            soft: faded(colour, 0.16),
            text: text.to_string(),
            rim: is_neutral(colour).then(|| faded(edge, 0.4)),
            glow: is_neutral(text).then(|| faded(edge, 0.5)),
        }
    }
}

/// What Home's cards are painted with.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ProgressColours {
    /// The season's progress.
    pub season: Tint,
    /// The whole series' progress.
    pub series: Tint,
    /// "In progress", the fill of the large card's label and button.
    pub status: String,
    /// Text on it.
    pub on_status: String,
}

impl ProgressColours {
    /// `look`'s colours, with the reader's `season` and `series` ones where they are set.
    #[must_use]
    pub fn new(look: &Look, season: Option<&str>, series: Option<&str>) -> Self {
        let own = |colour: Option<&str>, name| {
            let own = colour.and_then(|colour| colour.parse().ok());
            Tint::new(own.unwrap_or_else(|| look.get(name)), look)
        };
        let status = look.get("accent_yellow");
        Self {
            season: own(season, "accent_yellow"),
            series: own(series, "accent_blue"),
            status: status.to_string(),
            on_status: status.text_on().to_string(),
        }
    }

    /// The colours `user` sees: their own while they have premium.
    #[must_use]
    pub fn of(look: &Look, user: Option<&User>) -> Self {
        let user = user.filter(|user| user.is_premium);
        Self::new(
            look,
            user.and_then(|user| user.home_season_color.as_deref()),
            user.and_then(|user| user.home_series_color.as_deref()),
        )
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::User;
    use renar_model_theme::{BUILT_IN, BuiltIn, Hex, Look};

    use super::{BACKDROPS, ProgressColours, Tint, as_text, is_neutral};

    #[test]
    fn black_white_and_grey_are_neutral_and_a_plain_colour_is_not() {
        for grey in [[0; 3], [255; 3], [0x80; 3], [0x82, 0x80, 0x7e]] {
            assert!(is_neutral(Hex(grey)), "{grey:?}");
        }
        for colour in [[0xfa, 0xbd, 0x2f], [0x83, 0xa5, 0x98], [0xff, 0, 0]] {
            assert!(!is_neutral(Hex(colour)), "{colour:?}");
        }
    }

    #[test]
    fn a_neutral_colour_gets_an_edge_and_its_text_a_glow() {
        let look = Look::from(BuiltIn::default_one());
        let white = Tint::new(Hex([255; 3]), &look);
        assert!(white.rim.is_some() && white.glow.is_some());
        let red = Tint::new(Hex([0xe5, 0x73, 0x73]), &look);
        assert_eq!((red.rim, red.glow), (None, None));
    }

    #[test]
    fn a_readers_colours_count_only_with_premium() {
        let look = Look::from(BuiltIn::default_one());
        let user = |is_premium| User {
            is_premium,
            home_season_color: Some("#ff0000".into()),
            ..User::default()
        };
        let theme = ProgressColours::of(&look, None);
        assert_eq!(ProgressColours::of(&look, Some(&user(false))), theme);
        let own = ProgressColours::of(&look, Some(&user(true)));
        assert_eq!(own.season.fill, "#ff0000");
        assert_eq!(own.series, theme.series);
    }

    #[test]
    fn every_accent_reads_as_text_in_every_theme() {
        for theme in &BUILT_IN {
            let look = Look::from(theme);
            let backdrop = if look.light { BACKDROPS.1 } else { BACKDROPS.0 };
            for name in ["accent_yellow", "accent_blue"] {
                let text = as_text(look.get(name), &look);
                assert!(text.contrast(backdrop) >= 4.5, "{} {name}", theme.name);
            }
        }
    }
}
