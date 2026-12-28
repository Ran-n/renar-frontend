/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.690852
+ Revised: 	2026/12/28 05:51:20.067757
*/

//! What this device keeps of the Library for each account, under the Flet app's keys: the filters, and how many titles
//! it loads at a time.

use renar_model_api::{Kind, Status, User};
use renar_platform_api::LibraryFilter;
use renar_platform_settings::Settings;

const KIND: &str = "renar.library.filter_type";
const STATUS: &str = "renar.library.filter_status";
const FAVORITES: &str = "renar.library.filter_favorites";
const PAGE_SIZE: &str = "renar.library.page_size";

/// Titles asked for at a time, unless a premium reader picks another number.
pub const DEFAULT_PAGE_SIZE: usize = 60;
/// The numbers a premium reader can pick.
pub const PAGE_SIZES: [usize; 4] = [30, 60, 120, 240];

fn key(name: &str, user: Option<i64>) -> String {
    user.map_or_else(|| name.to_owned(), |user| format!("{name}.{user}"))
}

/// The filters `user` left. A search isn't kept.
pub fn filters(settings: &Settings, user: Option<i64>) -> LibraryFilter {
    let text = |name| settings.get::<String>(&key(name, user));
    let (kind, status) = (text(KIND), text(STATUS));
    LibraryFilter {
        kind: Kind::ALL
            .into_iter()
            .find(|known| Some(known.wire()) == kind.as_deref()),
        status: Status::FILTERS
            .into_iter()
            .find(|known| Some(known.wire()) == status.as_deref()),
        favorites: settings.get(&key(FAVORITES, user)).unwrap_or_default(),
        ..LibraryFilter::default()
    }
}

/// Keeps the filters of `user`.
pub fn save_filters(settings: &Settings, user: Option<i64>, filter: &LibraryFilter) {
    let (kind, status) = (filter.kind.map(Kind::wire), filter.status.map(Status::wire));
    settings.set(&key(KIND, user), &kind.unwrap_or_default());
    settings.set(&key(STATUS, user), &status.unwrap_or_default());
    settings.set(&key(FAVORITES, user), &filter.favorites);
}

/// How many titles to ask for at a time: what a premium reader picked, else [`DEFAULT_PAGE_SIZE`].
#[must_use]
pub fn page_size(settings: &Settings, user: Option<&User>) -> usize {
    let Some(user) = user.filter(|user| user.is_premium) else {
        return DEFAULT_PAGE_SIZE;
    };
    let picked = settings.get::<String>(&key(PAGE_SIZE, Some(user.id)));
    picked
        .and_then(|picked| picked.parse().ok())
        .filter(|size| PAGE_SIZES.contains(size))
        .unwrap_or(DEFAULT_PAGE_SIZE)
}

/// The most titles the server gives `user` at a time.
pub const fn most(user: Option<&User>) -> usize {
    match user {
        Some(user) if user.is_premium => PAGE_SIZES[3],
        _ => DEFAULT_PAGE_SIZE,
    }
}

/// Keeps how many titles `user` wants at a time.
pub fn save_page_size(settings: &Settings, user: i64, size: usize) {
    settings.set(&key(PAGE_SIZE, Some(user)), &size.to_string());
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Kind, Status, User};
    use renar_platform_api::LibraryFilter;
    use renar_platform_settings::Settings;

    use super::{filters, page_size, save_filters, save_page_size};

    #[test]
    fn each_account_finds_its_own_filters_without_the_search() {
        let settings = Settings::default();
        let left = LibraryFilter {
            kind: Some(Kind::Book),
            status: Some(Status::Paused),
            favorites: true,
            search: "meridian".into(),
            ..LibraryFilter::default()
        };
        save_filters(&settings, Some(1), &left);
        let found = filters(&settings, Some(1));
        let expected = LibraryFilter {
            search: String::new(),
            ..left
        };
        assert_eq!(found, expected);
        assert_eq!(filters(&settings, Some(2)), LibraryFilter::default());
        save_filters(&settings, Some(1), &LibraryFilter::default());
        assert_eq!(filters(&settings, Some(1)), LibraryFilter::default());
    }

    #[test]
    fn only_premium_picks_how_many_and_only_from_those_offered() {
        let settings = Settings::default();
        let user = |is_premium| User {
            id: 1,
            is_premium,
            ..User::default()
        };
        assert_eq!(page_size(&settings, Some(&user(true))), 60);
        save_page_size(&settings, 1, 240);
        assert_eq!(page_size(&settings, Some(&user(true))), 240);
        assert_eq!(page_size(&settings, Some(&user(false))), 60);
        assert_eq!(page_size(&settings, None), 60);
        save_page_size(&settings, 1, 7);
        assert_eq!(page_size(&settings, Some(&user(true))), 60);
    }
}
