/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:07.944706
+ Revised: 	2026/12/25 13:57:07.944706
*/

//! The text on the clipboard. The page can't read it: it isn't https, so `WebView2` gives it no `navigator.clipboard`.

use std::thread::sleep;
use std::time::Duration;

use windows::Win32::Foundation::HGLOBAL;
use windows::Win32::System::DataExchange::{
    CloseClipboard, GetClipboardData, IsClipboardFormatAvailable, OpenClipboard,
};
use windows::Win32::System::Memory::{GlobalLock, GlobalSize, GlobalUnlock};
use windows::Win32::System::Ole::CF_UNICODETEXT;
use windows::core::Error;

use super::{aside, refused};
use crate::FileError;

const TEXT: u32 = CF_UNICODETEXT.0 as u32;
/// Another app may have the clipboard open for a moment: how often it is asked for again, and how far apart.
const TRIES: u32 = 10;
const APART: Duration = Duration::from_millis(20);

/// The clipboard, open for this thread until dropped.
struct Clipboard;

impl Clipboard {
    fn open() -> Result<Self, Error> {
        let mut tried = 1;
        loop {
            #[expect(unsafe_code, reason = "OpenClipboard takes no window here")]
            let opened = unsafe { OpenClipboard(None) };
            match opened {
                Ok(()) => return Ok(Self),
                Err(error) if tried == TRIES => return Err(error),
                Err(_) => sleep(APART),
            }
            tried += 1;
        }
    }
}

/// The text of the `_open` clipboard, up to the NUL that ends it.
#[expect(
    unsafe_code,
    reason = "the block belongs to the clipboard, which stays open while `_open` lives; it is locked while it is \
              read, and never read past its size"
)]
fn text(_open: &Clipboard) -> Result<String, Error> {
    unsafe {
        let block = HGLOBAL(GetClipboardData(TEXT)?.0);
        let start = GlobalLock(block).cast::<u16>();
        if start.is_null() {
            return Err(Error::from_win32());
        }
        let letters = std::slice::from_raw_parts(start, GlobalSize(block) / size_of::<u16>());
        let text = letters.split(|letter| *letter == 0).next();
        let text = String::from_utf16_lossy(text.unwrap_or_default());
        drop(GlobalUnlock(block)); // it "fails" when nobody else has the block locked
        Ok(text)
    }
}

impl Drop for Clipboard {
    fn drop(&mut self) {
        #[expect(unsafe_code, reason = "this thread opened the clipboard")]
        let closed = unsafe { CloseClipboard() };
        if let Err(error) = closed {
            tracing::warn!(%error, "the clipboard couldn't be closed");
        }
    }
}

pub async fn copied_text() -> Result<Option<String>, FileError> {
    aside(|| {
        #[expect(unsafe_code, reason = "IsClipboardFormatAvailable only takes a number")]
        let has_text = unsafe { IsClipboardFormatAvailable(TEXT) }.is_ok();
        if !has_text {
            return Ok(None);
        }
        let found = Clipboard::open().and_then(|clipboard| text(&clipboard));
        found.map(Some).map_err(refused)
    })
    .await
}
