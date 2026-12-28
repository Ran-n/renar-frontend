/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:22.841297
+ Revised: 	2026/12/28 09:31:12.726604
*/

//! How wide a text is, which is all that fitting it needs: the layouts are worked out against this, so they can be
//! checked without a font.

/// The four weights of the cards' typeface.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Weight {
    Regular,
    Medium,
    SemiBold,
    ExtraBold,
}

/// Something that knows how wide a text is, in pixels.
pub trait Measure {
    /// The width `text` takes on one line.
    fn width(&self, text: &str) -> f64;
}

/// Where a typeface comes from, at any weight and size.
pub trait Faces {
    /// One weight at one size.
    type Face<'a>: Measure
    where
        Self: 'a;

    /// The typeface at `weight`, `size` pixels tall.
    fn face(&self, weight: Weight, size: f64) -> Self::Face<'_>;
}

/// The point a text is placed by, across: its left edge, or its middle.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Across {
    Left,
    Middle,
}

/// The point a text is placed by, upright: the top of its own ink, the middle of the typeface's line, or the foot of
/// its own ink.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Upright {
    Top,
    Middle,
    Bottom,
}

/// The point of a text that is put at the place it is drawn at.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Anchor(pub Across, pub Upright);

impl Anchor {
    pub const LEFT_TOP: Self = Self(Across::Left, Upright::Top);
    pub const LEFT_MIDDLE: Self = Self(Across::Left, Upright::Middle);
    pub const MIDDLE: Self = Self(Across::Middle, Upright::Middle);
    pub const MIDDLE_BOTTOM: Self = Self(Across::Middle, Upright::Bottom);
}

#[cfg(test)]
pub mod fake {
    //! A typeface whose every letter is as wide as six tenths of its size, for the layouts' tests.

    use super::{Faces, Measure, Weight};
    use crate::num::count;

    pub struct Even(pub f64);

    impl Measure for Even {
        fn width(&self, text: &str) -> f64 {
            count(text.chars().count()) * self.0 * 0.6
        }
    }

    pub struct EvenFaces;

    impl Faces for EvenFaces {
        type Face<'a> = Even;

        fn face(&self, _weight: Weight, size: f64) -> Even {
            Even(size)
        }
    }
}
