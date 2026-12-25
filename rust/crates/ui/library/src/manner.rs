/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.775684
+ Revised: 	2026/12/25 10:20:09.646149
*/

//! How this reader's shelf is drawn: which of a title's names it shows, how it writes episodes, and the colour of each
//! status.

use std::collections::BTreeMap;

use dioxus::prelude::*;
use renar_model_api::{Entry, Status, User};
use renar_model_theme::Hex;
use renar_ui_shared::{Account, Theme};

use crate::label::EpisodeStyle;

/// The colour of a status's bar.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Paint {
    /// The colour, as CSS.
    pub colour: String,
    /// It could vanish into the surface, so it needs a line around it.
    pub is_faint: bool,
}

/// The reader's own ways. Premium ones count only while premium lasts.
#[derive(Debug, Clone, PartialEq, Default)]
pub struct Manner {
    originals: bool,
    /// How an episode is written.
    pub style: EpisodeStyle,
    paints: BTreeMap<Status, Paint>,
}

const fn accent(status: Status) -> &'static str {
    match status {
        Status::WantToWatch => "accent_blue",
        Status::Watching => "accent_yellow",
        Status::Paused => "accent_gray",
        Status::Completed => "accent_green",
        Status::Dropped => "accent_red",
    }
}

impl Manner {
    fn new(user: Option<&User>, theme: &Theme) -> Self {
        let premium = user.filter(|user| user.is_premium);
        let look = theme.look();
        let own = premium.and_then(|user| user.status_colors.as_ref());
        let paints = Status::FILTERS.map(|status| {
            let own: Option<Hex> = own
                .and_then(|colours| colours.get(status.wire()))
                .and_then(|colour| colour.parse().ok());
            let colour = own.unwrap_or_else(|| look.get(accent(status)));
            let paint = Paint {
                colour: colour.to_string(),
                is_faint: is_faint(colour.0),
            };
            (status, paint)
        });
        Self {
            originals: user.is_some_and(|user| user.show_original_titles),
            style: premium
                .map(|user| EpisodeStyle::named(&user.episode_label_style))
                .unwrap_or_default(),
            paints: paints.into(),
        }
    }

    /// The name `entry` is shown under.
    pub fn name(&self, entry: &Entry) -> String {
        let original = entry.original_title.as_ref().filter(|_| self.originals);
        let names = [original, Some(&entry.display_title)];
        let shown = names.into_iter().flatten().find(|name| !name.is_empty());
        shown.unwrap_or(&entry.title).clone()
    }

    /// The colour of `status`.
    pub fn paint(&self, status: Status) -> Option<&Paint> {
        self.paints.get(&status)
    }
}

/// Whether a colour is nearly grey, black or white, by its saturation and lightness.
fn is_faint(rgb: [u8; 3]) -> bool {
    let [r, g, b] = rgb.map(|part| f64::from(part) / 255.0);
    let (most, least) = (r.max(g).max(b), r.min(g).min(b));
    let lightness = f64::midpoint(most, least);
    let room = if lightness <= 0.5 {
        most + least
    } else {
        2.0 - most - least
    };
    let saturation = if most > least {
        (most - least) / room
    } else {
        0.0
    };
    saturation < 0.15 || !(0.15..=0.9).contains(&lightness)
}

/// Gives the components under this one the reader's [`Manner`], worked out again only when the account or the theme
/// changes.
pub fn use_manner_provider() {
    let account = use_context::<Account>();
    let theme = use_context::<Signal<Theme>>();
    let manner = use_memo(move || Manner::new(account.user().as_ref(), &theme.read()));
    use_context_provider(|| manner);
}

/// The reader's [`Manner`].
pub fn use_manner() -> Memo<Manner> {
    use_context::<Memo<Manner>>()
}

#[cfg(test)]
mod tests {
    use std::collections::BTreeMap;

    use renar_model_api::{Entry, Status, User};
    use renar_model_theme::BuiltIn;
    use renar_ui_shared::Theme;

    use super::{Manner, is_faint};
    use crate::label::EpisodeStyle;
    use crate::rows::samples::entry;

    fn theme() -> Theme {
        Theme::BuiltIn(BuiltIn::default_one())
    }

    /// A reader who chose premium ways without being premium.
    fn user() -> User {
        User {
            episode_label_style: "verbose".into(),
            status_colors: Some(BTreeMap::from([
                ("watching".into(), "#123456".into()),
                ("paused".into(), "not a colour".into()),
            ])),
            ..User::default()
        }
    }

    fn premium() -> User {
        User {
            is_premium: true,
            ..user()
        }
    }

    fn colour(manner: &Manner, status: Status) -> String {
        let paint = manner.paint(status).expect("every status has one");
        paint.colour.clone()
    }

    #[test]
    fn premium_ways_count_only_while_premium_lasts() {
        let (free, premium) = (
            Manner::new(Some(&user()), &theme()),
            Manner::new(Some(&premium()), &theme()),
        );
        assert_eq!(colour(&premium, Status::Watching), "#123456");
        assert_eq!(premium.style, EpisodeStyle::Verbose);
        assert_ne!(colour(&free, Status::Watching), "#123456");
        assert_eq!(free.style, EpisodeStyle::Cross);
        let paused = colour(&premium, Status::Paused);
        assert_eq!(paused, colour(&free, Status::Paused), "a damaged one");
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
        let asked = Manner::new(Some(&asked), &theme());
        assert_eq!(asked.name(&title), "Meridiano de inverno");
        assert_eq!(asked.name(&entry(1)), "Winter Meridian");
        let usual = Manner::new(None, &theme());
        assert_eq!(usual.name(&title), "Winter Meridian");
    }

    #[test]
    fn greys_and_extremes_are_faint_and_colours_are_not() {
        for faint in [[128, 128, 128], [255, 255, 255], [0, 0, 0], [20, 0, 0]] {
            assert!(is_faint(faint), "{faint:?}");
        }
        for clear in [[204, 36, 29], [69, 133, 136]] {
            assert!(!is_faint(clear), "{clear:?}");
        }
    }
}
