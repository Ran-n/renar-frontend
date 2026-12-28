/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.266697
+ Revised: 	2026/12/28 07:56:19.098500
*/

//! A download goes on from where it stopped, and starts over when the server sends everything again.

use std::path::{Path, PathBuf};
use std::sync::Mutex;
use std::sync::atomic::{AtomicBool, Ordering};
use std::time::Duration;

use futures_util::StreamExt;
use futures_util::stream;
use tempfile::TempDir;

use super::*;

const FILE: &[u8] = b"0123456789abcdefghijklmnopqrstuvwxyz";

/// A server that drops the connection after `breaks_after` bytes of each of its first `breaks` answers.
struct Server {
    honours_range: bool,
    breaks: Mutex<u32>,
    breaks_after: usize,
    asked_from: Mutex<Vec<u64>>,
}

impl Server {
    /// One that honours a range.
    fn new(breaks: u32) -> Self {
        Self {
            honours_range: true,
            breaks: Mutex::new(breaks),
            breaks_after: 10,
            asked_from: Mutex::new(Vec::new()),
        }
    }

    /// One that sends the whole file again, whatever byte was asked for.
    fn ignoring_the_range(breaks: u32) -> Self {
        Self {
            honours_range: false,
            ..Self::new(breaks)
        }
    }

    fn asked_from(&self) -> Vec<u64> {
        self.asked_from.lock().expect("not poisoned").clone()
    }
}

impl Source for Server {
    async fn open(&self, from: u64) -> Result<Body, OpenError> {
        self.asked_from.lock().expect("not poisoned").push(from);
        let partial = self.honours_range && from > 0;
        if partial && from >= FILE.len() as u64 {
            return Ok(Body {
                sent: Sent::Nothing,
                length: Some(0),
                chunks: stream::empty().boxed(),
            });
        }
        let start = if partial {
            usize::try_from(from).expect("small")
        } else {
            0
        };
        let rest = &FILE[start..];
        let mut breaks = self.breaks.lock().expect("not poisoned");
        let mut pieces: Vec<Result<Vec<u8>, Broken>> = Vec::new();
        if *breaks > 0 {
            *breaks -= 1;
            pieces.push(Ok(rest[..self.breaks_after.min(rest.len())].to_vec()));
            pieces.push(Err(Broken("the connection failed".into())));
        } else {
            pieces.extend(rest.chunks(7).map(|piece| Ok(piece.to_vec())));
        }
        Ok(Body {
            sent: if partial { Sent::Rest } else { Sent::Whole },
            length: Some(rest.len() as u64),
            chunks: stream::iter(pieces).boxed(),
        })
    }
}

const QUICK: Limits = Limits {
    attempts: 3,
    pause: Duration::from_millis(1),
    deadline: Duration::from_secs(30),
    idle: Duration::from_secs(5),
};

fn scratch() -> (TempDir, PathBuf) {
    let folder = tempfile::tempdir().expect("a scratch folder");
    let part = folder
        .path()
        .join("updates")
        .join("renar-0.31.0-arm64-v8a.apk.part");
    (folder, part)
}

async fn download(
    server: &Server,
    part: &Path,
    cancel: &AtomicBool,
) -> (Result<(), Stop>, Vec<u8>) {
    let run = Run {
        part,
        expected: Some(FILE.len() as u64),
        cancel,
        limits: QUICK,
    };
    let mut seen = Vec::new();
    let ended = fetch(server, &run, &mut |percent| seen.push(percent)).await;
    (ended, seen)
}

#[test]
fn the_byte_asked_for_is_the_first_one_missing() {
    assert_eq!(next_byte(0, Some(36)), Some(0));
    assert_eq!(next_byte(10, Some(36)), Some(10));
    assert_eq!(next_byte(36, Some(36)), None);
    assert_eq!(next_byte(40, Some(36)), None);
    assert_eq!(next_byte(10, None), Some(10));
}

