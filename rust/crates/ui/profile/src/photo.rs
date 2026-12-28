/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:33.171088
+ Revised: 	2026/12/28 05:51:20.843713
*/

//! A picture the reader picked: its size as it is shown, turned upright, and the part of it they keep.
//!
//! A phone stores a portrait photo as a lying picture with a note to turn it. The server cuts the stored picture, so one
//! with such a note is turned here first; any other goes as it is.

use std::io::Cursor;
use std::sync::Arc;

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use image::codecs::jpeg::JpegEncoder;
use image::metadata::Orientation;
use image::{DynamicImage, ImageDecoder, ImageFormat, ImageReader, ImageResult};
use renar_model_api::CropBox;

const QUALITY: u8 = 92;
/// How many screen pixels of a picture may hang over before there is anything to choose.
const NOTHING: f64 = 1.0;

/// A picture ready to be shown and sent.
#[derive(Debug, Clone, PartialEq)]
pub struct Photo {
    /// The file.
    pub bytes: Vec<u8>,
    /// Its width and height, unless it can't be read: the server then says whether it takes it.
    pub size: Option<(f64, f64)>,
    /// It as the address of an image, whose last part is what the server takes: a large one takes a while to write.
    address: Arc<str>,
}

/// Before the file in an address.
const START: &str = ";base64,";

