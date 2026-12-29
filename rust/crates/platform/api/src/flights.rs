/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:45:56.819941
+ Revised: 	2026/12/29 20:30:00.368597
*/

//! Reads on their way, shared: two parts of the app that ask for the same thing at the same moment get one answer.
//! Nothing is kept once the answer is there.

use std::sync::{Arc, Mutex, PoisonError};

use futures_util::FutureExt;
use futures_util::future::{BoxFuture, Shared, WeakShared};
use reqwest::{Body, Request, Url};

use crate::call::{Answer, Bearer, Errand};
use crate::session::Moment;
use crate::{Api, ApiError};

/// How a read ended, for everyone who waits for it.
type Landed = Result<Arc<Answer>, ApiError>;
type Flight = Shared<BoxFuture<'static, Landed>>;

/// What tells a read from another one.
#[derive(PartialEq, Eq)]
struct Ask {
    address: Url,
    /// The question, when it isn't all in the address.
    body: Option<Vec<u8>>,
    /// A read of another session, or from before a change, is another one: its answer may be somebody else's, or old.
    moment: Moment,
}

/// The reads on their way. Only those who wait keep a read alive: one leaves without a word to the others, and when the
/// last has left the request is dropped.
#[derive(Default)]
pub(crate) struct Flights(Mutex<Vec<(Ask, WeakShared<BoxFuture<'static, Landed>>)>>);

impl Flights {
    /// The read `ask` that is on its way, or else the one `start` makes.
    fn board(&self, ask: Ask, start: impl FnOnce() -> BoxFuture<'static, Landed>) -> Flight {
        let mut flying = self.0.lock().unwrap_or_else(PoisonError::into_inner);
        flying.retain(|(_, flight)| flight.upgrade().is_some());
        let same = flying.iter().find(|(other, _)| *other == ask);
        if let Some(flight) = same.and_then(|(_, flight)| flight.upgrade()) {
            return flight;
        }
        let flight = start().shared();
        flying.extend(flight.downgrade().map(|weak| (ask, weak)));
        flight
    }
}

impl Api {
    /// Sends the session's read `request`, or waits for the same one when it is on its way; the answer is a success.
    pub(crate) async fn read_together(&self, request: Request) -> Landed {
        let ask = Ask {
            address: request.url().clone(),
            body: (request.body().and_then(Body::as_bytes)).map(<[u8]>::to_vec),
            moment: self.memory().moment(),
        };
        let api = self.clone();
        let start = move || {
            let read = async move {
                let answer = api
                    .exchange(request, (Bearer::Session, Errand::Read))
                    .await?;
                answer.checked().map(Arc::new)
            };
            // a browser's requests aren't `Send`, and its page has one thread
            #[cfg(target_family = "wasm")]
            let read = send_wrapper::SendWrapper::new(read);
            read.boxed()
        };
        self.flights().board(ask, start).await
    }
}
