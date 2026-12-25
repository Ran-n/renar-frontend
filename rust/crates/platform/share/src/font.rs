/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.235869
+ Revised: 	2026/12/25 13:52:16.235869
*/

//! The cards' typeface, Poppins in four weights: how wide and tall a text is in it, and its letters' outlines.
//!
//! The numbers follow what the cards were first drawn with: a line's height is the typeface's own, rounded up to
//! whole pixels, and a text's ink is measured from its own letters.

use tiny_skia::{Path, PathBuilder};
use ttf_parser::{Face, GlyphId, OutlineBuilder};

use crate::Error;
use crate::measure::{Across, Anchor, Faces, Measure, Upright, Weight};
use crate::num::f;

const FILES: [&[u8]; 4] = [
    include_bytes!("../assets/fonts/Poppins-Regular.ttf"),
    include_bytes!("../assets/fonts/Poppins-Medium.ttf"),
    include_bytes!("../assets/fonts/Poppins-SemiBold.ttf"),
    include_bytes!("../assets/fonts/Poppins-ExtraBold.ttf"),
];

/// The four weights, read once for a card.
pub struct Fonts([Face<'static>; 4]);

impl Fonts {
    /// Reads the weights that come with the app.
    ///
    /// # Errors
    /// [`Error::Font`] when one of them isn't a font.
    pub fn bundled() -> Result<Self, Error> {
        let read = |file: &'static [u8]| Face::parse(file, 0).map_err(|_| Error::Font);
        let [regular, medium, semibold, extrabold] = FILES;
        Ok(Self([
            read(regular)?,
            read(medium)?,
            read(semibold)?,
            read(extrabold)?,
        ]))
    }
}

impl Faces for Fonts {
    type Face = Font<'static>;

    fn face(&self, weight: Weight, size: f64) -> Font<'static> {
        let face = match weight {
            Weight::Regular => &self.0[0],
            Weight::Medium => &self.0[1],
            Weight::SemiBold => &self.0[2],
            Weight::ExtraBold => &self.0[3],
        };
        Font {
            face: face.clone(),
            size,
        }
    }
}

/// The room a text's own letters take around the line they stand on.
#[derive(Debug, Clone, Copy, Default, PartialEq)]
pub struct Ink {
    /// How far the tallest letter rises over the line.
    pub top: f64,
    /// How far the deepest letter goes under the line; nothing when none reaches it.
    pub below: f64,
    /// From the start of the text to the end of its last letter.
    pub width: f64,
}

/// One weight at one size.
#[derive(Clone)]
pub struct Font<'a> {
    face: Face<'a>,
    size: f64,
}

impl Font<'_> {
    fn scale(&self) -> f64 {
        self.size / f64::from(self.face.units_per_em())
    }

    /// A letter the typeface lacks is drawn as its empty box.
    fn glyph(&self, letter: char) -> GlyphId {
        self.face.glyph_index(letter).unwrap_or(GlyphId(0))
    }

    fn advance(&self, letter: char) -> f64 {
        let units = self.face.glyph_hor_advance(self.glyph(letter));
        f64::from(units.unwrap_or(0)) * self.scale()
    }

    /// From the line up to the top of the typeface's tallest letters.
    pub fn ascent(&self) -> f64 {
        (f64::from(self.face.tables().hhea.ascender) * self.scale()).ceil()
    }

    /// From the line down to the foot of its deepest letters.
    pub fn descent(&self) -> f64 {
        (-f64::from(self.face.tables().hhea.descender) * self.scale()).ceil()
    }

    /// The room `text`'s own letters take.
    pub fn ink(&self, text: &str) -> Ink {
        let scale = self.scale();
        let (mut pen, mut right) = (0.0_f64, 0.0_f64);
        let mut tall: Option<(f64, f64)> = None;
        for letter in text.chars() {
            if let Some(bounds) = self.face.glyph_bounding_box(self.glyph(letter)) {
                let (top, below) = (f64::from(bounds.y_max), -f64::from(bounds.y_min));
                let (top, below) = (top * scale, below * scale);
                let (highest, deepest) = tall.unwrap_or((top, below));
                tall = Some((highest.max(top), deepest.max(below)));
                right = right.max(pen + f64::from(bounds.x_max) * scale);
            }
            pen += self.advance(letter);
        }
        let (top, below) = tall.unwrap_or_default();
        // the line itself always counts: a dash that hangs over it is as deep as the line
        Ink {
            top: top.ceil().max(0.0),
            below: below.ceil().max(0.0),
            width: pen.round().max(right.ceil()),
        }
    }

    /// Where `text` starts and the line it stands on, when its `anchor` is put at `at`.
    pub fn origin(&self, text: &str, at: (f64, f64), anchor: Anchor) -> (f64, f64) {
        let x = match anchor.0 {
            Across::Left => at.0,
            Across::Middle => at.0 - self.width(text) / 2.0,
        };
        let down = match anchor.1 {
            Upright::Top => self.ink(text).top,
            Upright::Middle => (self.ascent() - self.descent()) / 2.0,
            Upright::Bottom => -self.ink(text).below,
        };
        (x, at.1 + down)
    }

    /// The outlines of `text`'s letters, starting at `origin` on its line, with `tracking` more pixels between them.
    /// `None` for a text without ink.
    pub fn outline(&self, text: &str, origin: (f64, f64), tracking: f64) -> Option<Path> {
        let mut pen = Pen {
            path: PathBuilder::new(),
            x: 0.0,
            y: f(origin.1),
            scale: f(self.scale()),
        };
        let mut x = origin.0;
        for letter in text.chars() {
            pen.x = f(x);
            self.face.outline_glyph(self.glyph(letter), &mut pen);
            x += self.advance(letter) + tracking;
        }
        pen.path.finish()
    }
}

impl Measure for Font<'_> {
    fn width(&self, text: &str) -> f64 {
        text.chars().map(|letter| self.advance(letter)).sum()
    }
}

/// Copies a letter's outline to where it is drawn; a font's own y grows upwards.
struct Pen {
    path: PathBuilder,
    x: f32,
    y: f32,
    scale: f32,
}

impl Pen {
    fn place(&self, x: f32, y: f32) -> (f32, f32) {
        (self.x + x * self.scale, self.y - y * self.scale)
    }
}

impl OutlineBuilder for Pen {
    fn move_to(&mut self, x: f32, y: f32) {
        let (x, y) = self.place(x, y);
        self.path.move_to(x, y);
    }

    fn line_to(&mut self, x: f32, y: f32) {
        let (x, y) = self.place(x, y);
        self.path.line_to(x, y);
    }

    fn quad_to(&mut self, x1: f32, y1: f32, x: f32, y: f32) {
        let ((x1, y1), (x, y)) = (self.place(x1, y1), self.place(x, y));
        self.path.quad_to(x1, y1, x, y);
    }

    fn curve_to(&mut self, x1: f32, y1: f32, x2: f32, y2: f32, x: f32, y: f32) {
        let ((x1, y1), (x2, y2)) = (self.place(x1, y1), self.place(x2, y2));
        let (x, y) = self.place(x, y);
        self.path.cubic_to(x1, y1, x2, y2, x, y);
    }

    fn close(&mut self) {
        self.path.close();
    }
}
