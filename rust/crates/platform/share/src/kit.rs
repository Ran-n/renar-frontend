/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:20.384901
+ Revised: 	2026/12/28 09:31:12.592585
*/

//! What every card is drawn with: the typeface and Renar's mark. Read once for a card.

use image::RgbaImage;
use tiny_skia::Pixmap;

use crate::Error;
use crate::font::{Font, Fonts};
use crate::measure::{Faces, Weight};
use crate::pixels::{decode, within};

const MARK: &[u8] = include_bytes!("../assets/icon.png");

/// The typeface and the mark.
pub struct Kit {
    pub fonts: Fonts,
    mark: Option<RgbaImage>,
}

impl Kit {
    /// Reads them. A mark that can't be read is left off the cards, with a warning.
    ///
    /// # Errors
    /// [`Error::Font`] when a weight can't be read: nothing can be written without it.
    pub fn load() -> Result<Self, Error> {
        Ok(Self::of(Fonts::bundled()?))
    }

    /// The mark, and `fonts` in place of this device's.
    pub fn of(fonts: Fonts) -> Self {
        Self {
            fonts,
            mark: decode(MARK),
        }
    }

    /// The typeface at `weight`, `size` pixels tall.
    pub fn font(&self, weight: Weight, size: f64) -> Font<'_> {
        self.fonts.face(weight, size)
    }

    /// Renar's mark, fitted into a square of `side` pixels.
    pub fn mark(&self, side: f64) -> Option<Pixmap> {
        within(self.mark.as_ref()?, side)
    }
}
