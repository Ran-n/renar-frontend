/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.364171
+ Revised: 	2026/12/29 16:29:19.751073
*/

//! What a release date means today: what is out, what is still to come.

use jiff::civil::Date;
use renar_model_i18n::Lang;

use super::dates::day_text;

/// Whether `air_date` hasn't come yet, so nobody can have watched it. One not announced doesn't count.
#[must_use]
pub fn is_future(air_date: Option<&str>, today: Date) -> bool {
    let day = air_date.and_then(|text| text.parse::<Date>().ok());
    day.is_some_and(|day| day > today)
}

/// "Leaked · 08 Jan 2027": the mark of an episode that got out before its official day, `air_date`; `None` from that day
/// on.
#[must_use]
pub fn leaked_text(air_date: Option<Date>, today: Date, lang: Lang) -> Option<String> {
    let leaked = lang.tr("Leaked");
    match air_date {
        Some(day) if day <= today => None,
        Some(day) => Some(format!("{leaked} · {}", day_text(day, lang))),
        None => Some(leaked.to_owned()),
    }
}

/// How much of a season or an episode is out.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Airs {
    /// Nothing yet.
    Unaired,
    /// Some of a season.
    Airing,
    /// All of it.
    Aired,
}

impl Airs {
    /// Its name in English, a text to translate.
    #[must_use]
    pub const fn label(self) -> &'static str {
        match self {
            Self::Unaired => "Unaired",
            Self::Airing => "Airing",
            Self::Aired => "Aired",
        }
    }

    /// Of an episode; `None` without a date to tell by.
    #[must_use]
    pub fn of_episode(air_date: Option<&str>, today: Date) -> Option<Self> {
        let day = air_date?.parse::<Date>().ok()?;
        Some(if day <= today {
            Self::Aired
        } else {
            Self::Unaired
        })
    }
}

/// A season's own run: from its first episode to its last, and where that is today. The show's status says something
/// else: one between two seasons "goes on" with this season long out.
#[must_use]
pub fn season_run<'a>(
    air_dates: impl Iterator<Item = &'a str>,
    today: Date,
    lang: Lang,
) -> Option<(String, Airs)> {
    let mut days: Vec<Date> = air_dates.filter_map(|day| day.parse().ok()).collect();
    days.sort_unstable();
    let (&first, &last) = (days.first()?, days.last()?);
    let airs = if first > today {
        Airs::Unaired
    } else if last <= today {
        Airs::Aired
    } else {
        Airs::Airing
    };
    let from = day_text(first, lang);
    let run = if first == last {
        from
    } else {
        format!("{from} \u{2013} {}", day_text(last, lang))
    };
    Some((run, airs))
}

/// The day a title comes out, for its "Upcoming" mark; `None` once it is out.
#[must_use]
pub fn upcoming_day(release: Option<Date>, today: Date, lang: Lang) -> Option<String> {
    let day = release.filter(|&day| day > today)?;
    Some(day_text(day, lang))
}

#[cfg(test)]
mod tests {
    use jiff::civil::date;

    use super::*;

    const EN: Lang = Lang::English;

    #[test]
    fn a_season_is_out_when_its_last_episode_is() {
        let days = ["2026-01-08", "2026-01-01"];
        let run = |today| season_run(days.into_iter(), today, EN).expect("a run");
        assert_eq!(run(date(2025, 12, 31)).1, Airs::Unaired);
        assert_eq!(run(date(2026, 1, 1)).1, Airs::Airing);
        let (text, airs) = run(date(2026, 1, 8));
        assert_eq!(airs, Airs::Aired);
        assert_eq!(text, "01 Jan 2026 \u{2013} 08 Jan 2026");
        assert_eq!(season_run([].into_iter(), date(2026, 1, 1), EN), None);
    }

    #[test]
    fn a_leak_is_marked_with_its_official_day_until_it_comes() {
        let said = |day| leaked_text(day, date(2026, 1, 1), EN);
        let tomorrow = said(Some(date(2026, 1, 2)));
        assert_eq!(tomorrow.as_deref(), Some("Leaked · 02 Jan 2026"));
        assert_eq!(said(Some(date(2026, 1, 1))), None);
        assert_eq!(said(None).as_deref(), Some("Leaked"));
    }

    #[test]
    fn an_episode_out_today_is_out_and_an_unannounced_one_isnt_future() {
        let today = date(2026, 1, 1);
        assert!(!is_future(Some("2026-01-01"), today));
        assert!(is_future(Some("2026-01-02"), today));
        assert!(!is_future(None, today) && !is_future(Some(""), today));
        assert_eq!(
            Airs::of_episode(Some("2026-01-01"), today),
            Some(Airs::Aired)
        );
        assert_eq!(Airs::of_episode(None, today), None);
        assert_eq!(upcoming_day(Some(today), today, EN), None);
        let tomorrow = upcoming_day(Some(date(2026, 1, 2)), today, EN);
        assert_eq!(tomorrow.as_deref(), Some("02 Jan 2026"));
    }
}
