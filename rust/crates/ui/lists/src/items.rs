/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.132926
+ Revised: 	2026/12/25 02:50:31.132926
*/

//! The titles on one list, and the order the reader puts them in.

use std::cell::RefCell;
use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::ListItem;
use renar_platform_api::{Api, ApiError};

use crate::saving::{Saving, is_over, told, use_saving};

/// Which way a title is moved.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Move {
    /// One place earlier.
    Up,
    /// One place later.
    Down,
}

/// Moves the item `id` one place. Whether it had where to go.
fn moved(items: &mut [ListItem], id: i64, way: Move) -> bool {
    let Some(at) = items.iter().position(|item| item.id == id) else {
        return false;
    };
    let to = match way {
        Move::Up => at.checked_sub(1),
        Move::Down => Some(at + 1).filter(|to| *to < items.len()),
    };
    to.inspect(|to| items.swap(at, *to)).is_some()
}

/// The newest order that hasn't been sent.
type Waiting = Rc<RefCell<Option<Vec<i64>>>>;

/// Sends the order waiting, and the ones that take its place meanwhile, one request at a time.
async fn send(api: Api, list: i64, waiting: Waiting) -> Result<(), ApiError> {
    loop {
        let Some(order) = waiting.take() else {
            return Ok(());
        };
        api.reorder_list(list, &order).await?;
    }
}

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
pub struct Items {
    list: i64,
    /// The titles; `None` while they are on their way.
    pub rows: Signal<Option<Vec<ListItem>>>,
    /// The last load failed.
    pub failed: Signal<bool>,
    saving: Saving,
    /// Counts loads: an older one that answers late is dropped.
    load: CopyValue<u64>,
    sending: CopyValue<bool>,
    waiting: CopyValue<Waiting>,
}

/// What is on `list`, on its way.
pub fn use_items(list: i64) -> Items {
    let items = Items {
        list,
        rows: use_signal(|| None),
        failed: use_signal(|| false),
        saving: use_saving(),
        load: use_hook(|| CopyValue::new(0)),
        sending: use_hook(|| CopyValue::new(false)),
        waiting: use_hook(|| CopyValue::new(Waiting::default())),
    };
    use_hook(|| items.load());
    items
}

impl Items {
    /// Loads the list. What is on screen stays until it is there.
    pub fn load(mut self) {
        let load = self.load.cloned() + 1;
        self.load.set(load);
        let api = consume_context::<Api>();
        self.saving.stay(async move {
            let list = api.list(self.list).await;
            if self.load.cloned() != load {
                return;
            }
            match list {
                Ok(list) => {
                    self.failed.set(false);
                    self.rows.set(Some(list.items));
                }
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, list = self.list, "could not load a list");
                    self.failed.set(true);
                }
            }
        });
    }

    /// Starts again after a load failed.
    pub fn retry(mut self) {
        self.failed.set(false);
        self.rows.set(None);
        self.load();
    }

    /// Takes a title off the list.
    pub fn remove(self, item: i64) {
        let (api, list) = (consume_context::<Api>(), self.list);
        let work = async move { api.remove_from_list(list, item).await };
        self.saving.run(work, move |()| self.load());
    }

    /// Moves a title one place, at once; the server hears it after.
    pub fn shift(mut self, item: i64, way: Move) {
        let mut rows = self.rows.peek().clone().unwrap_or_default();
        if !moved(&mut rows, item, way) {
            return;
        }
        let order = rows.iter().map(|item| item.id).collect();
        self.rows.set(Some(rows));
        self.waiting.peek().replace(Some(order));
        self.send_order();
    }

    /// Sends the newest order. Moves made while one is on its way wait for it: each builds on the one before.
    fn send_order(mut self) {
        if self.sending.cloned() {
            return;
        }
        self.sending.set(true);
        let work = send(consume_context::<Api>(), self.list, self.waiting.cloned());
        let sent = told(work);
        self.saving.stay(async move {
            let sent = sent.await;
            self.sending.set(false);
            if sent.is_none() {
                self.waiting.peek().take();
                self.load(); // back to the order the server has
            } else if self.waiting.peek().borrow().is_some() {
                self.send_order();
            }
        });
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Kind, ListItem};

    use super::{Move, moved};

    fn after(id: i64, way: Move) -> (bool, Vec<i64>) {
        let item = |id| ListItem {
            id,
            title_id: id,
            media_type: Kind::Film,
            title: "Winter Meridian".into(),
            poster_url: None,
            position: 0,
        };
        let mut items = [item(1), item(2), item(3)];
        let went = moved(&mut items, id, way);
        (went, items.iter().map(|item| item.id).collect())
    }

    #[test]
    fn a_title_moves_one_place() {
        assert_eq!(after(2, Move::Up), (true, vec![2, 1, 3]));
        assert_eq!(after(2, Move::Down), (true, vec![1, 3, 2]));
    }

    #[test]
    fn the_ends_and_an_unknown_title_stay() {
        for (id, way) in [(1, Move::Up), (3, Move::Down), (9, Move::Up)] {
            assert_eq!(after(id, way), (false, vec![1, 2, 3]));
        }
    }
}
