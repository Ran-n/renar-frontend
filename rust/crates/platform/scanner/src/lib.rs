/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:55:25.079757
+ Revised: 	2026/12/24 23:00:21.269676
*/

//! The camera that reads a book's barcode, on Android only. Elsewhere the ISBN is typed.

#[cfg(target_os = "android")]
mod android;

use serde::Serialize;

/// The camera screen's words, translated, and its colours as `#rrggbb`.
#[derive(Debug, Clone, Default, Serialize)]
pub struct Look {
    /// The screen's title.
    pub title: String,
    /// Where to point the camera.
    pub hint: String,
    /// Said when the code isn't a book's.
    pub not_book: String,
    /// The close button.
    pub close: String,
    /// Why the camera is needed, shown while Android asks.
    pub reason: String,
    /// The way to typing instead.
    pub type_isbn: String,
    /// The light button.
    pub light: String,
    /// The window's frame.
    pub accent: String,
    /// Behind the "not a book" message.
    pub error: String,
    /// The "not a book" message.
    pub on_error: String,
}

/// How a scan ended.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Scan {
    /// A book's ISBN-13.
    Isbn(String),
    /// Closed without one.
    Closed,
    /// The person would rather type it.
    Type,
    /// The camera was refused.
    Denied,
}

/// The camera couldn't be used.
#[derive(Debug, thiserror::Error, PartialEq, Eq)]
#[error("the barcode camera failed: {0}")]
pub struct ScanError(pub String);

/// Whether this platform has the scanner.
#[must_use]
pub const fn available() -> bool {
    cfg!(target_os = "android")
}

/// Opens the camera and waits for a book's barcode.
///
/// # Errors
/// [`ScanError`] when the camera can't be used, or the platform has no scanner.
#[cfg(target_os = "android")]
pub async fn scan(look: &Look) -> Result<Scan, ScanError> {
    Ok(ended(android::scan(look).await?.as_deref()))
}

/// Opens the camera and waits for a book's barcode.
///
/// # Errors
/// [`ScanError`] always: this platform has no scanner.
#[cfg(not(target_os = "android"))]
#[expect(
    clippy::unused_async,
    reason = "the same call as Android's, which waits"
)]
pub async fn scan(_look: &Look) -> Result<Scan, ScanError> {
    Err(ScanError("no scanner on this platform".into()))
}

/// What the camera screen's answer (packaging/android/ScanActivity.kt) means.
#[cfg(any(target_os = "android", test))]
fn ended(answer: Option<&str>) -> Scan {
    match answer {
        None => Scan::Closed,
        Some("type") => Scan::Type,
        Some("denied") => Scan::Denied,
        Some(isbn) => Scan::Isbn(isbn.to_owned()),
    }
}

#[cfg(test)]
mod tests {
    use super::{Scan, ended};

    #[test]
    fn each_answer_of_the_camera_screen_has_its_end() {
        assert_eq!(ended(None), Scan::Closed);
        assert_eq!(ended(Some("type")), Scan::Type);
        assert_eq!(ended(Some("denied")), Scan::Denied);
        let isbn = "9780000000002";
        assert_eq!(ended(Some(isbn)), Scan::Isbn(isbn.into()));
    }
}
