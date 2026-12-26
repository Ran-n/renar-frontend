/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.775684
+ Revised: 	2026/12/26 19:40:37.743475
*/

//! How this reader's shelf is drawn: which of a title's names it shows, and how it writes episodes.

use dioxus::prelude::*;
use renar_model_api::{Entry, User};
use renar_ui_shared::Account;

use crate::label::EpisodeStyle;

/// The reader's own ways. Premium ones count only while premium lasts.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Manner {
    originals: bool,
    /// How an episode is written.
    pub style: EpisodeStyle,
}

impl Manner {
    fn new(user: Option<&User>) -> Self {
        let premium = user.filter(|user| user.is_premium);
        Self {
            originals: user.is_some_and(|user| user.show_original_titles),
            style: premium
                .map(|user| EpisodeStyle::named(&user.episode_label_style))
                .unwrap_or_default(),
        }
    }

    /// The name `entry` is shown under.
    pub fn name(&self, entry: &Entry) -> String {
        let original = entry.original_title.as_ref().filter(|_| self.originals);
        let names = [original, Some(&entry.display_title)];
        let shown = names.into_iter().flatten().find(|name| !name.is_empty());
        shown.unwrap_or(&entry.title).clone()
    }
}

/// Gives the components under this one the reader's [`Manner`], worked out again only when the account changes.
pub fn use_manner_provider() {
    let account = use_context::<Account>();
    let manner = use_memo(move || Manner::new(account.user().as_ref()));
    use_context_provider(|| manner);
}

/// The reader's [`Manner`].
pub fn use_manner() -> Memo<Manner> {
    use_context::<Memo<Manner>>()
}

#[cfg(test)]
mod tests {
    use renar_model_api::{Entry, User};

    use super::Manner;
    use crate::label::EpisodeStyle;
    use crate::rows::samples::entry;

    #[test]
    fn premium_ways_count_only_while_premium_lasts() {
        let style = |is_premium| {
            let user = User {
                episode_label_style: "verbose".into(),
                is_premium,
                ..User::default()
            };
            Manner::new(Some(&user)).style
        };
        assert_eq!(style(true), EpisodeStyle::Verbose);
        assert_eq!(style(false), EpisodeStyle::Cross);
    }

    #[test]
    fn the_original_name_shows_only_when_asked_for_and_known() {
        let title = Entry {
            original_title: Some("Meridiano de inverno".into()),
            ..entry(1)
        };
        let asked = User {
            show_original_titles: true,
            ..User::default()
        };
        let asked = Manner::new(Some(&asked));
        assert_eq!(asked.name(&title), "Meridiano de inverno");
        assert_eq!(asked.name(&entry(1)), "Winter Meridian");
        let usual = Manner::new(None);
        assert_eq!(usual.name(&title), "Winter Meridian");
    }
}
