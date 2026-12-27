/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:26.225228
+ Revised: 	2026/12/27 06:01:47.425626
*/

//! Pictures that come as files: reading them, cutting them to fill a frame, and shrinking them into one.

use std::io::Cursor;

use image::imageops::{FilterType, crop_imm, resize};
use image::{ImageFormat, RgbaImage};
use tiny_skia::{IntSize, Pixmap};

use crate::Error;
use crate::num::{byte, size};

/// The longest side of a preview: twice the width a phone shows it at.
const PREVIEW: u32 = 800;

/// The picture in `file`; `None`, with a warning, for anything that isn't one.
pub fn decode(file: &[u8]) -> Option<RgbaImage> {
    let read = image::load_from_memory(file);
    let read = read
        .inspect_err(|error| tracing::warn!(%error, "a picture for a share card can't be read"));
    read.ok().map(|picture| picture.to_rgba8())
}

/// The part of a `source` picture that fills `frame` when scaled, cut from its middle: left, top, width, height.
pub fn crop_for(source: (u32, u32), frame: (u32, u32)) -> (u32, u32, u32, u32) {
    let (wide, tall) = (f64::from(source.0), f64::from(source.1));
    let shape = f64::from(frame.0) / f64::from(frame.1.max(1));
    let (crop_wide, crop_tall) = if wide > tall * shape {
        (size(tall * shape).clamp(1, source.0), source.1)
    } else {
        (source.0, size(wide / shape).clamp(1, source.1))
    };
    let left = (source.0 - crop_wide) / 2;
    let top = (source.1 - crop_tall) / 2;
    (left, top, crop_wide, crop_tall)
}

/// `photo` scaled to cover `wide` by `tall` pixels and cut to them from its middle. It hides what is under it, even
/// when its file has see-through parts.
pub fn cover(photo: &RgbaImage, wide: f64, tall: f64) -> Option<Pixmap> {
    let (wide, tall) = (size(wide), size(tall));
    if wide == 0 || tall == 0 || photo.width() == 0 || photo.height() == 0 {
        return None;
    }
    let (left, top, crop_wide, crop_tall) = crop_for(photo.dimensions(), (wide, tall));
    let part = crop_imm(photo, left, top, crop_wide, crop_tall).to_image();
    let mut fitted = resize(&part, wide, tall, FilterType::Lanczos3);
    for pixel in fitted.pixels_mut() {
        pixel.0[3] = 255;
    }
    Pixmap::from_vec(fitted.into_raw(), IntSize::from_wh(wide, tall)?)
}

/// `picture` shrunk to fit a square of `side` pixels, its shape and its see-through parts kept. One that fits
/// already is not made bigger.
pub fn within(picture: &RgbaImage, side: f64) -> Option<Pixmap> {
    let (wide, tall) = (f64::from(picture.width()), f64::from(picture.height()));
    let scale = (side / wide).min(side / tall).min(1.0);
    let (wide, tall) = (size(wide * scale).max(1), size(tall * scale).max(1));
    let mut fitted = resize(picture, wide, tall, FilterType::Lanczos3);
    for pixel in fitted.pixels_mut() {
        let alpha = f64::from(pixel.0[3]) / 255.0;
        for channel in &mut pixel.0[..3] {
            *channel = byte(f64::from(*channel) * alpha);
        }
    }
    Pixmap::from_vec(fitted.into_raw(), IntSize::from_wh(wide, tall)?)
}

/// `png`, a card, as a small JPEG to look at before it is sent.
///
/// # Errors
/// [`Error`] when it isn't a picture or the small one can't be written.
pub fn preview(png: &[u8]) -> Result<Vec<u8>, Error> {
    let failed = |error: image::ImageError| Error::Png(error.to_string());
    let small = image::load_from_memory(png).map_err(failed)?;
    let small = small.thumbnail(PREVIEW, PREVIEW).to_rgb8();
    let mut file = Cursor::new(Vec::new());
    small
        .write_to(&mut file, ImageFormat::Jpeg)
        .map_err(failed)?;
    Ok(file.into_inner())
}

#[cfg(test)]
mod tests {
    use image::{Rgba, RgbaImage};

    use super::{cover, crop_for, preview, within};

    #[test]
    fn a_wide_picture_loses_its_sides_and_a_tall_one_its_top_and_bottom() {
        assert_eq!(crop_for((400, 100), (80, 80)), (150, 0, 100, 100));
        assert_eq!(crop_for((100, 400), (80, 80)), (0, 150, 100, 100));
        assert_eq!(crop_for((300, 200), (2160, 1200)), (0, 16, 300, 167));
    }

    #[test]
    fn a_covering_picture_has_the_frame_s_size_and_no_holes() {
        let photo = RgbaImage::from_pixel(40, 10, Rgba([200, 100, 50, 0]));
        let fitted = cover(&photo, 8.0, 8.0).expect("a picture");
        assert_eq!((fitted.width(), fitted.height()), (8, 8));
        assert_eq!(fitted.pixel(4, 4).expect("its middle").alpha(), 255);
    }

    #[test]
    fn a_preview_is_small_and_keeps_the_shape() {
        let card = RgbaImage::from_pixel(2160, 1200, Rgba([200, 100, 50, 255]));
        let mut png = std::io::Cursor::new(Vec::new());
        card.write_to(&mut png, image::ImageFormat::Png)
            .expect("written");
        let small = preview(png.get_ref()).expect("a preview");
        let small = image::load_from_memory(&small).expect("read");
        assert_eq!((small.width(), small.height()), (800, 444));
        assert!(preview(b"no picture").is_err());
    }

    #[test]
    fn a_mark_is_shrunk_to_fit_but_never_grown() {
        let mark = RgbaImage::from_pixel(64, 32, Rgba([255, 255, 255, 255]));
        let small = within(&mark, 16.0).expect("a picture");
        assert_eq!((small.width(), small.height()), (16, 8));
        let same = within(&mark, 500.0).expect("a picture");
        assert_eq!((same.width(), same.height()), (64, 32));
    }
}
