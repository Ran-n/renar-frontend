/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:31.132926
+ Revised: 	2026/12/28 06:59:47.453770
*/

//! The titles on one list, and the order the reader puts them in.

use std::cell::RefCell;
use std::collections::BTreeSet;
use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::ListItem;
use renar_platform_api::{Api, ApiError};
use renar_ui_shared::{Change, Toasts, Turns, Words, refill, use_changes};

use crate::saving::{Saving, is_over, told_in_turn, use_saving};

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

/// What is sent of the list, one request at a time: the server refuses an order that has other titles than the list.
#[derive(Clone, Default)]
struct Sending {
    turns: Turns,
    /// The newest order that hasn't been sent.
    order: Rc<RefCell<Option<Vec<i64>>>>,
    /// The titles the server took off the list, which an order made before that may still have.
    gone: Rc<RefCell<BTreeSet<i64>>>,
}

impl Sending {
    /// The order to send now, if there is one, without the titles that went since it was made.
    fn next(&self) -> Option<Vec<i64>> {
        let mut order = self.order.take()?;
        let gone = self.gone.borrow();
        order.retain(|item| !gone.contains(item));
        Some(order)
    }

    /// Sends the order waiting, and the ones that take its place meanwhile.
    async fn send(self, api: Api, list: i64) -> Result<(), ApiError> {
        while let Some(order) = self.next() {
            api.reorder_list(list, &order).await?;
        }
        Ok(())
    }

    async fn remove(self, api: Api, list: i64, item: i64) -> Result<(), ApiError> {
        api.remove_from_list(list, item).await?;
        self.gone.borrow_mut().insert(item);
        Ok(())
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
    /// The newest load hasn't answered.
    loading: CopyValue<bool>,
    /// A load was put off until the order is sent: the server's would undo what the reader just moved.
    put_off: CopyValue<bool>,
    sending: CopyValue<bool>,
    line: CopyValue<Sending>,
    /// The titles on their way off the list.
    going: CopyValue<BTreeSet<i64>>,
}

/// What is on `list`, on its way.
pub fn use_items(list: i64) -> Items {
    let items = Items {
        list,
        rows: use_signal(|| None),
        failed: use_signal(|| false),
        saving: use_saving(),
        load: use_hook(|| CopyValue::new(0)),
        loading: use_hook(|| CopyValue::new(false)),
        put_off: use_hook(|| CopyValue::new(false)),
        sending: use_hook(|| CopyValue::new(false)),
        line: use_hook(|| CopyValue::new(Sending::default())),
        going: use_hook(|| CopyValue::new(BTreeSet::new())),
    };
    use_hook(|| items.load());
    use_changes(move |change| {
        if change == Change::Everything {
            items.load();
        }
    });
    items
}

impl Items {
    /// Loads the list. What is on screen stays until it is there.
    pub fn load(mut self) {
        if self.sending.cloned() {
            self.put_off.set(true);
            return;
        }
        self.loading.set(true);
        let load = self.load.cloned() + 1;
        self.load.set(load);
        let (api, lang) = (consume_context::<Api>(), consume_context::<Words>().lang());
        self.saving.stay(async move {
            let list = api.list(self.list, lang).await;
            if self.load.cloned() != load {
                return;
            }
            self.loading.set(false);
            match list {
                Ok(list) => {
                    self.failed.set(false);
                    refill(self.rows, list.items);
                }
                Err(error) if is_over(&error) => {}
                Err(error) => {
                    tracing::warn!(%error, list = self.list, "could not load a list");
                    self.not_loaded(&error);
                }
            }
        });
    }

    /// The titles on screen stay, and a line says that they may be old, unless the list itself is gone.
    fn not_loaded(mut self, error: &ApiError) {
        if self.rows.peek().is_none() || error.is_missing() {
            self.failed.set(true);
            return;
        }
        let words = consume_context::<Words>();
        consume_context::<Toasts>().complain(words.tr("Could not load list"));
    }

    /// Drops the answer of a load on its way, from before what the reader does now, and asks for it later.
    fn put_off_load(mut self) {
        if self.loading.replace(false) {
            self.load.set(self.load.cloned() + 1);
            self.put_off.set(true);
        }
    }

    /// Starts again after a load failed.
    pub fn retry(mut self) {
        self.failed.set(false);
        self.rows.set(None);
        self.load();
    }

    /// Takes a title off the list. Several may go at a time, each once.
    pub fn remove(mut self, item: i64) {
        if !self.going.write().insert(item) {
            return;
        }
        let line = self.line.cloned();
        let removing = line.clone().remove(consume_context(), self.list, item);
        let removed = told_in_turn(&line.turns, removing);
        self.saving.stay(async move {
            let removed = removed.await;
            self.going.write().remove(&item);
            if removed.is_some() {
                self.load();
            }
        });
    }

    /// Moves a title one place, at once; the server hears it after.
    pub fn shift(mut self, item: i64, way: Move) {
        let mut rows = self.rows.peek().clone().unwrap_or_default();
        if !moved(&mut rows, item, way) {
            return;
        }
        let order = rows.iter().map(|item| item.id).collect();
        self.put_off_load();
        self.rows.set(Some(rows));
        self.line.peek().order.replace(Some(order));
        self.send_order();
    }

    /// Sends the newest order. Moves made while one is on its way wait for it: each builds on the one before.
    fn send_order(mut self) {
        if self.sending.cloned() {
            return;
        }
        self.sending.set(true);
        let line = self.line.cloned();
        let sent = told_in_turn(&line.turns, line.clone().send(consume_context(), self.list));
        self.saving.stay(async move {
            let sent = sent.await;
            self.sending.set(false);
            if sent.is_none() {
                self.line.peek().order.take();
                self.put_off.set(false);
                self.load(); // back to the order the server has
            } else if self.line.peek().order.borrow().is_some() {
                self.send_order();
            } else if self.put_off.replace(false) {
                self.load();
            }
        });
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Kind, ListItem};

    use super::{Move, Sending, moved};

    #[test]
    fn an_order_leaves_out_what_was_removed_since() {
        let line = Sending::default();
        line.order.replace(Some(vec![2, 1, 3]));
        line.gone.borrow_mut().insert(1);
        assert_eq!(line.next(), Some(vec![2, 3]));
        assert_eq!(line.next(), None);
    }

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
