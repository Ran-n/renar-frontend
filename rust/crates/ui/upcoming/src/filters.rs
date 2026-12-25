/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.306338
+ Revised: 	2026/12/25 02:50:47.306338
*/

//! The filters Upcoming remembers for each account.

use renar_model_api::{Kind, Status};
use renar_platform_api::UpcomingFilter;
use renar_platform_settings::Settings;

const KIND: &str = "renar.upcoming.filter_type";
const STATUS: &str = "renar.upcoming.filter_status";
/// How "All" is saved, to tell it from nothing saved yet.
const ALL: &str = "__all__";

/// The kinds that have a date to wait for.
pub const KINDS: [Option<Kind>; 3] = [None, Some(Kind::Film), Some(Kind::TvShow)];

/// What shows until the reader picks something else.
pub const AT_FIRST: UpcomingFilter = UpcomingFilter {
    status: Some(Status::Watching),
    kind: None,
};

/// The filters `reader` left on this device.
pub fn saved(settings: &Settings, reader: i64) -> UpcomingFilter {
    let [kind, status] = [KIND, STATUS].map(|key| settings.get::<String>(&of(key, reader)));
    if kind.is_none() && status.is_none() {
        return AT_FIRST;
    }
    let mut kinds = KINDS.into_iter().flatten();
    UpcomingFilter {
        kind: kind.and_then(|saved| kinds.find(|kind| kind.wire() == saved)),
        status: status.and_then(|saved| {
            Status::FILTERS
                .into_iter()
                .find(|status| status.wire() == saved)
        }),
    }
}

/// Leaves them for the next time `reader` opens the app.
pub fn save(filter: UpcomingFilter, settings: &Settings, reader: i64) {
    settings.set(&of(KIND, reader), &filter.kind.map_or(ALL, Kind::wire));
    settings.set(
        &of(STATUS, reader),
        &filter.status.map_or(ALL, Status::wire),
    );
}

fn of(key: &str, reader: i64) -> String {
    format!("{key}.{reader}")
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Kind, Status};
    use renar_platform_api::UpcomingFilter;
    use renar_platform_settings::Settings;

    use super::{AT_FIRST, save, saved};

    #[test]
    fn all_is_remembered_apart_from_nothing_saved() {
        let settings = Settings::default();
        assert_eq!(saved(&settings, 1), AT_FIRST);
        save(UpcomingFilter::default(), &settings, 1);
        assert_eq!(saved(&settings, 1), UpcomingFilter::default());
        assert_eq!(saved(&settings, 2), AT_FIRST);
    }

    #[test]
    fn a_filter_comes_back_and_a_kind_without_dates_doesn_t() {
        let settings = Settings::default();
        let films = UpcomingFilter {
            kind: Some(Kind::Film),
            status: Some(Status::WantToWatch),
        };
        save(films, &settings, 1);
        assert_eq!(saved(&settings, 1), films);
        settings.set("renar.upcoming.filter_type.1", &"book");
        assert_eq!(saved(&settings, 1).kind, None);
    }
}
