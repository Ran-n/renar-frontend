/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:15.777546
+ Revised: 	2026/12/25 13:52:15.777546
*/

//! The grade pills: the big one in a card's corner, with the mark of whose grade it is under it, and the small one
//! beside a commenter's name. Both are the capsule every rating chip of the app is: the colour of the grade's band,
//! letting the picture through, a rainbow for a 100.

use crate::canvas::{Canvas, sweep};
use crate::draw_text::{Look, write};
use crate::font::Font;
use crate::icons::{Source, source_mark};
use crate::kit::Kit;
use crate::measure::{Anchor, Weight};
use crate::palette::{FG_DIM, RAINBOW, Rgb, TYRIAN, score_colour, sheer, text_on};
use crate::shapes::{Area, rounded};

/// How solid a capsule is.
const CHIP_ALPHA: u8 = 140;
/// Tyrian purple, a 99, is dark already: let through, the text and the picture behind would fight.
const TYRIAN_ALPHA: u8 = 242;

/// A grade as a badge shows it: `None` is the empty "—".
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Grade {
    /// The grade itself, which a pill keeps between 0 and 100.
    pub value: Option<i32>,
    /// Whose grade it is, which picks the mark drawn under the big pill.
    pub source: Option<Source>,
}

/// The grade a pill prints: kept between 0 and 100.
pub fn shown(value: i32) -> i32 {
    value.clamp(0, 100)
}

/// A capsule's size for `text`: the number's own ink and the room every pill leaves around it, worked out from `r`.
pub fn pill_size(font: &Font<'_>, text: &str, r: f64) -> (f64, f64) {
    let ink = font.ink(text);
    (
        ink.width + 2.0 * r * 0.4,
        ink.top + ink.below + 2.0 * r * 0.34,
    )
}

/// The size of a pill's digits.
pub fn pill_font(kit: &Kit, r: f64) -> Font<'static> {
    kit.font(Weight::ExtraBold, (r * 0.6).round_ties_even().max(18.0))
}

/// Draws the capsule of `value` in `area`, whole pixels. Answers the colour its number is matched against.
fn capsule(canvas: &mut Canvas, value: Option<i32>, area: Area) -> Rgb {
    let shape = rounded(area, area.h / 2.0);
    if value == Some(100) {
        let ends = ((area.x, area.y), (area.x + area.w, area.y));
        if let Some(colours) = sweep(&RAINBOW, ends.0, ends.1, CHIP_ALPHA) {
            canvas.shade(shape.as_ref(), &colours);
        }
        return RAINBOW[3];
    }
    let colour = value.map_or(FG_DIM, score_colour);
    let alpha = if colour == TYRIAN {
        TYRIAN_ALPHA
    } else {
        CHIP_ALPHA
    };
    canvas.fill(shape.as_ref(), sheer(colour, alpha));
    colour
}

/// Where a pill goes: its middle and its size.
#[derive(Debug, Clone, Copy, PartialEq)]
struct Pill {
    cx: f64,
    cy: f64,
    wide: f64,
    tall: f64,
}

/// Draws the capsule on whole pixels, then `text` in its middle. The capsule is ground enough for the digits: they
/// get no halo.
fn pill(canvas: &mut Canvas, value: Option<i32>, text: (&str, Font<'static>), at: Pill) {
    let area = Area::new(
        (at.cx - at.wide / 2.0).round_ties_even(),
        (at.cy - at.tall / 2.0).round_ties_even(),
        at.wide.round_ties_even(),
        at.tall.round_ties_even(),
    );
    let colour = capsule(canvas, value, area);
    let look = Look::new(text.1, text_on(colour), Anchor::MIDDLE);
    write(canvas, (at.cx, at.cy.round_ties_even()), text.0, &look);
}

/// Draws the big grade pill with its top right corner at `corner`. It hugs that corner however wide its number is.
/// The mark of whose grade it is goes close under it; an empty pill has none.
pub fn grade_badge(canvas: &mut Canvas, kit: &Kit, corner: (f64, f64), badge: (Grade, f64)) {
    let (grade, r) = badge;
    let value = grade.value.map(shown);
    let text = value.map_or_else(|| "—".to_owned(), |value| value.to_string());
    let font = pill_font(kit, r);
    let (wide, tall) = pill_size(&font, &text, r);
    let (cx, cy) = (corner.0 - wide / 2.0, corner.1 + tall / 2.0);
    pill(canvas, value, (&text, font), Pill { cx, cy, wide, tall });
    if let (Some(_), Some(source)) = (value, grade.source) {
        let top = (cy + tall / 2.0 + r * 0.12).round_ties_even();
        source_mark(canvas, kit, source, (cx, top, (r * 0.5).round_ties_even()));
    }
}

/// Draws the small pill of a commenter's own grade with its right edge at `spot.0` and its middle at `spot.1`; the
/// same pill as the big one, worked out from a smaller `r`. Answers its width, for what goes to its left.
pub fn mini_grade_pill(canvas: &mut Canvas, kit: &Kit, spot: (f64, f64), grade: (i32, f64)) -> f64 {
    let ((right, cy), (value, r)) = (spot, grade);
    let value = shown(value);
    let text = value.to_string();
    let font = pill_font(kit, r);
    let (wide, tall) = pill_size(&font, &text, r);
    let at = Pill {
        cx: right - wide / 2.0,
        cy,
        wide,
        tall,
    };
    pill(canvas, Some(value), (&text, font), at);
    wide
}

#[cfg(test)]
mod tests {
    use super::shown;

    #[test]
    fn a_grade_out_of_range_is_shown_at_its_end() {
        assert_eq!(
            (shown(-5), shown(0), shown(87), shown(140)),
            (0, 0, 87, 100)
        );
    }
}
