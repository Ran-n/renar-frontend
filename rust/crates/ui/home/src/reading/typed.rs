/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:29.701841
+ Revised: 	2026/12/28 05:51:19.183902
*/

//! The page typed in a book card's field.

use dioxus::prelude::*;
use renar_model_api::Entry;
use renar_ui_shared::unsent;

use super::Reading;
use crate::session::is_over;
use crate::wording::books::typed_page;

impl Reading {
    /// Saves the typed page, when it is another one. Enter and leaving the field both ask, and it is sent once.
    pub fn submit(mut self) {
        if *self.sending.peek() {
            return;
        }
        self.sending.set(true);
        let held = unsent().hold();
        self.run(async move {
            let _held = held;
            self.send_typed().await;
            self.sending.set(false);
        });
    }

    /// Sends what is typed until the server has it: a page typed during a save goes out after it.
    async fn send_typed(mut self) {
        let mut last: Option<(i32, Entry)> = None;
        while let Some(pages) = self.typed_to_send(last.as_ref().map(|(sent, _)| *sent)) {
            let turn = self.turn.peek().clone();
            let _held = turn.lock().await;
            let tap = self.pages.peek().newest_tap();
            match self.save(pages).await {
                Ok(entry) => {
                    self.pages.write().took(tap, entry.pages_read);
                    last = Some((pages, entry));
                }
                Err(error) if is_over(&error) => return,
                Err(error) => {
                    self.problem.set(self.words.error(&error));
                    break;
                }
            }
        }
        if let Some((sent, entry)) = last {
            let typed = typed_page(&self.typed.peek());
            if typed == Some(sent) || typed == Some(entry.pages_read) {
                self.repaint();
            }
        }
    }

    /// The typed page when it has to be sent; `sent` went out just now. One that can't be read says so.
    fn typed_to_send(mut self, sent: Option<i32>) -> Option<i32> {
        let Some(pages) = typed_page(&self.typed.peek()) else {
            self.problem
                .set(self.words.tr("Enter a page number").to_owned());
            return None;
        };
        self.problem.set(String::new());
        let is_new = pages != self.pages.peek().shown() && Some(pages) != sent;
        is_new.then_some(pages)
    }
}
