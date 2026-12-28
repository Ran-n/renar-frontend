/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.493157
+ Revised: 	2026/12/28 05:51:18.152055
*/

//! Saving one setting of the reader's entry, so that the last choice is the one that stays, also after leaving the page.

use dioxus::prelude::*;
use renar_model_api::{Entry, EntryChange};
use renar_platform_api::{Api, ApiError};
use renar_ui_home::newest::{Heard, Newest, Sent};
use renar_ui_shared::{Turns, unsent};
use renar_ui_talk::{Home, save_entry, use_home};
use renar_ui_watch::complain;

use crate::store::Book;

/// The choices of one setting. A choice made while another is on its way is sent after it.
pub struct Saves<T: 'static> {
    book: Book,
    newest: Signal<Newest<T>>,
    saving: Signal<bool>,
    home: Home,
    /// The requests, one after another also when the page is left meanwhile.
    turns: CopyValue<Turns>,
}

// derived, they would ask the same of `T`
impl<T: 'static> Clone for Saves<T> {
    fn clone(&self) -> Self {
        *self
    }
}
impl<T: 'static> Copy for Saves<T> {}

/// What follows the server's answers to a choice.
pub struct After<S, F> {
    /// Runs once the newest choice is saved.
    pub saved: S,
    /// Runs for each choice that isn't.
    pub failed: F,
}

/// The choices of the setting that `read` finds in an entry; `first` while there is no entry.
pub fn use_saves<T>(book: Book, first: T, read: impl Fn(&Entry) -> T + 'static) -> Saves<T>
where
    T: Clone + PartialEq + 'static,
{
    let mut newest = use_signal(|| {
        let entry = book.entry.peek();
        Newest::new(entry.as_ref().map_or(first, &read))
    });
    use_effect(move || {
        if let Some(entry) = &*book.entry.read() {
            newest.write().reset_to(read(entry));
        }
    });
    Saves {
        book,
        newest,
        saving: use_signal(|| false),
        home: use_home(),
        turns: use_hook(|| CopyValue::new(Turns::default())),
    }
}

impl<T: Clone + PartialEq + 'static> Saves<T> {
    /// The newest choice, saved or not; the caller is redrawn when it changes.
    pub fn value(self) -> T {
        self.newest.read().value().clone()
    }

    /// Whether a choice is on its way; the caller is redrawn when it changes.
    pub fn is_saving(self) -> bool {
        *self.saving.read()
    }

    /// Saves `value`, which `write` puts in a change of the entry. `after.saved` runs once the newest choice is saved,
    /// and `after.failed` for each that isn't.
    pub fn choose<S, F>(
        mut self,
        value: T,
        write: impl Fn(T) -> EntryChange + 'static,
        after: After<S, F>,
    ) where
        S: Fn() + 'static,
        F: Fn(&ApiError) + 'static,
    {
        let Some(entry) = self.book.entry_id() else {
            return;
        };
        let Some(sent) = self.newest.write().choose(value) else {
            return;
        };
        self.saving.set(true);
        let held = unsent().hold(); // a choice made meanwhile goes out only after the answer
        let mut under_way = Some(self.send(entry, write(sent.value.clone()), sent));
        self.home.run(async move {
            let _held = held;
            while let Some((sent, answer)) = under_way {
                let answer = answer.await;
                let heard = self.newest.write().answered(&sent, &answer);
                let next = self.heard(heard, answer, &after);
                under_way = next.map(|next| self.send(entry, write(next.value.clone()), next));
            }
            self.saving.set(false);
        });
    }

    /// Sends `sent` as `change` of `entry`, at once or after the one on its way, and gives it back with its answer to
    /// wait for. It ends even when the page is left meanwhile.
    fn send(
        self,
        entry: i64,
        change: EntryChange,
        sent: Sent<T>,
    ) -> (
        Sent<T>,
        impl Future<Output = Result<Entry, ApiError>> + use<T>,
    ) {
        let answer = self.turns.peek().outlive(save_entry(entry, change));
        let answer = async { answer.await.unwrap_or(Err(ApiError::SessionOver)) };
        (sent, answer)
    }

    /// The page goes: sends what hasn't gone out yet, which is `typed` or else a choice still waiting for its turn.
    fn leave(self, typed: Option<T>, write: impl Fn(T) -> EntryChange) {
        let is_signed_in = consume_context::<Api>().has_session();
        let Some(entry) = self.book.entry_id().filter(|_| is_signed_in) else {
            return;
        };
        let mut newest = self.newest.peek().clone();
        let is_new = typed.is_some_and(|typed| newest.choose(typed).is_some());
        if !is_new && !newest.is_waiting() {
            return;
        }
        let saving = save_entry(entry, write(newest.value().clone()));
        drop(self.turns.peek().outlive(async move {
            if let Err(error) = saving.await {
                complain(&error, None);
            }
        }));
    }

    /// Takes the server's `answer` to a choice, and gives the newer choice to send now.
    fn heard<S, F>(
        self,
        heard: Heard<T>,
        answer: Result<Entry, ApiError>,
        after: &After<S, F>,
    ) -> Option<Sent<T>>
    where
        S: Fn(),
        F: Fn(&ApiError),
    {
        match answer {
            Ok(entry) => {
                self.book.take(entry);
                if heard.newest {
                    (after.saved)();
                }
            }
            Err(error) => (after.failed)(&error),
        }
        heard.next
    }
}

/// Saves what `typed` still has when its field goes with the page: Android's back takes it away without the cursor ever
/// leaving it.
pub fn use_leaving<T>(
    saves: &Saves<T>,
    typed: impl Fn() -> Option<T> + 'static,
    write: impl Fn(T) -> EntryChange + 'static,
) where
    T: Clone + PartialEq + 'static,
{
    let saves = *saves;
    use_drop(move || saves.leave(typed(), write));
}

#[cfg(test)]
mod tests;
