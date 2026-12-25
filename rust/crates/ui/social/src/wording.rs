/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.746736
+ Revised: 	2026/12/25 02:50:35.746736
*/

//! What the screens about people say.

use renar_model_api::{Entry, FeedEntry, Kind, PublicUser, Status};
use renar_model_i18n::{Lang, fill};

const SEPARATOR: &str = " · ";

/// What someone did: "wants to watch", "finished". A status the app doesn't know is said as it came.
pub fn verb<'a>(entry: &'a FeedEntry, lang: Lang) -> &'a str {
    let is_book = entry.media_type == Kind::Book.wire();
    match (entry.status.as_str(), is_book) {
        ("want_to_watch", false) => lang.tr("wants to watch"),
        ("want_to_watch", true) => lang.tr("wants to read"),
        ("watching", false) => lang.tr("is watching"),
        ("watching", true) => lang.tr("is reading"),
        ("paused", _) => lang.tr("paused"),
        ("completed", false) => lang.tr("finished"),
        ("completed", true) => lang.tr("finished reading"),
        ("dropped", _) => lang.tr("dropped"),
        (other, _) => other,
    }
}

/// The status of an entry in someone's library.
pub fn status_text(entry: &Entry, lang: Lang) -> &'static str {
    match (entry.status, entry.media_type) {
        (Status::WantToWatch, Kind::Book) => lang.tr("Want to read"),
        (Status::WantToWatch, _) => lang.tr("Planned"),
        (Status::Watching, Kind::Book) => lang.tr("Reading"),
        (Status::Watching, _) => lang.tr("In progress"),
        (Status::Paused, _) => lang.tr("Paused"),
        (Status::Completed, Kind::Book) => lang.tr("Read"),
        (Status::Completed, _) => lang.tr("Finished"),
        (Status::Dropped, _) => lang.tr("Dropped"),
    }
}

/// How far into a series someone is: "3/10 eps", or "3 eps" when nobody knows how many there are.
fn episodes(watched: i32, total: Option<i32>, lang: Lang) -> Option<String> {
    let text = match (watched, total.unwrap_or_default()) {
        (0, _) => return None,
        (1, 0) => lang.tr("1 ep"),
        (_, 0) => lang.tr("{eps} eps"),
        (_, 1) => lang.tr("{eps}/1 ep"),
        _ => lang.tr("{eps}/{total} eps"),
    };
    let total = total.unwrap_or_default().to_string();
    let values = [("eps", watched.to_string()), ("total", total)];
    let values = values
        .each_ref()
        .map(|(name, value)| (*name, value.as_str()));
    Some(fill(text, &values))
}

/// How far someone is, for the feed; empty when there is nothing to say.
pub fn progress(entry: &FeedEntry, lang: Lang) -> String {
    let is = |kind: Kind| entry.media_type == kind.wire();
    let progress = if is(Kind::TvShow) {
        episodes(entry.episodes_watched, entry.total_episodes, lang)
    } else if is(Kind::Book) && entry.pages_read != 0 {
        let page = entry.pages_read.to_string();
        Some(fill(lang.tr("Page {n}"), &[("n", &page)]))
    } else {
        None
    };
    progress.unwrap_or_default()
}

/// The line under a title in someone's library: its status, its year, and how far they are.
pub fn saved_line(entry: &Entry, lang: Lang) -> String {
    let year = entry.year.filter(|year| *year != 0);
    let watched = match entry.media_type {
        Kind::TvShow => episodes(entry.episodes_watched, entry.total_episodes, lang),
        Kind::Film | Kind::Book => None,
    };
    let status = Some(status_text(entry, lang).to_owned());
    let parts = [status, year.map(|year| year.to_string()), watched];
    let parts: Vec<_> = parts.into_iter().flatten().collect();
    parts.join(SEPARATOR)
}

fn counted(count: i32, one: &str, many: &str) -> String {
    if count == 1 {
        one.to_owned()
    } else {
        fill(many, &[("n", &count.to_string())])
    }
}

fn saved(user: &PublicUser, lang: Lang) -> String {
    counted(user.items, lang.tr("1 saved"), lang.tr("{n} saved"))
}

fn followers(user: &PublicUser, lang: Lang) -> String {
    let (one, many) = (lang.tr("1 follower"), lang.tr("{n} followers"));
    counted(user.followers, one, many)
}

/// The numbers under a name in a list of people.
pub fn row_counts(user: &PublicUser, lang: Lang) -> String {
    [saved(user, lang), followers(user, lang)].join(SEPARATOR)
}

/// The numbers at the top of a profile.
pub fn profile_counts(user: &PublicUser, lang: Lang) -> String {
    let (one, many) = (lang.tr("1 following"), lang.tr("{n} following"));
    let following = counted(user.following, one, many);
    [followers(user, lang), following, saved(user, lang)].join(SEPARATOR)
}

#[cfg(test)]
mod tests {
    use renar_model_api::{FeedEntry, PublicUser};
    use renar_model_i18n::Lang;

    use super::{profile_counts, progress, row_counts, verb};

    fn entry(kind: &str, status: &str) -> FeedEntry {
        FeedEntry {
            media_type: kind.into(),
            status: status.into(),
            ..FeedEntry::default()
        }
    }

    #[test]
    fn a_book_is_read_and_the_rest_are_watched() {
        let said = |kind, status| verb(&entry(kind, status), Lang::English).to_owned();
        assert_eq!(said("book", "watching"), "is reading");
        assert_eq!(said("film", "watching"), "is watching");
        assert_eq!(said("book", "completed"), "finished reading");
        assert_eq!(said("tv_show", "completed"), "finished");
        assert_eq!(said("tv_show", "archived"), "archived");
    }

    #[test]
    fn progress_counts_episodes_and_pages() {
        let watched = |episodes_watched, total_episodes| {
            let entry = FeedEntry {
                episodes_watched,
                total_episodes,
                ..entry("tv_show", "watching")
            };
            progress(&entry, Lang::English)
        };
        assert_eq!(watched(0, Some(10)), "");
        assert_eq!(watched(1, None), "1 ep");
        assert_eq!(watched(3, None), "3 eps");
        assert_eq!(watched(1, Some(1)), "1/1 ep");
        assert_eq!(watched(3, Some(10)), "3/10 eps");
        let book = FeedEntry {
            pages_read: 120,
            ..entry("book", "watching")
        };
        assert_eq!(progress(&book, Lang::English), "Page 120");
    }

    #[test]
    fn each_count_agrees_with_its_own_number() {
        let user = PublicUser {
            items: 1,
            followers: 3,
            following: 1,
            ..PublicUser::default()
        };
        let lang = Lang::English;
        assert_eq!(row_counts(&user, lang), "1 saved · 3 followers");
        assert_eq!(
            profile_counts(&user, lang),
            "3 followers · 1 following · 1 saved"
        );
    }
}
