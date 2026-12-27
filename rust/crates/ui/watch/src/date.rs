/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.769255
+ Revised: 	2026/12/25 02:50:47.769255
*/

//! The date of a watch, with the pencil that changes it.

use dioxus::prelude::*;
use jiff::ZonedDateTime;
use jiff::civil::{Date, Time, date};
use renar_model_api::RatingsSummary;
use renar_model_i18n::fill;
use renar_platform_api::{Api, Watch, When};
use renar_ui_shared::{Dialog, Icon, Problem, Symbol, Words, use_words};

use crate::{Moment, change, complain, moment_text};

/// Nothing was watched before there were films; the server refuses it too.
const FIRST_DAY: Date = date(1900, 1, 1);
/// What a date that couldn't be saved says.
pub const NOT_CHANGED: &str = "Could not change the date — please try again.";

/// When `watch` of the entry `entry` happened, under its check. `None` is a finished film nobody dated.
#[component]
pub fn WatchDate(
    entry: i64,
    watch: Watch,
    when: Option<Moment>,
    onsaved: EventHandler<RatingsSummary>,
) -> Element {
    let mut saving = use_signal(|| false);
    let save = move |picked: When| {
        saving.set(true);
        spawn(async move {
            let write =
                move |api: Api| async move { api.set_watch_date(entry, watch, &picked).await };
            let done = change(entry, write).await;
            saving.set(false);
            match done {
                Ok(summary) => onsaved.call(summary),
                Err(error) => complain(&error, Some(consume_context::<Words>().tr(NOT_CHANGED))),
            }
        });
    };
    rsx! { DateLine { when, saving: saving(), onpick: save } }
}

/// The line itself. `compact` is a list's: the moment alone.
#[component]
pub fn DateLine(
    when: Option<Moment>,
    #[props(default)] compact: bool,
    /// A new date is on its way: the line is dim and deaf.
    saving: bool,
    onpick: EventHandler<When>,
) -> Element {
    let words = use_words();
    let mut open = use_signal(|| false);
    let text = match when {
        None => words.tr("Add the date you watched it").to_owned(),
        Some(when) if compact => moment_text(when, words),
        Some(when) => fill(
            words.tr("Watched {moment}"),
            &[("moment", &moment_text(when, words))],
        ),
    };
    rsx! {
        button { class: "watch-date", r#type: "button", title: words.tr("Change the date"), disabled: saving,
            onclick: move |_| open.set(true),
            span { {text} }
            Icon { symbol: Symbol::Edit, size: 16 }
        }
        if open() {
            PickMoment { when, onclose: move |()| open.set(false),
                onpick: move |picked| {
                    open.set(false);
                    onpick.call(picked);
                },
            }
        }
    }
}

/// What the two fields say.
#[derive(Debug, Clone, PartialEq, Eq)]
enum Picked {
    /// One of them is empty or impossible.
    Nothing,
    /// The moment it was already.
    Same,
    /// It hasn't come yet.
    Future,
    Moment(ZonedDateTime),
}

/// Reads "2026-01-05" and "21:40" on the clock of `start`.
fn read(day: &str, time: &str, (start, now): (&ZonedDateTime, &ZonedDateTime)) -> Picked {
    let (Ok(day), Ok(time)) = (day.parse::<Date>(), time.parse::<Time>()) else {
        return Picked::Nothing;
    };
    if day < FIRST_DAY {
        return Picked::Nothing;
    }
    if (day, time.hour(), time.minute()) == (start.date(), start.hour(), start.minute()) {
        return Picked::Same;
    }
    let local = day.at(time.hour(), time.minute(), 0, 0);
    match local.to_zoned_datetime(start.time_zone().clone()) {
        Ok(moment) if moment > *now => Picked::Future,
        Ok(moment) => Picked::Moment(moment),
        Err(_) => Picked::Nothing,
    }
}

/// Asks for a day and a time, starting from `when`, or from now for a watch without a date.
#[component]
fn PickMoment(when: Option<Moment>, onpick: EventHandler<When>, onclose: EventHandler) -> Element {
    let words = use_words();
    let start = use_hook(|| CopyValue::new(when.map_or_else(ZonedDateTime::now, Moment::local)));
    let mut day = use_signal(|| start.read().date().to_string());
    let mut time =
        use_signal(|| format!("{:02}:{:02}", start.read().hour(), start.read().minute()));
    let mut refused = use_signal(|| false);
    let now = move || jiff::Timestamp::now().to_zoned_datetime(start.read().time_zone().clone());
    let picked = move || read(&day.read(), &time.read(), (&start.read(), &now()));
    let save = move |_| {
        match picked() {
            Picked::Nothing => {} // the button is off
            // an undated watch had no moment yet, so the one it opened on counts
            Picked::Same if when.is_none() => onpick.call(When(start.read().clone())),
            Picked::Same => onclose.call(()),
            Picked::Future => refused.set(true),
            Picked::Moment(moment) => onpick.call(When(moment)),
        }
    };
    let named = words.tr("Change the date");
    rsx! {
        Dialog { title: named, onclose,
            actions: rsx! {
                button { class: "text", r#type: "button", onclick: move |_| onclose.call(()), {words.tr("Cancel")} }
                button { class: "text", r#type: "button", disabled: picked() == Picked::Nothing, onclick: save,
                    {words.tr("Save")}
                }
            },
            div { class: "watch-moment",
                input { r#type: "date", aria_label: named, min: "{FIRST_DAY}", max: "{now().date()}",
                    initial_value: "{day.peek()}",
                    oninput: move |event| {
                        day.set(event.value());
                        refused.set(false);
                    },
                }
                input { r#type: "time", aria_label: named, initial_value: "{time.peek()}",
                    oninput: move |event| {
                        time.set(event.value());
                        refused.set(false);
                    },
                }
            }
            if refused() {
                Problem { text: words.tr("That moment hasn't come yet") }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use jiff::ZonedDateTime;

    use super::{Picked, read};

    fn moment(text: &str) -> ZonedDateTime {
        text.parse().expect("a moment")
    }

    fn picked(day: &str, time: &str) -> Picked {
        let start = moment("2026-01-05T21:40:31+02:00[+02:00]");
        let now = moment("2026-01-07T10:00:00+02:00[+02:00]");
        read(day, time, (&start, &now))
    }

    #[test]
    fn a_new_moment_is_on_the_watch_s_own_clock() {
        let expected = moment("2026-01-06T08:05:00+02:00[+02:00]");
        assert_eq!(picked("2026-01-06", "08:05"), Picked::Moment(expected));
    }

    #[test]
    fn the_same_minute_is_no_change() {
        assert_eq!(picked("2026-01-05", "21:40"), Picked::Same);
    }

    #[test]
    fn a_moment_to_come_is_refused() {
        assert_eq!(picked("2026-01-07", "10:01"), Picked::Future);
    }

    #[test]
    fn an_empty_field_or_a_day_before_films_is_nothing() {
        for (day, time) in [("", "10:00"), ("2026-01-05", ""), ("1899-12-31", "10:00")] {
            assert_eq!(picked(day, time), Picked::Nothing, "{day} {time}");
        }
    }
}
