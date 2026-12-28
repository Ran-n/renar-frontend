/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:16.235869
+ Revised: 	2026/12/28 09:43:48.480346
*/

//! The cards' typeface, Poppins in four weights, and the letters of a text one after the other: how wide and tall they
//! are, and their outlines. A letter Poppins lacks is made of its own (`accents`) or comes from a font of the device
//! (`device`), and each is measured and drawn by the face it is from. One that no face has takes no room and draws
//! nothing; `legible` takes those out of a text beforehand.
//!
//! The numbers follow what the cards were first drawn with: a line's height is the typeface's own, rounded up to
//! whole pixels, and a text's ink is measured from its own letters.

use std::cell::Cell;

use tiny_skia::{Path, PathBuilder};
use ttf_parser::{Face, GlyphId, Rect};

use crate::Error;
use crate::accents::{Accented, accented, mark};
use crate::device::{Device, DeviceGlyph, Heft};
use crate::letters::{Han, is_mark, is_unseen, needs_shaping};
use crate::measure::{Across, Anchor, Faces, Measure, Upright, Weight};
use crate::num::f;
use crate::pen::Pen;

const FILES: [&[u8]; 4] = [
    include_bytes!("../assets/fonts/Poppins-Regular.ttf"),
    include_bytes!("../assets/fonts/Poppins-Medium.ttf"),
    include_bytes!("../assets/fonts/Poppins-SemiBold.ttf"),
    include_bytes!("../assets/fonts/Poppins-ExtraBold.ttf"),
];

/// The four weights, read once for a card, and the device's fonts, opened when a letter needs one.
pub struct Fonts {
    own: [Face<'static>; 4],
    device: Device,
    /// Whose shapes the Chinese characters of this card take.
    han: Cell<Han>,
}

/// Where a letter's outline is.
#[derive(Clone, Copy)]
enum Shape {
    Own(GlyphId),
    Accented(&'static Accented),
    Device(DeviceGlyph),
}

/// A letter in the units of the face it is from: `per_em` of them are the size of the text.
#[derive(Clone, Copy)]
struct Letter {
    shape: Shape,
    advance: u16,
    per_em: u16,
    /// `None` for a space.
    bounds: Option<Rect>,
}

impl Letter {
    fn scale(&self, size: f64) -> f64 {
        size / f64::from(self.per_em)
    }
}

impl Fonts {
    /// Reads the weights that come with the app. The device's fonts wait until they are needed.
    ///
    /// # Errors
    /// [`Error::Font`] when one of them isn't a font.
    pub fn bundled() -> Result<Self, Error> {
        Self::with(Device::here())
    }

    /// The same, with the fonts of `device`.
    pub(crate) fn with(device: Device) -> Result<Self, Error> {
        let read = |file: &'static [u8]| Face::parse(file, 0).map_err(|_| Error::Font);
        let [regular, medium, semibold, extrabold] = FILES;
        let own = [
            read(regular)?,
            read(medium)?,
            read(semibold)?,
            read(extrabold)?,
        ];
        Ok(Self {
            own,
            device,
            han: Cell::default(),
        })
    }

    /// Chinese characters take the shapes of `han` from now on.
    pub(crate) fn set_han(&self, han: Han) {
        self.han.set(han);
    }

    /// Whether the typeface has `letter`, or it is made of its letters.
    pub(crate) fn has_own(&self, letter: char) -> bool {
        !is_unseen(letter)
            && !is_mark(letter)
            && !needs_shaping(letter)
            && self.own_letter(letter, Weight::Regular).is_some()
    }

    /// Whether some face has `letter`.
    pub(crate) fn has(&self, letter: char) -> bool {
        self.letter(letter, Weight::Regular).is_some()
    }

    fn letter(&self, letter: char, weight: Weight) -> Option<Letter> {
        // Poppins draws lines for its joiners, and has the letters of Devanagari, which one by one aren't its words
        // and a mark by itself would stand beside its letter
        if is_unseen(letter) || is_mark(letter) || needs_shaping(letter) {
            return None;
        }
        let own = self.own_letter(letter, weight);
        own.or_else(|| self.device_letter(letter, weight))
    }

