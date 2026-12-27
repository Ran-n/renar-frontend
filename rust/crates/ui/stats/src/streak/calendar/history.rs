/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.096184
+ Revised: 	2026/12/27 23:47:05.124017
*/

//! Which month is open and what is known of its days.

use dioxus::prelude::*;
use futures_util::future::try_join_all;
use jiff::civil::Date;
use renar_model_api::{StreakDay, StreakHistory};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_watch::today;

use super::month::Month;
use crate::clock::stretches;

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

/// What the days of `month` have. The server counts a request's days on one clock, so a month in which the clocks change
/// takes two.
async fn days_of(month: Month) -> Result<StreakHistory, ApiError> {
    let api = consume_context::<Api>();
    let parts = stretches(month.first(), month.last());
    let parts = parts
        .into_iter()
        .map(|(days, clock)| api.streak_days(days, clock));
    let parts = try_join_all(parts).await?;
    Ok(parts.into_iter().reduce(joined).unwrap_or_default())
}

/// `first` with the days of `rest` after its own. The day in both has what the clock that saw more of it says.
fn joined(mut first: StreakHistory, rest: StreakHistory) -> StreakHistory {
    for day in rest.days {
        match first.days.iter_mut().find(|known| known.day == day.day) {
            None => first.days.push(day),
            Some(known) => {
                known.watched = known.watched.max(day.watched);
                known.counts |= day.counts;
            }
        }
    }
    first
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
            let answer = days_of(month).await;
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

#[cfg(test)]
mod tests {
    use jiff::civil::{Date, date};
    use renar_model_api::{StreakDay, StreakHistory};

    use super::joined;

    #[test]
    fn a_day_on_two_clocks_is_there_once() {
        let change = date(2026, 10, 25);
        let of = |earlier, days: &[(Date, _, _)]| StreakHistory {
            earlier,
            days: days
                .iter()
                .map(|&(day, watched, counts)| StreakDay {
                    day,
                    watched,
                    counts,
                })
                .collect(),
        };
        let month = joined(
            of(false, &[(date(2026, 10, 3), 1, true), (change, 2, false)]),
            of(true, &[(change, 3, true), (date(2026, 10, 30), 1, false)]),
        );
        let whole = [
            (date(2026, 10, 3), 1, true),
            (change, 3, true),
            (date(2026, 10, 30), 1, false),
        ];
        assert_eq!(month, of(false, &whole));
    }
}
