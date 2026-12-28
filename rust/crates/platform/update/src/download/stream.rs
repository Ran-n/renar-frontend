/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.217959
+ Revised: 	2026/12/28 07:56:19.069059
*/

//! One download's work: the tries, the waits between them, and the pieces written to the `.part` file.

use std::fs::{File, OpenOptions};
use std::io::Write;
use std::path::Path;
use std::pin::pin;
use std::sync::atomic::Ordering;
use std::time::{Duration, Instant};

use futures_util::StreamExt;
use futures_util::future::{Either, select};

use super::{Broken, OpenError, Run, Sent, Source, Stop, goes_on, next_byte, percent};
use crate::release::MAX_RELEASE_BYTES;

/// How often a wait looks whether the download was cancelled meanwhile.
const LOOK: Duration = Duration::from_millis(50);

/// Streams the file into `run.part` until it is whole, telling `on_percent` how far it is.
///
/// # Errors
/// [`Stop`] when it was cancelled, ran out of time, is too large, or failed on its last try.
pub async fn fetch(
    source: &impl Source,
    run: &Run<'_>,
    on_percent: &mut dyn FnMut(u8),
) -> Result<(), Stop> {
    if run
        .expected
        .is_some_and(|expected| expected > MAX_RELEASE_BYTES)
    {
        return Err(Stop::TooLarge);
    }
    if let Some(folder) = run.part.parent() {
        std::fs::create_dir_all(folder).map_err(|error| Stop::Failed(error.to_string()))?;
    }
    let started = Instant::now();
    let mut attempt = 1;
    loop {
        let broken = match stream_into(source, run, started, on_percent).await {
            Ok(()) => return Ok(()),
            Err(OpenError::Stop(stop)) => return Err(stop),
            Err(OpenError::Broken(broken)) => broken,
        };
        if attempt == run.limits.attempts {
            return Err(Stop::Failed(broken.0));
        }
        tracing::warn!(reason = %broken.0, attempt, "update download interrupted: going on from where it was");
        pause(run, run.limits.pause * attempt).await?;
        attempt += 1;
    }
}

/// Waits before the next try, unless the download is cancelled meanwhile.
async fn pause(run: &Run<'_>, wait: Duration) -> Result<(), Stop> {
    let until = Instant::now() + wait;
    while Instant::now() < until {
        if run.cancel.load(Ordering::SeqCst) {
            return Err(Stop::Cancelled);
        }
        tokio::time::sleep(LOOK.min(wait)).await;
    }
    Ok(())
}

fn disk(error: &std::io::Error) -> OpenError {
    OpenError::Stop(Stop::Failed(error.to_string()))
}

/// Appends the bytes the `.part` lacks.
async fn stream_into(
    source: &impl Source,
    run: &Run<'_>,
    started: Instant,
    on_percent: &mut dyn FnMut(u8),
) -> Result<(), OpenError> {
    check(run, started)?;
    let kept = std::fs::metadata(run.part).map_or(0, |part| part.len());
    let Some(from) = next_byte(kept, run.expected) else {
        return Ok(());
    };
    let mut body = heard(run, started, source.open(from)).await??;
    let goes_on = goes_on(kept, body.sent);
    let mut written = if goes_on { kept } else { 0 };
    let total = run.expected.or(body.length.map(|length| written + length));
    if total.is_some_and(|total| total > MAX_RELEASE_BYTES) {
        return Err(OpenError::Stop(Stop::TooLarge));
    }
    let mut out = open_part(run.part, kept, body.sent).map_err(|error| disk(&error))?;
    loop {
        let Some(chunk) = heard(run, started, body.chunks.next()).await? else {
            return out.flush().map_err(|error| disk(&error));
        };
        let chunk = chunk.map_err(OpenError::Broken)?;
        check(run, started)?;
        out.write_all(&chunk).map_err(|error| disk(&error))?;
        written += chunk.len() as u64;
        match total {
            // past the announced size: the file is not the release, which the size check says next
            Some(total) if written > total => return out.flush().map_err(|error| disk(&error)),
            Some(total) => on_percent(percent(written, total)),
            None if written > MAX_RELEASE_BYTES => return Err(OpenError::Stop(Stop::TooLarge)),
            None => {}
        }
    }
}

/// What the server says next. It is given up when it says nothing for too long, or when the download has to stop.
async fn heard<T>(
    run: &Run<'_>,
    started: Instant,
    next: impl Future<Output = T>,
) -> Result<T, OpenError> {
    let next = pin!(tokio::time::timeout(run.limits.idle, next));
    let stopped = pin!(async {
        loop {
            if let Err(stop) = check(run, started) {
                return stop;
            }
            tokio::time::sleep(LOOK).await;
        }
    });
    match select(next, stopped).await {
        Either::Left((Ok(next), _)) => Ok(next),
        Either::Left((Err(_), _)) => Err(OpenError::Broken(Broken("no data for too long".into()))),
        Either::Right((stop, _)) => Err(stop),
    }
}

/// Stops a download that was cancelled or is past its deadline.
fn check(run: &Run<'_>, started: Instant) -> Result<(), OpenError> {
    if run.cancel.load(Ordering::SeqCst) {
        return Err(OpenError::Stop(Stop::Cancelled));
    }
    if started.elapsed() > run.limits.deadline {
        return Err(OpenError::Stop(Stop::TimedOut));
    }
    Ok(())
}

/// Opens the `.part` to write after its `kept` bytes, or emptied when the file starts over.
fn open_part(part: &Path, kept: u64, sent: Sent) -> std::io::Result<File> {
    let mut options = OpenOptions::new();
    if goes_on(kept, sent) {
        options.append(true);
    } else {
        options.write(true).truncate(true);
    }
    options.create(true).open(part)
}
