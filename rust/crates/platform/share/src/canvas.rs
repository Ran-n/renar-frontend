/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:15.922557
+ Revised: 	2026/12/25 13:52:15.922557
*/

//! What a card is drawn on: filling and stroking outlines, laying one picture over another, and the PNG at the end.
//! Everything drawn blends with what is under it, and every edge is smoothed.

use std::io::Cursor;

use image::codecs::png::{CompressionType, FilterType, PngEncoder};
use image::{ExtendedColorType, ImageEncoder};
use tiny_skia::{
    Color, FillRule, LineCap, LineJoin, Paint, Path, Pixmap, PixmapPaint, Shader, Stroke, Transform,
};

use crate::Error;
use crate::num::{byte, count, f, size};
use crate::palette::{Colour, Rgb};

/// A line's width and colour.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Pen {
    pub width: f64,
    pub colour: Colour,
}

/// A card being drawn.
pub struct Canvas {
    pixmap: Pixmap,
}

fn paint(colour: Colour) -> Paint<'static> {
    let [r, g, b] = colour.rgb;
    let mut paint = Paint::default();
    paint.set_color_rgba8(r, g, b, colour.alpha);
    paint
}

/// Leaves `left` (0 to 1) of the red, green and blue of every pixel of `row`. Its fourth byte stays as it is.
fn darken(row: &mut [u8], left: f64) {
    for pixel in row.chunks_exact_mut(4) {
        for channel in &mut pixel[..3] {
            *channel = byte(f64::from(*channel) * left);
        }
    }
}

impl Canvas {
    /// A canvas of `wide` by `tall` pixels, all of it `fill`.
    ///
    /// # Errors
    /// [`Error::Size`] when it has no room.
    pub fn new(wide: f64, tall: f64, fill: Rgb) -> Result<Self, Error> {
        let [r, g, b] = fill;
        let mut pixmap = Pixmap::new(size(wide), size(tall)).ok_or(Error::Size)?;
        pixmap.fill(Color::from_rgba8(r, g, b, 255));
        Ok(Self { pixmap })
    }

    pub fn width(&self) -> f64 {
        f64::from(self.pixmap.width())
    }

    pub fn height(&self) -> f64 {
        f64::from(self.pixmap.height())
    }

    /// Fills `path` with `colour`. An outline that is nothing draws nothing.
    pub fn fill(&mut self, path: Option<&Path>, colour: Colour) {
        self.shade(path, &paint(colour));
    }

    /// Fills `path` with `paint`: a picture, or colours that run into each other.
    pub fn shade(&mut self, path: Option<&Path>, paint: &Paint<'_>) {
        if let Some(path) = path {
            let whole = Transform::identity();
            self.pixmap
                .fill_path(path, paint, FillRule::Winding, whole, None);
        }
    }

    /// Fills what `outer` has and `inner` hasn't with `colour`.
    pub fn fill_between(&mut self, outer: Option<&Path>, inner: Option<&Path>, colour: Colour) {
        let (Some(outer), Some(inner)) = (outer, inner) else {
            return;
        };
        let mut both = tiny_skia::PathBuilder::new();
        both.push_path(outer);
        both.push_path(inner);
        if let Some(both) = both.finish() {
            let whole = Transform::identity();
            self.pixmap
                .fill_path(&both, &paint(colour), FillRule::EvenOdd, whole, None);
        }
    }

    /// Draws along `path` with `pen`, with round ends and corners.
    pub fn stroke(&mut self, path: Option<&Path>, pen: Pen) {
        let stroke = Stroke {
            width: f(pen.width),
            line_cap: LineCap::Round,
            line_join: LineJoin::Round,
            ..Stroke::default()
        };
        if let Some(path) = path {
            let whole = Transform::identity();
            self.pixmap
                .stroke_path(path, &paint(pen.colour), &stroke, whole, None);
        }
    }

    /// Lays `layer` over the card with its corner at `at`, as solid as `opacity` (0 to 1).
    pub fn paste(&mut self, layer: &Pixmap, at: (i32, i32), opacity: f64) {
        let paint = PixmapPaint {
            opacity: f(opacity),
            ..PixmapPaint::default()
        };
        let whole = Transform::identity();
        self.pixmap
            .draw_pixmap(at.0, at.1, layer.as_ref(), &paint, whole, None);
    }

    /// Darkens each row from `from` down by what `shade` says for it: 0 leaves it, 1 makes it black.
    pub fn darken_rows(&mut self, from: u32, shade: impl Fn(u32) -> f64) {
        let wide = usize::try_from(self.pixmap.width()).unwrap_or(usize::MAX);
        let rows = self
            .pixmap
            .data_mut()
            .chunks_exact_mut(wide * 4)
            .zip(0_u32..);
        for (row, y) in rows.skip_while(|(_, y)| *y < from) {
            darken(row, 1.0 - shade(y).clamp(0.0, 1.0));
        }
    }

    /// The card as a PNG without transparency: a card covers its whole frame.
    ///
    /// # Errors
    /// [`Error::Png`] when it can't be written.
    pub fn png(&self) -> Result<Vec<u8>, Error> {
        let pixels = self.pixmap.data().chunks_exact(4);
        let rgb: Vec<u8> = pixels
            .flat_map(|pixel| [pixel[0], pixel[1], pixel[2]])
            .collect();
        let mut file = Cursor::new(Vec::new());
        let encoder =
            PngEncoder::new_with_quality(&mut file, CompressionType::Fast, FilterType::Adaptive);
        let (wide, tall) = (self.pixmap.width(), self.pixmap.height());
        encoder
            .write_image(&rgb, wide, tall, ExtendedColorType::Rgb8)
            .map_err(|error| Error::Png(error.to_string()))?;
        Ok(file.into_inner())
    }
}

/// A picture that is its own shader: `picture` with its corner at `at`, to fill an outline with.
pub fn picture(picture: &Pixmap, at: (f64, f64)) -> Paint<'_> {
    let moved = Transform::from_translate(f(at.0), f(at.1));
    Paint {
        shader: tiny_skia::Pattern::new(
            picture.as_ref(),
            tiny_skia::SpreadMode::Pad,
            tiny_skia::FilterQuality::Nearest,
            1.0,
            moved,
        ),
        ..Paint::default()
    }
}

/// Colours that run into each other from `from` to `to`, evenly spaced; as solid as `alpha`.
pub fn sweep(stops: &[Rgb], from: (f64, f64), to: (f64, f64), alpha: u8) -> Option<Paint<'static>> {
    let last = count(stops.len().saturating_sub(1)).max(1.0);
    let placed = stops.iter().zip(0_u32..).map(|(&[r, g, b], place)| {
        let colour = Color::from_rgba8(r, g, b, alpha);
        tiny_skia::GradientStop::new(f(f64::from(place) / last), colour)
    });
    let shader: Shader<'static> = tiny_skia::LinearGradient::new(
        (f(from.0), f(from.1)).into(),
        (f(to.0), f(to.1)).into(),
        placed.collect(),
        tiny_skia::SpreadMode::Pad,
        Transform::identity(),
    )?;
    Some(Paint {
        shader,
        ..Paint::default()
    })
}
