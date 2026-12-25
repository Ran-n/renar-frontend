/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:19.721417
+ Revised: 	2026/12/25 13:52:19.721417
*/

//! The small drawn marks: whose average a grade is, and the likes and dislikes of a comment.

use crate::canvas::{Canvas, sweep};
use crate::draw_text::{Look, write};
use crate::kit::Kit;
use crate::measure::{Anchor, Measure, Weight};
use crate::num::px;
use crate::palette::{FG, TMDB_BLUE, TMDB_GREEN, TMDB_NAVY, solid};
use crate::shapes::{Area, polygon, rounded};

/// Whose grade a badge shows.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Source {
    /// The average of Renar's readers: Renar's mark.
    Renar,
    /// TMDB's own: its mark.
    Tmdb,
    /// The two blended; it has no mark.
    Overall,
    /// The reader's own grade; it has no mark, so the number stands alone.
    Own,
}

/// TMDB's mark as the app draws it: a navy tile with the pill, green to blue, across its middle.
fn tmdb_mark(canvas: &mut Canvas, left: f64, top: f64, side: f64) {
    let tile = rounded(Area::new(left, top, side, side), side * 0.22);
    canvas.fill(tile.as_ref(), solid(TMDB_NAVY));
    let (wide, tall) = (side * 0.62, side * 0.24);
    let pill = Area::new(
        left + (side - wide) / 2.0,
        top + (side - tall) / 2.0,
        wide,
        tall,
    );
    let ends = ((pill.x, pill.y), (pill.x + wide, pill.y));
    if let Some(colours) = sweep(&[TMDB_GREEN, TMDB_BLUE], ends.0, ends.1, 255) {
        canvas.shade(rounded(pill, tall / 2.0).as_ref(), &colours);
    }
}

/// Draws the mark of `source`, `side` pixels wide, centred on `centre` with its top at `top`. The blend and the
/// reader's own grade have none.
pub fn source_mark(canvas: &mut Canvas, kit: &Kit, source: Source, place: (f64, f64, f64)) {
    let (centre, top, side) = place;
    match source {
        Source::Renar => {
            if let Some(mark) = kit.mark(side) {
                let left = px(centre - f64::from(mark.width()) / 2.0);
                canvas.paste(&mark, (left, px(top)), 1.0);
            }
        }
        Source::Tmdb => tmdb_mark(canvas, f64::from(px(centre - side / 2.0)), top, side),
        Source::Overall | Source::Own => {}
    }
}

/// Which way a reaction's arrow points.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Thumb {
    Up,
    Down,
}

/// A like or a dislike: an arrow with its count. `x` is the arrow's left edge, `cy` the middle both are drawn on.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Reaction {
    pub x: f64,
    pub cy: f64,
    pub thumb: Thumb,
    pub count: i32,
    pub scale: f64,
}

/// Draws a reaction straight onto the card, with no chip behind it. Answers its width.
pub fn reaction_pill(canvas: &mut Canvas, kit: &Kit, reaction: Reaction) -> f64 {
    let scale = reaction.scale;
    let (wide, half) = (15.0 * scale, 7.0 * scale);
    let (left, top) = (
        reaction.x.round_ties_even(),
        (reaction.cy - half).round_ties_even(),
    );
    let (right, bottom) = (
        left + wide.round_ties_even(),
        top + (2.0 * half).round_ties_even(),
    );
    let middle = f64::midpoint(left, right);
    let arrow = match reaction.thumb {
        Thumb::Up => [(left, bottom), (right, bottom), (middle, top)],
        Thumb::Down => [(left, top), (right, top), (middle, bottom)],
    };
    canvas.fill(polygon(&arrow).as_ref(), solid(FG));
    let font = kit.font(Weight::Medium, (16.0 * scale).round_ties_even());
    let count = reaction.count.to_string();
    let text_x = reaction.x + wide + 10.0 * scale;
    let width = text_x - reaction.x + font.width(&count);
    write(
        canvas,
        (text_x, reaction.cy),
        &count,
        &Look::new(font, FG, Anchor::LEFT_MIDDLE),
    );
    width
}
