/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 16:14:46.008734
+ Revised: 	2026/12/29 15:35:26.089866
*/

//! The daily streak: the one its badges are given for, which counts the days something was marked as it was watched.
//!
//! The statistics have a streak of their own (`Stats::current_streak_days`), which counts days typed by hand and
//! imported ones too. No screen shows it, so the reader meets one number everywhere.

mod calendar;
mod card;
mod road;

pub use calendar::StreakCalendarScreen;
pub use card::StreakCard;

use dioxus::prelude::*;
use futures_util::future::join;
use renar_model_api::{MyBadgeShelf, StreakHistory};
use renar_platform_api::{Api, ApiError};
use renar_ui_auth::ended;
use renar_ui_watch::today;

use crate::badges::STREAK;
use crate::clock::minutes_east;

/// The streak as its card tells it.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Daily {
    /// Days in a row up to today, or to yesterday while today has nothing yet.
    pub current: i32,
    /// The longest run.
    pub longest: i32,
    /// The highest milestone that is behind: a badge is given once, so the next is above it.
    pub best: i32,
}

impl From<&MyBadgeShelf> for Daily {
    fn from(shelf: &MyBadgeShelf) -> Self {
        let streaks = shelf.badges.iter().filter(|badge| badge.code == STREAK);
        let held = streaks.map(|badge| badge.tier).max().unwrap_or_default();
        let (current, longest) = (shelf.streak.current, shelf.streak.longest);
        Self {
            current,
            longest,
            best: held.max(longest),
        }
    }
}

/// What today does for the streak.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Today {
    /// It couldn't be asked now.
    Unknown,
    /// The server is older than the days of the streak, so there is no calendar either.
    Untold,
    /// Nothing was marked yet.
    Open,
    /// It counts already.
    Counts,
}

impl From<Result<StreakHistory, ApiError>> for Today {
    fn from(answer: Result<StreakHistory, ApiError>) -> Self {
        match answer {
            Ok(history) if history.days.iter().any(|day| day.counts) => Self::Counts,
            Ok(_) => Self::Open,
            Err(ApiError::Refused { status: 404, .. }) => Self::Untold,
            Err(error) => {
                tracing::warn!(%error, "could not ask whether today counts");
                Self::Unknown
            }
        }
    }
}

/// What is known of the reader's streak, kept with their numbers above the screens.
#[derive(Clone, Copy, PartialEq)]
pub struct StreakNow {
    pub(crate) daily: Signal<Option<Daily>>,
    today: Signal<Today>,
    /// The last load brought nothing.
    failed: Signal<bool>,
    /// Counts loads: an older one that answers late is dropped.
    load: Signal<u64>,
}

impl StreakNow {
    /// Nothing known yet. Call it inside a component.
    pub fn new() -> Self {
        Self {
            daily: Signal::new(None),
            today: Signal::new(Today::Unknown),
            failed: Signal::new(false),
            load: Signal::new(0),
        }
    }

    /// Asks for the streak and for today, and shows them together. What is shown stays until they come, and also when
    /// they don't.
    pub fn refresh(mut self) {
        let load = *self.load.peek() + 1;
        self.load.set(load);
        self.failed.set(false);
        spawn(async move {
            let (api, day) = (consume_context::<Api>(), today());
            let now = api.streak_days((day, day), minutes_east(Some(day)));
            let (badges, now) = join(api.my_badges(), now).await;
            if *self.load.peek() == load {
                self.take(badges, now);
            }
        });
    }

    fn take(
        mut self,
        badges: Result<MyBadgeShelf, ApiError>,
        today: Result<StreakHistory, ApiError>,
    ) {
        match badges {
            Ok(badges) => {
                self.today.set(today.into());
                self.daily.set(Some(Daily::from(&badges)));
            }
            Err(ApiError::SessionOver) => {}
            Err(error) if ended(&error) => {}
            Err(error) => {
                tracing::warn!(%error, "could not load the streak");
                self.failed.set(true);
            }
        }
    }

    /// Forgets another account's.
    pub fn forget(mut self) {
        *self.load.write() += 1;
        self.daily.set(None);
        self.today.set(Today::Unknown);
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::{MyBadgeShelf, StreakHistory};
    use renar_platform_api::ApiError;
    use serde_json::json;

    use super::{Daily, Today};

    #[test]
    fn a_badge_stays_behind_when_its_run_is_forgotten() {
        let badge = |code, tier| {
            json!({"id": 1, "code": code, "tier": tier, "count": tier, "seen": true, "title": null,
                "earned_at": "2026-12-24T20:00:00Z", "is_complete": false})
        };
        let shelf = json!({"badges": [badge("daily_streak", 30), badge("on_air", 90)],
            "streak": {"current": 2, "longest": 12}});
        let shelf: MyBadgeShelf = serde_json::from_value(shelf).expect("a shelf");
        let daily = Daily::from(&shelf);
        assert_eq!((daily.current, daily.longest, daily.best), (2, 12, 30));
    }

    #[test]
    fn today_is_open_until_something_counts() {
        let told = |days| {
            let history = json!({"earlier": false, "days": days});
            let history: StreakHistory = serde_json::from_value(history).expect("days");
            Today::from(Ok(history))
        };
        let day = |counts| json!([{"day": "2026-12-27", "watched": 3, "counts": counts}]);
        assert_eq!(told(json!([])), Today::Open);
        assert_eq!(told(day(false)), Today::Open);
        assert_eq!(told(day(true)), Today::Counts);
    }

    #[test]
    fn an_older_server_is_told_from_one_that_is_away() {
        let older = ApiError::Refused {
            status: 404,
            detail: "Not Found".to_owned(),
        };
        assert_eq!(Today::from(Err(older)), Today::Untold);
        assert_eq!(Today::from(Err(ApiError::Unreachable)), Today::Unknown);
    }
}