    fn own_letter(&self, letter: char, weight: Weight) -> Option<Letter> {
        let face = &self.own[weight as usize];
        let of = |shape, id, bounds| Letter {
            shape,
            advance: face.glyph_hor_advance(id).unwrap_or(0),
            per_em: face.units_per_em(),
            bounds,
        };
        if let Some(id) = face.glyph_index(letter) {
            return Some(of(Shape::Own(id), id, face.glyph_bounding_box(id)));
        }
        let accented = accented(letter)?;
        let bounds = accented.bounds(face, weight as usize)?;
        Some(of(
            Shape::Accented(accented),
            accented.base(face)?,
            Some(bounds),
        ))
    }

    fn device_letter(&self, letter: char, weight: Weight) -> Option<Letter> {
        let heft = match weight {
            Weight::Regular | Weight::Medium => Heft::Usual,
            Weight::SemiBold | Weight::ExtraBold => Heft::Bold,
        };
        let glyph = self.device.letter(letter, heft, self.han.get())?;
        Some(Letter {
            shape: Shape::Device(glyph),
            advance: glyph.advance,
            per_em: glyph.per_em,
            bounds: Some(glyph.bounds),
        })
    }

    #[cfg(test)]
    pub(crate) const fn device(&self) -> &Device {
        &self.device
    }
}

impl Faces for Fonts {
    type Face<'a> = Font<'a>;

    fn face(&self, weight: Weight, size: f64) -> Font<'_> {
        Font {
            fonts: self,
            weight,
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
#[derive(Clone, Copy)]
pub struct Font<'a> {
    fonts: &'a Fonts,
    weight: Weight,
    size: f64,
}

impl Font<'_> {
    /// Poppins itself at this weight, which gives every line its height.
    fn face(&self) -> &Face<'static> {
        &self.fonts.own[self.weight as usize]
    }

    fn scale(&self) -> f64 {
        self.size / f64::from(self.face().units_per_em())
    }

    fn letter(&self, letter: char) -> Option<Letter> {
        self.fonts.letter(letter, self.weight)
    }

    fn advance(&self, letter: Option<Letter>) -> f64 {
        letter.map_or(0.0, |letter| {
            f64::from(letter.advance) * letter.scale(self.size)
        })
    }

    /// From the line up to the top of the typeface's tallest letters.
    pub fn ascent(&self) -> f64 {
        (f64::from(self.face().tables().hhea.ascender) * self.scale()).ceil()
    }

    /// From the line down to the foot of its deepest letters.
    pub fn descent(&self) -> f64 {
        (-f64::from(self.face().tables().hhea.descender) * self.scale()).ceil()
    }

    /// The room `text`'s own letters take.
    pub fn ink(&self, text: &str) -> Ink {
        let (mut pen, mut right) = (0.0_f64, 0.0_f64);
        let mut tall: Option<(f64, f64)> = None;
        for letter in text.chars().map(|letter| self.letter(letter)) {
            if let Some((letter, bounds)) = letter.and_then(|letter| Some((letter, letter.bounds?)))
            {
                let scale = letter.scale(self.size);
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
        let mut path = PathBuilder::new();
        let mut x = origin.0;
        for letter in text.chars().map(|letter| self.letter(letter)) {
            if let Some(letter) = letter {
                self.draw(&mut path, letter, (x, origin.1));
            }
            x += self.advance(letter) + tracking;
        }
        path.finish()
    }

    /// Adds the outline of `letter` to `path`, with its start on the line at `at`.
    fn draw(&self, path: &mut PathBuilder, letter: Letter, at: (f64, f64)) {
        let scale = letter.scale(self.size);
        let mut pen = Pen {
            path,
            x: f(at.0),
            y: f(at.1),
            scale: f(scale),
        };
        match letter.shape {
            Shape::Own(id) => {
                self.face().outline_glyph(id, &mut pen);
            }
            Shape::Accented(accented) => {
                accented.outline(self.face(), &mut pen);
                let (right, up) = accented.moved(self.weight as usize);
                pen.x = f(at.0 + f64::from(right) * scale);
                pen.y = f(at.1 - f64::from(up) * scale);
                if let Some(mark) = mark(self.face()) {
                    self.face().outline_glyph(mark, &mut pen);
                }
            }
            Shape::Device(glyph) => self.fonts.device.outline(&glyph, &mut pen),
        }
    }
}

impl Measure for Font<'_> {
    fn width(&self, text: &str) -> f64 {
        text.chars()
            .map(|letter| self.advance(self.letter(letter)))
            .sum()
    }
}
