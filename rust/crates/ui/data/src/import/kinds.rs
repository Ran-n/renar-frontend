/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.049720
+ Revised: 	2026/12/25 02:50:28.049720
*/

//! What each kind of file goes through and leaves behind, by the server's words for them.

use renar_ui_shared::Symbol;

/// A stage: its icon and the server's name for it, which is also a text to translate.
pub type Stage = (Symbol, &'static str);
/// A line of the result: its icon, a text to translate, and the summary's field with the number.
pub type Count = (Symbol, &'static str, &'static str);
/// Something less than a success: the texts for many and for one, and the summary's field.
pub type Extra = (&'static str, Option<&'static str>, &'static str);

/// A kind of file.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Kind {
    /// The stages, in order.
    pub stages: &'static [Stage],
    /// What was brought in.
    pub counts: &'static [Count],
    /// What wasn't, or was there already.
    pub extras: &'static [Extra],
}

const RENAR: Kind = Kind {
    stages: &[
        (Symbol::Tune, "Restoring profile settings"),
        (Symbol::LibraryOutline, "Importing library"),
        (Symbol::Bullets, "Importing lists"),
        (Symbol::ReviewOutline, "Importing reviews"),
        (Symbol::Chat, "Importing comments"),
        (Symbol::People, "Restoring follows"),
        (Symbol::Image, "Restoring pictures"),
    ],
    counts: &[
        (
            Symbol::LibraryOutline,
            "Library entries added",
            "library_entries",
        ),
        (Symbol::PlayOutline, "Episodes recorded", "episodes"),
        (Symbol::Bullets, "Lists restored", "lists"),
        (Symbol::ReviewOutline, "Reviews restored", "reviews"),
        (Symbol::Chat, "Comments imported", "comments"),
        (Symbol::People, "Follows restored", "follows"),
        (Symbol::PersonOff, "Blocks restored", "blocks"),
        (Symbol::Image, "Pictures restored", "pictures"),
    ],
    extras: &[
        (
            "{n} entries already in your library",
            Some("1 entry already in your library"),
            "library_updated",
        ),
        (
            "{n} follows already in place",
            Some("1 follow already in place"),
            "follows_skipped",
        ),
        (
            "{n} comments couldn't be reattached",
            Some("1 comment couldn't be reattached"),
            "comments_skipped",
        ),
        (
            "{n} reviews couldn't be restored",
            Some("1 review couldn't be restored"),
            "reviews_skipped",
        ),
        (
            "{n} pictures couldn't be restored",
            Some("1 picture couldn't be restored"),
            "pictures_skipped",
        ),
    ],
};

const TV_TIME: Kind = Kind {
    stages: &[
        (Symbol::LibraryOutline, "Matching shows"),
        (Symbol::History, "Importing episode history"),
        (Symbol::FilmOutline, "Matching movies"),
        (Symbol::Chat, "Importing comments"),
        (Symbol::Rewatch, "Importing rewatches"),
    ],
    counts: &[
        (Symbol::LibraryOutline, "Shows matched", "shows"),
        (Symbol::PlayOutline, "Episodes recorded", "episodes"),
        (Symbol::FilmOutline, "Movies matched", "movies"),
        (Symbol::Chat, "Comments imported", "comments"),
        (Symbol::Rewatch, "Rewatches recorded", "rewatches"),
    ],
    extras: &[
        (
            "{n} updated with new data",
            Some("1 updated with new data"),
            "updated",
        ),
        ("{n} already in your library", None, "skipped"),
    ],
};

/// What is known of the kind the server calls `name`; nothing of one newer than this version.
pub fn kind(name: Option<&str>) -> Kind {
    match name {
        Some("renar") => RENAR,
        Some("tvtime") => TV_TIME,
        _ => Kind::default(),
    }
}