#[test]
fn only_a_partial_answer_to_kept_bytes_goes_after_them() {
    assert!(goes_on(10, Sent::Rest));
    assert!(!goes_on(10, Sent::Whole));
    assert!(!goes_on(0, Sent::Rest));
    assert!(goes_on(10, Sent::Nothing));
}

#[test]
fn progress_never_reads_100_before_the_file_is_verified() {
    assert_eq!(percent(0, 36), 0);
    assert_eq!(percent(18, 36), 50);
    assert_eq!(percent(36, 36), 99);
    assert_eq!(percent(5, 0), 99);
}

#[tokio::test]
async fn a_whole_download_writes_the_file_and_tells_how_far_it_is() {
    let (_folder, part) = scratch();
    let server = Server::new(0);
    let (ended, seen) = download(&server, &part, &AtomicBool::new(false)).await;
    assert_eq!(ended, Ok(()));
    assert_eq!(std::fs::read(&part).expect("written"), FILE);
    assert_eq!(server.asked_from(), [0]);
    assert!(seen.windows(2).all(|pair| pair[0] <= pair[1]), "{seen:?}");
    assert_eq!(seen.last(), Some(&99));
}

#[tokio::test]
async fn a_dropped_connection_goes_on_from_the_bytes_on_disk() {
    let (_folder, part) = scratch();
    let server = Server::new(2);
    let (ended, _) = download(&server, &part, &AtomicBool::new(false)).await;
    assert_eq!(ended, Ok(()));
    assert_eq!(std::fs::read(&part).expect("written"), FILE);
    assert_eq!(server.asked_from(), [0, 10, 20]);
}

#[tokio::test]
async fn a_part_file_from_an_earlier_run_is_only_completed() {
    let (_folder, part) = scratch();
    std::fs::create_dir_all(part.parent().expect("in a folder")).expect("made");
    std::fs::write(&part, &FILE[..25]).expect("written");
    let server = Server::new(0);
    let (ended, _) = download(&server, &part, &AtomicBool::new(false)).await;
    assert_eq!(ended, Ok(()));
    assert_eq!(std::fs::read(&part).expect("written"), FILE);
    assert_eq!(server.asked_from(), [25]);
}

#[tokio::test]
async fn a_server_that_ignores_the_range_starts_the_file_over() {
    let (_folder, part) = scratch();
    std::fs::create_dir_all(part.parent().expect("in a folder")).expect("made");
    std::fs::write(&part, b"XXXXXXXXXXXX").expect("written");
    let server = Server::ignoring_the_range(0);
    let (ended, _) = download(&server, &part, &AtomicBool::new(false)).await;
    assert_eq!(ended, Ok(()));
    assert_eq!(std::fs::read(&part).expect("written"), FILE);
    assert_eq!(server.asked_from(), [12]);
}

#[tokio::test]
async fn a_file_already_whole_asks_for_nothing() {
    let (_folder, part) = scratch();
    std::fs::create_dir_all(part.parent().expect("in a folder")).expect("made");
    std::fs::write(&part, FILE).expect("written");
    let server = Server::new(0);
    let (ended, _) = download(&server, &part, &AtomicBool::new(false)).await;
    assert_eq!(ended, Ok(()));
    assert!(server.asked_from().is_empty());
}

/// Forges don't say how long a file is, so only the server can tell that nothing is missing.
#[tokio::test]
async fn a_file_already_whole_is_kept_when_its_size_is_not_known() {
    let (_folder, part) = scratch();
    std::fs::create_dir_all(part.parent().expect("in a folder")).expect("made");
    std::fs::write(&part, FILE).expect("written");
    let server = Server::new(0);
    let cancel = AtomicBool::new(false);
    let run = Run {
        part: &part,
        expected: None,
        cancel: &cancel,
        limits: QUICK,
    };
    assert_eq!(fetch(&server, &run, &mut |_| ()).await, Ok(()));
    assert_eq!(std::fs::read(&part).expect("kept"), FILE);
    assert_eq!(server.asked_from(), [36]);
}

