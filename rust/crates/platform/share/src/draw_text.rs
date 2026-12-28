/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.176266
+ Revised: 	2026/12/28 09:31:12.321560
*/

//! Writing on a card: a line of text, one with its letters spaced out, and one whose parts differ in colour. Over a
//! picture a text gets a dark halo, a stroke around its letters that lets some of the picture through.

use crate::canvas::{Canvas, Pen};
use crate::font::Font;
use crate::measure::{Anchor, Measure};
use crate::palette::{Colour, Rgb, sheer, solid};

/// The stroke around a text's letters: how far it reaches past them, and its colour.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Halo {
    pub width: f64,
    pub colour: Colour,
}

/// How a text is set.
#[derive(Clone)]
pub struct Look<'a> {
    pub font: Font<'a>,
    pub fill: Colour,
    pub anchor: Anchor,
    pub halo: Option<Halo>,
}

impl<'a> Look<'a> {
    /// A text in `fill`, without a halo.
    pub fn new(font: Font<'a>, fill: Rgb, anchor: Anchor) -> Self {
        Self {
            font,
            fill: solid(fill),
            anchor,
            halo: None,
        }
    }

    /// The same with a black halo of `width` pixels, as solid as `alpha`.
    #[must_use]
    pub fn dark_halo(mut self, width: f64, alpha: u8) -> Self {
        self.halo = Some(Halo {
            width,
            colour: sheer([0, 0, 0], alpha),
        });
        self
    }

    fn pen(&self) -> Option<Pen> {
        self.halo.map(|halo| Pen {
            width: halo.width * 2.0,
            colour: halo.colour,
        })
    }
}

/// Writes `text` with its anchor at `at`.
pub fn write(canvas: &mut Canvas, at: (f64, f64), text: &str, look: &Look<'_>) {
    write_tracked(canvas, at, text, (look, 0.0));
}

/// Writes `text` with its anchor at `at` and `tracking` more pixels between its letters. The halo of every letter
/// is drawn before any letter, so none covers its neighbour.
pub fn write_tracked(canvas: &mut Canvas, at: (f64, f64), text: &str, set: (&Look<'_>, f64)) {
    let (look, tracking) = set;
    let origin = look.font.origin(text, at, look.anchor);
    let path = look.font.outline(text, origin, tracking);
    if let Some(pen) = look.pen() {
        canvas.stroke(path.as_ref(), pen);
    }
    canvas.fill(path.as_ref(), look.fill);
}

/// Writes `parts` one after the other on one line, each in its own colour, under one halo.
pub fn write_parts(canvas: &mut Canvas, at: (f64, f64), parts: &[(&str, Rgb)], look: &Look<'_>) {
    let whole: String = parts.iter().map(|(text, _)| *text).collect();
    let (mut x, line) = look.font.origin(&whole, at, look.anchor);
    let mut drawn = Vec::new();
    for &(text, colour) in parts {
        drawn.push((look.font.outline(text, (x, line), 0.0), colour));
        x += look.font.width(text);
    }
    if let Some(pen) = look.pen() {
        for (path, _) in &drawn {
            canvas.stroke(path.as_ref(), pen);
        }
    }
    for (path, colour) in &drawn {
        canvas.fill(path.as_ref(), solid(*colour));
    }
}
