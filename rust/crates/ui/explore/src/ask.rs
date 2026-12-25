/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.490881
+ Revised: 	2026/12/25 02:50:28.490881
*/

//! What Explore asks the catalog for, and the filters it remembers for each account.

use renar_model_api::Kind;
use renar_model_i18n::Lang;
use renar_platform_settings::Settings;

const KIND: &str = "renar.explore.filter_media_type";
const FEED: &str = "renar.explore.filter_feed";
/// How the tab with every kind is saved.
const ALL: &str = "all";

/// What is listed when nothing is searched for.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum Feed {
    /// What people watch or read this week.
    #[default]
    Trending,
    /// What people have watched or read most.
    Popular,
}

impl Feed {
    /// Both, in the order the switch shows them.
    pub const ALL: [Self; 2] = [Self::Trending, Self::Popular];

    /// What it is saved as.
    pub const fn wire(self) -> &'static str {
        match self {
            Self::Trending => "trending",
            Self::Popular => "popular",
        }
    }

    /// Its name in English, a text to translate.
    pub const fn name(self) -> &'static str {
        match self {
            Self::Trending => "Trending",
            Self::Popular => "Popular",
        }
    }
}

/// The tab and the feed.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub struct Filters {
    /// Only this kind.
    pub kind: Option<Kind>,
    /// The list shown without a search.
    pub feed: Feed,
}

impl Filters {
    /// Those `reader` left on this device; what isn't there or isn't known is as at first.
    pub fn saved(settings: &Settings, reader: i64) -> Self {
        let [kind, feed] = [KIND, FEED].map(|key| settings.get::<String>(&of(key, reader)));
        let kind = kind.and_then(|saved| Kind::ALL.into_iter().find(|kind| kind.wire() == saved));
        let feed = feed.and_then(|saved| Feed::ALL.into_iter().find(|feed| feed.wire() == saved));
        Self {
            kind,
            feed: feed.unwrap_or_default(),
        }
    }

    /// Leaves them for the next time `reader` opens the app.
    pub fn save(self, settings: &Settings, reader: i64) {
        settings.set(&of(KIND, reader), &self.kind.map_or(ALL, Kind::wire));
        settings.set(&of(FEED, reader), &self.feed.wire());
    }
}

fn of(key: &str, reader: i64) -> String {
    format!("{key}.{reader}")
}

/// One question to the catalog.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Ask {
    /// The tab and the feed.
    pub filters: Filters,
    /// The titles to look for; empty lists the feed.
    pub search: String,
    /// The language of the titles.
    pub lang: Lang,
}

#[cfg(test)]
mod tests {
    use renar_model_api::Kind;
    use renar_platform_settings::Settings;

    use super::{Feed, Filters};

    #[test]
    fn each_reader_gets_their_own_filters_back() {
        let settings = Settings::default();
        let books = Filters {
            kind: Some(Kind::Book),
            feed: Feed::Popular,
        };
        books.save(&settings, 1);
        assert_eq!(Filters::saved(&settings, 1), books);
        assert_eq!(Filters::saved(&settings, 2), Filters::default());
        Filters::default().save(&settings, 1);
        assert_eq!(Filters::saved(&settings, 1), Filters::default());
    }

    #[test]
    fn a_saved_filter_nobody_knows_is_as_at_first() {
        let settings = Settings::default();
        settings.set("renar.explore.filter_media_type.1", &"radio");
        settings.set("renar.explore.filter_feed.1", &"newest");
        assert_eq!(Filters::saved(&settings, 1), Filters::default());
    }
}
