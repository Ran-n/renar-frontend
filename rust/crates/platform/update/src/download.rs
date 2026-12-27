/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.120826
+ Revised: 	2026/12/27 20:18:02.309967
*/

//! Streams a release's file into its `.part` file. A dropped connection goes on from the bytes already on disk (an
//! HTTP Range request), three tries in all; a cancel (the app closing) stops at the next piece and keeps the
//! `.part`, so the next Update asks only for what is missing. Whether the finished file is the signed release is
//! [`crate::verify`]'s to say.

mod sources;
mod stream;
#[cfg(test)]
mod tests;

use std::path::Path;
use std::sync::atomic::AtomicBool;
use std::time::Duration;

use futures_util::stream::BoxStream;

pub use sources::{ServerFile, WebFile};
pub use stream::fetch;

/// How a download that didn't give an installable file ended, and how one that did.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Outcome {
    /// The verified file is on disk.
    Ok,
    /// The size or a hash differs from the release's.
    Damaged,
    /// The bytes are the release's, but no release key signed them.
    Unsigned,
    /// A network error, an HTTP error, or a full disk.
    Failed,
    /// The app closed, or the reader cancelled, while the download ran.
    Cancelled,
    /// Still running after half an hour.
    TimedOut,
    /// Announced or grown bigger than 200 MiB.
    TooLarge,
    /// The address, or one it led to, isn't https.
    NotHttps,
}

/// Why a download stopped before its file was whole.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Stop {
    /// The cancel switch was set.
    Cancelled,
    /// Past the deadline.
    TimedOut,
    /// Over 200 MiB.
    TooLarge,
    /// A request would have gone to an address that isn't https.
    NotHttps,
    /// Anything else, in words for the log (never an address: one may carry a token).
    Failed(String),
}

/// The connection dropped, in words for the log: the download goes on from where it was.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Broken(pub String);

/// Why a file couldn't be asked for.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum OpenError {
    /// The connection failed: tried again.
    Broken(Broken),
    /// The server refused: never tried again.
    Stop(Stop),
}

/// How much of the file a server sends in an answer.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Sent {
    /// Only the bytes from the one asked for on (206).
    Rest,
    /// The whole file again, whatever byte was asked for.
    Whole,
    /// Nothing: no byte comes after those kept (416), so they are the whole file or not this file at all.
    Nothing,
}

/// A file arriving.
pub struct Body {
    /// Whether the server sends only the bytes from the one asked for on, or the whole file again.
    pub sent: Sent,
    /// How many bytes it says it sends.
    pub length: Option<u64>,
    /// The pieces, as they come.
    pub chunks: BoxStream<'static, Result<Vec<u8>, Broken>>,
}

/// Where a release's file comes from.
pub trait Source {
    /// Asks for the file from byte `from` on.
    fn open(&self, from: u64) -> impl Future<Output = Result<Body, OpenError>>;
}

/// How patient a download is.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Limits {
    /// Tries in all.
    pub attempts: u32,
    /// The wait before the second try; each later one waits that much longer.
    pub pause: Duration,
    /// The whole download, tries included.
    pub deadline: Duration,
    /// The longest wait for the next piece.
    pub idle: Duration,
}

impl Limits {
    /// A release's: three tries, half an hour in all, a minute without data.
    pub const RELEASE: Self = Self {
        attempts: 3,
        pause: Duration::from_secs(2),
        deadline: Duration::from_mins(30),
        idle: Duration::from_mins(1),
    };
}

/// One download.
pub struct Run<'a> {
    /// The file the bytes are kept in until they are verified.
    pub part: &'a Path,
    /// The size the release announces, when it does.
    pub expected: Option<u64>,
    /// Set to stop.
    pub cancel: &'a AtomicBool,
    /// How patient it is.
    pub limits: Limits,
}

/// The byte to ask from when `on_disk` bytes are kept, or `None` when the file already has its announced size.
#[must_use]
pub fn next_byte(on_disk: u64, expected: Option<u64>) -> Option<u64> {
    match expected {
        Some(expected) if on_disk >= expected => None,
        _ => Some(on_disk),
    }
}

/// Whether an answer goes after the kept bytes: only when some were kept and the server sends the rest alone, or nothing. A
/// server that ignores the range sends everything again, and the file starts over.
#[must_use]
pub const fn goes_on(kept: u64, sent: Sent) -> bool {
    kept > 0 && matches!(sent, Sent::Rest | Sent::Nothing)
}

/// How far a download is, never 100 before it is verified.
#[must_use]
pub fn percent(written: u64, total: u64) -> u8 {
    let done = written.saturating_mul(100) / total.max(1);
    u8::try_from(done.min(99)).unwrap_or(99)
}