/// A picture upright: its file, its size and its kind.
type Upright = (Vec<u8>, Option<(f64, f64)>, &'static str);

impl Photo {
    /// The picture in `bytes`, upright. It takes a while, so it is no work for the screen's thread.
    #[must_use]
    pub fn read(bytes: Vec<u8>) -> Self {
        let (bytes, size, kind) = upright(bytes);
        let address = format!("data:{kind}{START}{}", STANDARD.encode(&bytes)).into();
        Self {
            bytes,
            size,
            address,
        }
    }

    /// The file as the server takes it.
    #[must_use]
    pub fn base64(&self) -> String {
        let file = self.address.split_once(START);
        file.map_or_else(String::new, |(_, file)| file.to_owned())
    }

    /// The file as the page shows it.
    #[must_use]
    pub fn address(&self) -> Arc<str> {
        self.address.clone()
    }

    /// How it covers a frame of `width` by `height`, or `None` when nothing of it hangs over, or its size is unknown.
    #[must_use]
    pub fn over(&self, width: f64, height: f64) -> Option<Cover> {
        let cover = Cover::new(self.size?, (width, height));
        let (x, y) = cover.spare();
        (x >= NOTHING || y >= NOTHING).then_some(cover)
    }
}

fn upright(bytes: Vec<u8>) -> Upright {
    let Some((format, size, turn)) = header(&bytes) else {
        return (bytes, None, "image/*");
    };
    if format != ImageFormat::Jpeg || turn == Orientation::NoTransforms {
        return (bytes, Some(size), format.to_mime_type());
    }
    match turned(&bytes) {
        Ok((bytes, size)) => (bytes, Some(size), "image/jpeg"),
        Err(error) => {
            tracing::warn!(%error, "a photo couldn't be turned upright");
            (bytes, None, "image/jpeg")
        }
    }
}

type Header = (ImageFormat, (f64, f64), Orientation);

fn header(bytes: &[u8]) -> Option<Header> {
    let reader = ImageReader::new(Cursor::new(bytes))
        .with_guessed_format()
        .ok()?;
    let format = reader.format()?;
    let mut decoder = reader.into_decoder().ok()?;
    let (width, height) = decoder.dimensions();
    let turn = decoder.orientation().unwrap_or(Orientation::NoTransforms);
    let is_empty = width == 0 || height == 0;
    (!is_empty).then(|| (format, (width.into(), height.into()), turn))
}

/// The JPEG in `bytes` with its note followed, and its size.
fn turned(bytes: &[u8]) -> ImageResult<(Vec<u8>, (f64, f64))> {
    let reader = ImageReader::new(Cursor::new(bytes)).with_guessed_format()?;
    let mut decoder = reader.into_decoder()?;
    let turn = decoder.orientation()?;
    let mut photo = DynamicImage::from_decoder(decoder)?;
    photo.apply_orientation(turn);
    let photo = photo.into_rgb8();
    let mut out = Vec::new();
    JpegEncoder::new_with_quality(&mut out, QUALITY).encode_image(&photo)?;
    Ok((out, (photo.width().into(), photo.height().into())))
}

/// A picture made just large enough to cover a frame.
#[derive(Debug, Clone, Copy, PartialEq)]
pub struct Cover {
    frame: (f64, f64),
    /// The picture's size on screen.
    pub shown: (f64, f64),
}

impl Cover {
    fn new((width, height): (f64, f64), frame: (f64, f64)) -> Self {
        let scale = (frame.0 / width).max(frame.1 / height);
        Self {
            frame,
            shown: (width * scale, height * scale),
        }
    }

    /// How far it can be moved, to the left and up, before the frame shows through.
    #[must_use]
    pub fn spare(&self) -> (f64, f64) {
        let spare = |shown: f64, frame: f64| (shown - frame).max(0.0);
        (
            spare(self.shown.0, self.frame.0),
            spare(self.shown.1, self.frame.1),
        )
    }

    /// The part in the frame, as shares of the picture, when it was moved `left` and `up` pixels.
    #[must_use]
    pub fn cut(&self, left: f64, up: f64) -> CropBox {
        let share = |part: f64, whole: f64, least: f64| (part / whole).clamp(least, 1.0);
        CropBox {
            x: share(left, self.shown.0, 0.0),
            y: share(up, self.shown.1, 0.0),
            w: share(self.frame.0, self.shown.0, 0.0001),
            h: share(self.frame.1, self.shown.1, 0.0001),
        }
    }
}

#[cfg(test)]
mod tests {
    use std::io::Cursor;
    use std::sync::Arc;

    use image::{DynamicImage, ImageFormat, RgbImage};

    use super::Photo;

    fn jpeg(width: u32, height: u32) -> Vec<u8> {
        let mut out = Cursor::new(Vec::new());
        DynamicImage::ImageRgb8(RgbImage::new(width, height))
            .write_to(&mut out, ImageFormat::Jpeg)
            .expect("written");
        out.into_inner()
    }

    /// `jpeg` with a note that says how to turn it.
    fn noted(jpeg: &[u8], turn: u8) -> Vec<u8> {
        let mut exif = b"Exif\0\0II\x2a\0\x08\0\0\0\x01\0\x12\x01\x03\0\x01\0\0\0".to_vec();
        exif.extend([turn, 0, 0, 0, 0, 0, 0, 0]);
        let length = u8::try_from(exif.len() + 2).expect("short");
        let start = [&jpeg[..2], &[0xff, 0xe1, 0, length]].concat();
        [&start[..], &exif, &jpeg[2..]].concat()
    }

    #[test]
    fn a_photo_that_lies_on_its_side_is_turned_and_any_other_is_left_alone() {
        let plain = jpeg(40, 20);
        let photo = Photo::read(plain.clone());
        assert_eq!((photo.size, &photo.bytes), (Some((40.0, 20.0)), &plain));
        let turned = Photo::read(noted(&plain, 6));
        assert_eq!(turned.size, Some((20.0, 40.0)));
        assert_eq!(
            Photo::read(turned.bytes).size,
            Some((20.0, 40.0)),
            "the note is gone"
        );
    }

    #[test]
    fn the_server_and_the_page_get_the_same_file() {
        let photo = Photo::read(b"no picture".to_vec());
        assert_eq!(photo.base64(), "bm8gcGljdHVyZQ==");
        assert_eq!(&*photo.address(), "data:image/*;base64,bm8gcGljdHVyZQ==");
        // both are written when it is read, off the screen's thread
        assert!(Arc::ptr_eq(&photo.address(), &photo.clone().address()));
    }

    #[test]
    fn what_is_no_picture_is_left_to_the_server() {
        let photo = Photo::read(b"no picture".to_vec());
        assert_eq!(photo.size, None);
        assert!(photo.over(280.0, 280.0).is_none());
    }

    #[test]
    fn the_part_in_the_frame_is_cut_as_shares_of_the_picture() {
        let cover = Photo::read(jpeg(40, 20))
            .over(100.0, 100.0)
            .expect("it hangs over");
        assert_eq!((cover.shown, cover.spare()), ((200.0, 100.0), (100.0, 0.0)));
        let cut = cover.cut(50.0, 0.0);
        assert_eq!((cut.x, cut.y, cut.w, cut.h), (0.25, 0.0, 0.5, 1.0));
        assert!(
            Photo::read(jpeg(30, 30)).over(100.0, 100.0).is_none(),
            "nothing to choose"
        );
    }
}
