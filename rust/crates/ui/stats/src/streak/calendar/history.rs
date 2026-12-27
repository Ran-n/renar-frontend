/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.096184
+ Revised: 	2026/12/27 17:12:55.510363
*/

//! Which month is open and what is known of its days.

use dioxus::prelude::*;
use jiff::civil::Date;
use renar_model_api::{StreakDay, StreakHistory};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_watch::today;

use super::month::Month;
use crate::clock::minutes_east;

/// The open month. The last answer stays until the next one comes, so the arrows don't jump.
#[derive(Clone, Copy, PartialEq)]
pub struct History {
    pub month: Signal<Month>,
    /// The last answer, and the month it is about.
    known: Signal<Option<(Month, StreakHistory)>>,
    pub problem: Signal<Option<ApiError>>,
    /// Counts loads: an older one that answers late is dropped.
    load: Signal<u64>,
}

impl History {
    /// This month, with nothing known yet. Call it inside a component.
    pub fn new() -> Self {
        Self {
            month: Signal::new(Month::of(today())),
            known: Signal::new(None),
            problem: Signal::new(None),
            load: Signal::new(0),
        }
    }

    pub fn open(mut self, month: Month) {
        self.month.set(month);
        self.refresh();
    }

    pub fn refresh(mut self) {
        let load = *self.load.peek() + 1;
        self.load.set(load);
        self.problem.set(None);
        spawn(async move {
            let month = *self.month.peek();
            let days = (month.first(), month.last());
            let clock = minutes_east(Some(month.first()));
            let answer = consume_context::<Api>().streak_days(days, clock).await;
            if *self.load.peek() == load {
                self.take(month, answer);
            }
        });
    }

    fn take(mut self, month: Month, answer: Result<StreakHistory, ApiError>) {
        match answer {
            Ok(history) => self.known.set(Some((month, history))),
            Err(ApiError::SessionOver) => {}
            Err(error) if ended(&error) => {}
            Err(error) => {
                tracing::warn!(%error, "the calendar didn't load");
                self.problem.set(Some(error));
            }
        }
    }

    /// Whether anything ever came.
    pub fn is_known(self) -> bool {
        self.known.read().is_some()
    }

    /// Whether what is known is about the open month.
    pub fn is_here(self) -> bool {
        let known = self.known.read();
        known
            .as_ref()
            .is_some_and(|(month, _)| *month == (self.month)())
    }

    /// The open month's days; none while they are on their way.
    pub fn on(self, day: Date) -> Option<StreakDay> {
        self.known.read().as_ref()?.1.on(day)
    }

    pub fn earlier(self) -> Option<Month> {
        let known = self.known.read();
        let (month, history) = known.as_ref()?;
        month.earlier(history).filter(|_| self.is_here())
    }

    pub fn later(self) -> Option<Month> {
        (self.month)().later(today())
    }

    /// What to say of a month without anything, in English.
    pub fn nothing(self) -> Option<&'static str> {
        let known = self.known.read();
        let (_, history) = known.as_ref().filter(|_| self.is_here())?;
        let is_all = !history.earlier && self.later().is_none();
        match (history.days.is_empty(), is_all) {
            (false, _) => None,
            (true, true) => Some("Nothing watched yet"),
            (true, false) => Some("Nothing watched this month."),
        }
    }
}
