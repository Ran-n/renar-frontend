/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:38:05.631345
+ Revised: 	2026/12/29 21:51:38.115609
*/

//! Who the app is signed in as, and which answers still belong to them.

use renar_platform_time::Instant;
use std::fmt;
use std::sync::{Mutex, MutexGuard, PoisonError};
use std::time::Duration;

use tokio::sync::{Mutex as Turn, MutexGuard as Held};

/// How long after a write of this session the server's news of a change still counts as its echo.
const ECHO: Duration = Duration::from_secs(3);

/// The step a sign-in with an authenticator is at. The server's proof of the password is good for that step only, and
/// is never printed.
#[derive(Clone, PartialEq, Eq)]
pub struct Challenge {
    /// The account must have an authenticator and has none yet: it is set up now.
    pub must_set_up: bool,
    pub(crate) proof: String,
}

impl fmt::Debug for Challenge {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.debug_struct("Challenge")
            .field("must_set_up", &self.must_set_up)
            .finish_non_exhaustive()
    }
}

/// A session: its token, and a number that tells it from the ones before.
#[derive(Clone, Default, PartialEq, Eq)]
pub(crate) struct Session {
    pub(crate) number: u64,
    pub(crate) token: Option<String>,
}

/// What a read's answer can be no older than: a read of another session, or from before a change, had another one.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) struct Moment {
    session: u64,
    changes: u64,
}

#[derive(Default)]
struct State {
    session: Session,
    writing: u32,
    /// Those of them that send a file, which can take half an hour and change nothing until it is there.
    files: u32,
    last_write: Option<Instant>,
    home: u64,
    /// Grows when a write starts, when it ends, and when the server tells of a change.
    changes: u64,
    /// Since when there is no line to the server's news, or since the screens caught up without one.
    no_line: Option<Instant>,
}

/// What the client remembers between requests.
#[derive(Default)]
pub(crate) struct Memory {
    state: Mutex<State>,
    renewal: Turn<()>,
}

impl Memory {
    pub(crate) fn with_token(token: Option<String>) -> Self {
        let memory = Self::default();
        memory.state().session.token = token;
        memory
    }

    fn state(&self) -> MutexGuard<'_, State> {
        self.state.lock().unwrap_or_else(PoisonError::into_inner)
    }

    pub(crate) fn session(&self) -> Session {
        self.state().session.clone()
    }

    /// Starts another session: answers still on their way belong to the one before.
    pub(crate) fn begin(&self, token: Option<String>) {
        let session = &mut self.state().session;
        session.number += 1;
        session.token = token;
    }

    /// The same session goes on with another token.
    pub(crate) fn renew(&self, token: String) {
        self.state().session.token = Some(token);
    }

    /// Held by the call that gets the session another token, from before it is sent until the token is here: the server
    /// may refuse the old one meanwhile.
    pub(crate) async fn renewal(&self) -> Held<'_, ()> {
        self.renewal.lock().await
    }

    /// The token the session `before` goes on with in place of its own, which the server refused; `None` when it has no
    /// other. Waits for a [`Self::renewal`] under way.
    pub(crate) async fn renewed(&self, before: &Session) -> Option<String> {
        drop(self.renewal().await);
        let now = self.session();
        let new = now.token.filter(|_| now.number == before.number)?;
        (Some(&new) != before.token.as_ref()).then_some(new)
    }

    /// Notes a write until the guard goes, also when its request is dropped half way.
    pub(crate) fn writing(&self, write: Write) -> Writing<'_> {
        let mut state = self.state();
        state.writing += 1;
        state.files += u32::from(write == Write::File);
        state.changes += 1;
        drop(state);
        Writing(self, write)
    }

    /// The server told of a change: a read that is on its way may not know of it.
    pub(crate) fn note_change(&self) {
        self.state().changes += 1;
    }

    pub(crate) fn moment(&self) -> Moment {
        let state = self.state();
        Moment {
            session: state.session.number,
            changes: state.changes,
        }
    }

    pub(crate) fn writes(&self) -> u32 {
        self.state().writing
    }

    pub(crate) fn wrote_recently(&self) -> bool {
        let state = self.state();
        state.writing > state.files || state.last_write.is_some_and(|done| done.elapsed() < ECHO)
    }

    /// The server's news are heard from now on.
    pub(crate) fn opened_line(&self) {
        self.state().no_line = None;
    }

    /// They aren't any more.
    pub(crate) fn lost_line(&self) {
        self.state().no_line = Some(Instant::now());
    }

    /// The screens are read again: without a line, the time counts from now.
    pub(crate) fn caught_up(&self) {
        let mut state = self.state();
        state.no_line = state.no_line.map(|_| Instant::now());
    }

    /// How long the server's news haven't been heard; `None` while they are.
    pub(crate) fn without_line(&self) -> Option<Duration> {
        self.state().no_line.map(|since| since.elapsed())
    }

    pub(crate) fn home_moved(&self) {
        self.state().home += 1;
    }

    pub(crate) fn home(&self) -> u64 {
        self.state().home
    }
}

/// What a write sends.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(crate) enum Write {
    Change,
    File,
}

/// A write under way.
pub(crate) struct Writing<'a>(&'a Memory, Write);

impl Drop for Writing<'_> {
    fn drop(&mut self) {
        let mut state = self.0.state();
        state.writing -= 1;
        state.files -= u32::from(self.1 == Write::File);
        state.changes += 1;
        state.last_write = Some(Instant::now());
    }
}

#[cfg(test)]
mod tests {
    use super::{Challenge, Memory, Write};

    #[test]
    fn a_dropped_write_no_longer_counts_as_under_way() {
        let memory = Memory::default();
        assert!(!memory.wrote_recently());
        let write = memory.writing(Write::Change);
        assert_eq!(memory.writes(), 1);
        drop(write);
        assert_eq!(memory.writes(), 0);
        assert!(memory.wrote_recently());
    }

    #[test]
    fn a_file_on_its_way_hides_no_news_but_is_waited_for() {
        let memory = Memory::default();
        let file = memory.writing(Write::File);
        assert_eq!(memory.writes(), 1);
        assert!(!memory.wrote_recently());
        let change = memory.writing(Write::Change);
        assert!(memory.wrote_recently());
        drop((change, file));
        assert_eq!(memory.writes(), 0);
    }

    #[test]
    fn a_write_a_change_and_another_session_each_begin_another_moment() {
        let memory = Memory::default();
        let mut moments = vec![memory.moment()];
        let write = memory.writing(Write::Change);
        moments.push(memory.moment());
        drop(write);
        moments.push(memory.moment());
        memory.note_change();
        moments.push(memory.moment());
        memory.begin(None);
        moments.push(memory.moment());
        assert_eq!(memory.moment(), moments[4]);
        moments.dedup();
        assert_eq!(moments.len(), 5);
    }

    #[test]
    fn catching_up_never_loses_an_open_line() {
        let memory = Memory::default();
        memory.lost_line();
        memory.caught_up();
        assert!(memory.without_line().is_some());
        memory.opened_line();
        memory.caught_up();
        assert_eq!(memory.without_line(), None);
    }

    #[test]
    fn a_challenge_never_prints_its_proof() {
        let challenge = Challenge {
            must_set_up: false,
            proof: "hush".into(),
        };
        assert!(!format!("{challenge:?}").contains("hush"));
    }
}
