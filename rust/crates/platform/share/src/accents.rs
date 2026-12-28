/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:31:05.954969
+ Revised: 	2026/12/28 09:31:05.954969
*/

//! Esperanto's letters with a circumflex, which Poppins lacks: made of its own letters and its own circumflex, so they
//! have the typeface's weight and need no other font. The mark goes where the type's designers put the one of a like
//! letter: on ĉ and ŝ where č and š have theirs, on ĝ where ğ has it, and on capitals as high as on Ê.

use ttf_parser::{Face, GlyphId, OutlineBuilder, Rect};

const MARK: char = 'ˆ';

/// A letter and the circumflex over it.
#[derive(Debug, PartialEq, Eq)]
pub struct Accented {
    letter: char,
    base: char,
    /// How far right and up the circumflex goes from where it stands by itself, in the typeface's units, for each of
    /// its four weights.
    moved: [(i16, i16); 4],
}

const fn over(letter: char, base: char, moved: [(i16, i16); 4]) -> Accented {
    Accented {
        letter,
        base,
        moved,
    }
}

static ALL: [Accented; 10] = [
    over('ĉ', 'c', [(148, 0), (147, 0), (141, 0), (129, 0)]),
    over('ĝ', 'g', [(183, 0), (186, 0), (183, 0), (175, 0)]),
    over('ĥ', 'h', [(-33, 188), (-21, 190), (-20, 187), (-16, 182)]),
    over('ĵ', 'j', [(-30, 0), (-20, 0), (-20, 0), (-16, 0)]),
    over('ŝ', 's', [(105, 7), (113, 9), (116, 7), (123, 2)]),
    over('Ĉ', 'C', [(241, 145), (239, 145), (230, 145), (210, 147)]),
    over('Ĝ', 'G', [(237, 145), (234, 145), (225, 145), (209, 147)]),
    over('Ĥ', 'H', [(190, 145), (200, 145), (200, 145), (202, 147)]),
    over('Ĵ', 'J', [(226, 145), (244, 145), (247, 145), (255, 147)]),
    over('Ŝ', 'S', [(135, 145), (146, 145), (144, 145), (139, 147)]),
];

/// `letter`, when it is one of these.
pub fn accented(letter: char) -> Option<&'static Accented> {
    ALL.iter().find(|accented| accented.letter == letter)
}

impl Accented {
    /// The letter under the circumflex, which gives the whole its width.
    pub fn base(&self, face: &Face<'_>) -> Option<GlyphId> {
        face.glyph_index(self.base)
    }

    /// How far right and up the circumflex goes in the typeface's `weight`, 0 to 3.
    pub fn moved(&self, weight: usize) -> (i16, i16) {
        self.moved[weight]
    }

    /// The room both take, in the typeface's units.
    pub fn bounds(&self, face: &Face<'_>, weight: usize) -> Option<Rect> {
        let base = face.glyph_bounding_box(self.base(face)?)?;
        let mark = face.glyph_bounding_box(mark(face)?)?;
        let (right, up) = self.moved(weight);
        Some(Rect {
            x_min: base.x_min.min(mark.x_min + right),
            y_min: base.y_min,
            x_max: base.x_max.max(mark.x_max + right),
            y_max: mark.y_max + up, // over the letter, and over the dot it takes the place of
        })
    }

    /// Hands the letter's outline to `pen`, without the dot of a j: the circumflex takes its place.
    pub fn outline(&self, face: &Face<'_>, pen: &mut dyn OutlineBuilder) {
        let Some(base) = self.base(face) else {
            return;
        };
        if self.base == 'j' {
            face.outline_glyph(base, &mut Dotless { pen, contours: 0 });
        } else {
            face.outline_glyph(base, pen);
        }
    }
}

/// The circumflex by itself.
pub fn mark(face: &Face<'_>) -> Option<GlyphId> {
    face.glyph_index(MARK)
}

/// Passes an outline on but for its first contour, which is the dot in every weight of Poppins' j.
struct Dotless<'a> {
    pen: &'a mut dyn OutlineBuilder,
    /// How many have begun.
    contours: usize,
}

impl Dotless<'_> {
    fn pass(&mut self, piece: impl FnOnce(&mut dyn OutlineBuilder)) {
        if self.contours > 1 {
            piece(self.pen);
        }
    }
}

impl OutlineBuilder for Dotless<'_> {
    fn move_to(&mut self, x: f32, y: f32) {
        self.contours += 1;
        self.pass(|pen| pen.move_to(x, y));
    }

    fn line_to(&mut self, x: f32, y: f32) {
        self.pass(|pen| pen.line_to(x, y));
    }

    fn quad_to(&mut self, x1: f32, y1: f32, x: f32, y: f32) {
        self.pass(|pen| pen.quad_to(x1, y1, x, y));
    }

    fn curve_to(&mut self, x1: f32, y1: f32, x2: f32, y2: f32, x: f32, y: f32) {
        self.pass(|pen| pen.curve_to(x1, y1, x2, y2, x, y));
    }

    fn close(&mut self) {
        self.pass(|pen| pen.close());
    }
}
