/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 23:46:58.260132
+ Revised: 	2026/12/28 05:59:30.868166
*/

//! A notification whose row goes from the list before the server has answered.

use dioxus::prelude::*;
use renar_model_api::Notification;
use renar_ui_shared::testing::{settle, use_app};
use renar_ui_stats::List;

use super::Board;
use crate::sources::Notices;

/// A row that is pressed as soon as it is drawn and gone right after.
#[component]
fn Row(board: Board, onpressed: EventHandler) -> Element {
    use_hook(|| {
        board.delete(Some(1));
        board.open(Notification::default());
        onpressed.call(());
    });
    rsx! {}
}

/// Nothing could be deleted or opened any more until the screen was built again.
#[test]
fn a_board_is_free_again_after_the_pressed_row_is_gone() {
    fn app() -> Element {
        use_app();
        let board = use_hook(|| Board::new(List::new(Notices)));
        use_context_provider(|| board);
        let mut shows_row = use_signal(|| true);
        rsx! {
            if shows_row() {
                Row { board, onpressed: move |()| shows_row.set(false) }
            }
        }
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    settle(&mut dom);
    dom.in_scope(ScopeId::APP, || {
        let board = consume_context::<Board>();
        assert!(!*board.deleting.peek() && board.opening.peek().is_none());
    });
}

#[test]
fn the_notification_pressed_last_is_the_one_being_opened() {
    fn app() -> Element {
        use_app();
        use_context_provider(|| Board::new(List::new(Notices)));
        rsx! {}
    }
    let mut dom = VirtualDom::new(app);
    dom.rebuild_in_place();
    let opening = |dom: &VirtualDom| {
        dom.in_scope(ScopeId::APP, || *consume_context::<Board>().opening.peek())
    };
    dom.in_scope(ScopeId::APP, || {
        for id in [1, 2] {
            consume_context::<Board>().open(Notification {
                id,
                media_item_id: Some(id),
                ..Notification::default()
            });
        }
    });
    assert_eq!(opening(&dom), Some(2), "the row says so at once");
    settle(&mut dom);
    assert_eq!(opening(&dom), None);
}