#[tokio::test]
async fn the_third_failure_ends_the_download_and_keeps_the_part_for_the_next_try() {
    let (_folder, part) = scratch();
    let server = Server::new(3);
    let (ended, _) = download(&server, &part, &AtomicBool::new(false)).await;
    assert_eq!(ended, Err(Stop::Failed("the connection failed".into())));
    assert_eq!(std::fs::read(&part).expect("kept"), &FILE[..30]);
    // the next Update asks only for what is missing
    let (ended, _) = download(&server, &part, &AtomicBool::new(false)).await;
    assert_eq!(ended, Ok(()));
    assert_eq!(server.asked_from(), [0, 10, 20, 30]);
}

#[tokio::test]
async fn a_cancelled_download_stops_and_keeps_its_part() {
    let (_folder, part) = scratch();
    let cancel = AtomicBool::new(false);
    let server = Server::new(1);
    let run = Run {
        part: &part,
        expected: Some(FILE.len() as u64),
        cancel: &cancel,
        limits: QUICK,
    };
    let ended = fetch(&server, &run, &mut |_| cancel.store(true, Ordering::SeqCst)).await;
    assert_eq!(ended, Err(Stop::Cancelled));
    assert_eq!(std::fs::read(&part).expect("kept"), &FILE[..10]);
}

/// A server that takes the request and says nothing, or nothing more after the first bytes.
struct Silent {
    begins: bool,
}

impl Source for Silent {
    async fn open(&self, _from: u64) -> Result<Body, OpenError> {
        if !self.begins {
            std::future::pending::<()>().await;
        }
        let first = stream::iter([Ok(FILE[..10].to_vec())]);
        Ok(Body {
            sent: Sent::Whole,
            length: Some(FILE.len() as u64),
            chunks: first.chain(stream::pending()).boxed(),
        })
    }
}

#[tokio::test]
async fn a_silent_server_is_given_up_and_never_holds_a_cancel_up() {
    for begins in [false, true] {
        let (_folder, part) = scratch();
        let cancel = AtomicBool::new(false);
        let limits = Limits {
            idle: Duration::from_millis(80),
            ..QUICK
        };
        let mut run = Run {
            part: &part,
            expected: Some(FILE.len() as u64),
            cancel: &cancel,
            limits,
        };
        let silent = Silent { begins };
        let ended = fetch(&silent, &run, &mut |_| ()).await;
        assert_eq!(ended, Err(Stop::Failed("no data for too long".into())));
        run.limits = QUICK;
        let cancelling = async {
            tokio::time::sleep(Duration::from_millis(80)).await;
            cancel.store(true, Ordering::SeqCst);
        };
        let ignored = &mut |_| ();
        let ended = futures_util::future::join(fetch(&silent, &run, ignored), cancelling);
        let ended = tokio::time::timeout(Duration::from_secs(2), ended).await;
        assert_eq!(ended.expect("at once").0, Err(Stop::Cancelled));
    }
}

#[tokio::test]
async fn a_release_announced_over_200_mib_is_refused_before_a_byte_is_asked() {
    let (_folder, part) = scratch();
    let server = Server::new(0);
    let cancel = AtomicBool::new(false);
    let run = Run {
        part: &part,
        expected: Some((200 << 20) + 1),
        cancel: &cancel,
        limits: QUICK,
    };
    assert_eq!(fetch(&server, &run, &mut |_| ()).await, Err(Stop::TooLarge));
    assert!(server.asked_from().is_empty());
}

#[tokio::test]
async fn a_server_that_sends_more_than_announced_is_cut_off() {
    let (_folder, part) = scratch();
    let server = Server::new(0);
    let cancel = AtomicBool::new(false);
    let run = Run {
        part: &part,
        expected: Some(20),
        cancel: &cancel,
        limits: QUICK,
    };
    assert_eq!(fetch(&server, &run, &mut |_| ()).await, Ok(()));
    // one piece past the announced size, then nothing more: the size check calls it damaged
    assert_eq!(std::fs::metadata(&part).expect("kept").len(), 21);
}
