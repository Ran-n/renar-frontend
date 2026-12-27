/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:24.207035
+ Revised: 	2026/12/27 05:31:35.560659
*/

//! Every colour and size a card is drawn with. The colours are fixed, Gruvbox dark, whatever theme the reader has: a
//! shared picture is seen by people who never opened the app, and must look the same to all of them.

/// Red, green and blue.
pub type Rgb = [u8; 3];

/// A colour that may let what is under it through.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Colour {
    /// Its red, green and blue.
    pub rgb: Rgb,
    /// How solid it is, 0 to 255.
    pub alpha: u8,
}

/// `rgb`, hiding what is under it.
#[must_use]
pub const fn solid(rgb: Rgb) -> Colour {
    Colour { rgb, alpha: 255 }
}

/// `rgb`, letting some of what is under it through.
#[must_use]
pub const fn sheer(rgb: Rgb, alpha: u8) -> Colour {
    Colour { rgb, alpha }
}

pub const BG: Rgb = [40, 40, 40];
/// Nearly solid: the sheet reads as a surface, not a tint.
pub const PANEL: Colour = sheer(BG, 235);
pub const FG: Rgb = [235, 219, 178];
/// What is written on a light fill.
const DARK_TEXT: Rgb = [28, 24, 20];
pub const FG_DIM: Rgb = [168, 153, 132];
pub const ACCENT: Rgb = [254, 128, 25];
/// A series that goes on, a season with more to come, an episode that is out.
pub const GREEN: Rgb = [184, 187, 38];
/// A series that ended.
pub const RED: Rgb = [251, 73, 52];
/// On the calendar, not here yet.
pub const BLUE: Rgb = [131, 165, 152];
/// A season that is all out: not the green of one with more to come.
pub const AQUA: Rgb = [142, 192, 124];
pub const PREMIUM: Rgb = [255, 178, 36];
pub const VERIFIED: Rgb = [0, 144, 255];
pub const TMDB_NAVY: Rgb = [13, 37, 63];
pub const TMDB_GREEN: Rgb = [144, 206, 161];
pub const TMDB_BLUE: Rgb = [1, 180, 228];
pub const TYRIAN: Rgb = [102, 2, 60];
const GARNET: Rgb = [110, 11, 20];

/// The highest grade of each band and its colour, the same bands as every rating chip in the app.
const BANDS: [(i32, Rgb); 8] = [
    (24, GARNET),
    (49, [244, 67, 54]),
    (59, [255, 152, 0]),
    (69, [251, 192, 45]),
    (79, [76, 175, 80]),
    (89, [33, 150, 243]),
    (98, [156, 39, 176]),
    (99, TYRIAN),
];

/// A 100 sweeps the whole spectrum instead of being "more purple".
pub const RAINBOW: [Rgb; 7] = [
    [244, 67, 54],
    [255, 152, 0],
    [255, 235, 59],
    [76, 175, 80],
    [33, 150, 243],
    [63, 81, 181],
    [156, 39, 176],
];

/// The colour of a grade's band.
#[must_use]
pub fn score_colour(grade: i32) -> Rgb {
    let band = BANDS.iter().find(|(highest, _)| grade <= *highest);
    band.map_or(TYRIAN, |(_, colour)| *colour)
}

/// What reads on a fill of `colour`: nearly black on a light one (the yellow band), cream on the rest.
#[must_use]
pub fn text_on(colour: Rgb) -> Rgb {
    let [r, g, b] = colour.map(f64::from);
    let luma = 0.299 * r + 0.587 * g + 0.114 * b;
    if luma > 150.0 { DARK_TEXT } else { FG }
}

/// Nearly black or cream, whichever stands out more on a fill of `colour`: for the small digits of a grid, which need
/// more than the big ones [`text_on`] is for.
#[must_use]
pub fn clearest_on(colour: Rgb) -> Rgb {
    let light = |[r, g, b]: Rgb| {
        let linear = |channel: u8| {
            let part = f64::from(channel) / 255.0;
            if part <= 0.040_45 {
                part / 12.92
            } else {
                ((part + 0.055) / 1.055).powf(2.4)
            }
        };
        0.2126 * linear(r) + 0.7152 * linear(g) + 0.0722 * linear(b) + 0.05
    };
    let ground = light(colour);
    let over_dark = ground / light(DARK_TEXT);
    if over_dark > light(FG) / ground {
        DARK_TEXT
    } else {
        FG
    }
}

pub const CARD_W: f64 = 2160.0;
/// A short wide banner, 9:5, at twice 1080 x 600: what a picture is shared to shrinks it.
pub const CARD_H: f64 = 1200.0;
pub const MARGIN: f64 = 80.0;
pub const POSTER_H_MIN: f64 = 500.0;
pub const POSTER_H_MAX: f64 = 820.0;
pub const POSTER_W_MAX: f64 = 547.0;
/// Between the poster's foot and the text under it.
pub const POSTER_GAP: f64 = 24.0;
/// What the grade badge's size is worked out from.
pub const BADGE_R: f64 = 130.0;

#[cfg(test)]
mod tests {
    use super::{DARK_TEXT, FG, TYRIAN, clearest_on, score_colour, text_on};

    #[test]
    fn a_grade_takes_the_colour_of_its_band() {
        assert_eq!(score_colour(0), [110, 11, 20]);
        assert_eq!(score_colour(24), [110, 11, 20]);
        assert_eq!(score_colour(25), [244, 67, 54]);
        assert_eq!(score_colour(55), [255, 152, 0]);
        assert_eq!(score_colour(65), [251, 192, 45]);
        assert_eq!(score_colour(75), [76, 175, 80]);
        assert_eq!(score_colour(85), [33, 150, 243]);
        assert_eq!(score_colour(98), [156, 39, 176]);
        assert_eq!(score_colour(99), TYRIAN);
    }

    #[test]
    fn a_grade_over_the_top_band_keeps_its_colour() {
        assert_eq!(score_colour(150), TYRIAN);
    }

    #[test]
    fn the_text_is_dark_only_on_a_light_fill() {
        assert_eq!(text_on([251, 192, 45]), [28, 24, 20]);
        assert_eq!(text_on([255, 255, 255]), [28, 24, 20]);
        assert_eq!(text_on([33, 150, 243]), FG);
        assert_eq!(text_on(TYRIAN), FG);
    }

    #[test]
    fn a_small_text_takes_the_side_that_stands_out_more() {
        for grade in [49, 59, 69, 79, 89] {
            assert_eq!(clearest_on(score_colour(grade)), DARK_TEXT, "{grade}");
        }
        for grade in [24, 98, 99] {
            assert_eq!(clearest_on(score_colour(grade)), FG, "{grade}");
        }
    }
}
