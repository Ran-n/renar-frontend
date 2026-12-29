/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 20:30:04.107404
+ Revised: 	2026/12/29 20:30:04.107404
*/

//! The browser's: its clock, and its `setTimeout`.

use std::future::Future;
use std::pin::pin;
use std::time::Duration;

use futures_util::future::{Either, select};
use send_wrapper::SendWrapper;
pub use web_time::Instant as TimerInstant;
pub use web_time::{Instant, SystemTime, UNIX_EPOCH};

/// The longest a browser's timer waits; a longer one ends at once.
const LONGEST: Duration = Duration::from_millis(i32::MAX as u64);

/// Waits `wait`. It is `Send` for the callers that need that: the page has one thread.
pub fn sleep(wait: Duration) -> impl Future<Output = ()> + Send {
    SendWrapper::new(async move {
        gloo_timers::future::sleep(wait.min(LONGEST)).await;
    })
}

/// `work` took longer than it was given.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Elapsed;

/// What `work` gives, unless it takes longer than `limit`.
///
/// # Errors
/// [`Elapsed`] when it does.
pub async fn timeout<F: Future>(limit: Duration, work: F) -> Result<F::Output, Elapsed> {
    let work = pin!(work);
    match select(work, pin!(sleep(limit))).await {
        Either::Left((done, _)) => Ok(done),
        Either::Right(_) => Err(Elapsed),
    }
}
