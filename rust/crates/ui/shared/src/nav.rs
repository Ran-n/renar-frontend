/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 01:41:24.468932
+ Revised: 	2026/12/25 01:41:27.751231
*/

//! Which screen is open and the ones kept under it. Screens ask to go somewhere; the workspace draws them.
//!
//! A screen stays built while it can be returned to, hidden under the open one: a long library keeps its place, and
//! going back shows it at once instead of building thousands of posters again.

use dioxus::prelude::*;
use renar_model_api::Entry;

/// A place in the app.
#[derive(Debug, Clone, PartialEq)]
pub enum Screen {
    /// Waiting for the saved session's answer.
    Starting,
    /// Signing in.
    SignIn,
    /// The library.
    Library,
    /// A tab that isn't ported yet, by its name.
    Missing(&'static str),
    /// A title's page, opened from the library entry it is about.
    Title(Box<Entry>),
}

/// Where a screen sits.
#[derive(PartialEq)]
enum Place {
    /// One of the tab bar's.
    Tab,
    /// On top of the screen that opened it.
    Over,
    /// On its own: nothing of what was open is kept.
    Alone,
}

impl Screen {
    const fn place(&self) -> Place {
        match self {
            Self::Library | Self::Missing(_) => Place::Tab,
            Self::Title(_) => Place::Over,
            Self::Starting | Self::SignIn => Place::Alone,
        }
    }

    /// Tells the screen apart among the ones built.
    fn key(&self, depth: usize) -> String {
        match self {
            Self::Starting => "starting".into(),
            Self::SignIn => "sign-in".into(),
            Self::Library => "library".into(),
            Self::Missing(name) => format!("tab-{name}"),
            Self::Title(entry) => format!("{depth}-title-{}", entry.id),
        }
    }
}

/// A screen that is built, and whether it is the open one.
#[derive(Debug, Clone, PartialEq)]
pub struct Layer {
    /// Tells it apart from the others.
    pub key: String,
    /// What it shows.
    pub screen: Screen,
    /// Whether it is the open one; the others are hidden.
    pub open: bool,
}

/// The tabs opened so far, and the screens on top of the open one.
#[derive(Debug, Clone, PartialEq)]
pub struct Trail {
    /// Never empty. A screen that stands alone is here by itself.
    tabs: Vec<Screen>,
    /// The open one of `tabs`.
    tab: usize,
    over: Vec<Screen>,
}

impl Trail {
    /// A trail with only `open` on it.
    #[must_use]
    pub fn new(open: Screen) -> Self {
        Self {
            tabs: vec![open],
            tab: 0,
            over: Vec::new(),
        }
    }

    fn go(&mut self, screen: Screen) {
        match screen.place() {
            Place::Over => self.over.push(screen),
            Place::Alone => *self = Self::new(screen),
            Place::Tab if self.tabs[self.tab].place() == Place::Alone => *self = Self::new(screen),
            Place::Tab => {
                self.over.clear();
                self.tab = self
                    .tabs
                    .iter()
                    .position(|tab| *tab == screen)
                    .unwrap_or_else(|| {
                        self.tabs.push(screen);
                        self.tabs.len() - 1
                    });
            }
        }
    }

    fn back(&mut self) {
        self.over.pop();
    }

    fn layers(&self) -> Vec<Layer> {
        let tabs = self.tabs.iter().enumerate();
        let tabs = tabs.map(|(at, screen)| (0, screen, at == self.tab && self.over.is_empty()));
        let over = self.over.iter().enumerate();
        let over = over.map(|(at, screen)| (at + 1, screen, at + 1 == self.over.len()));
        tabs.chain(over)
            .map(|(depth, screen, open)| Layer {
                key: screen.key(depth),
                screen: screen.clone(),
                open,
            })
            .collect()
    }
}

/// The trail, shared through the context.
#[derive(Clone, Copy, PartialEq)]
pub struct Nav(Signal<Trail>);

impl Nav {
    /// Navigation over `trail`.
    #[must_use]
    pub const fn new(trail: Signal<Trail>) -> Self {
        Self(trail)
    }

    /// Opens `screen`.
    pub fn go(mut self, screen: Screen) {
        self.0.write().go(screen);
    }

    /// Returns to the screen under the open one; with none under it, nothing happens.
    pub fn back(mut self) {
        self.0.write().back();
    }

    /// Whether back has a screen to return to; the caller is redrawn when it changes.
    #[must_use]
    pub fn can_go_back(self) -> bool {
        !self.0.read().over.is_empty()
    }

    /// Whether nobody is signed in; the caller is redrawn when it changes.
    #[must_use]
    pub fn is_signed_out(self) -> bool {
        let trail = self.0.read();
        trail.tabs[trail.tab] == Screen::SignIn
    }

    /// Every screen that is built, the lowest first; the caller is redrawn when they change.
    #[must_use]
    pub fn layers(self) -> Vec<Layer> {
        self.0.read().layers()
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Entry;

    use super::{Screen, Trail};

    const STATS: Screen = Screen::Missing("Stats");

    fn title(id: i64) -> Screen {
        let entry: Entry = serde_json::from_value(serde_json::json!({
            "id": id, "title_id": id, "media_type": "film", "title": "Winter Meridian",
            "display_title": "Winter Meridian", "status": "watching", "episodes_watched": 0, "is_favorite": false,
            "created_at": "2026-12-24T20:00:00Z", "updated_at": "2026-12-24T20:00:00Z"
        }))
        .expect("a library entry");
        Screen::Title(Box::new(entry))
    }

    fn after(screens: impl IntoIterator<Item = Screen>) -> Trail {
        let mut trail = Trail::new(Screen::Library);
        screens.into_iter().for_each(|screen| trail.go(screen));
        trail
    }

    /// The one open screen, and every screen that is built.
    fn drawn(trail: &Trail) -> (Screen, Vec<Screen>) {
        let layers = trail.layers();
        let open: Vec<_> = layers.iter().filter(|layer| layer.open).collect();
        assert_eq!(open.len(), 1, "one screen is open: {layers:?}");
        let open = open[0].screen.clone();
        (open, layers.into_iter().map(|layer| layer.screen).collect())
    }

    #[test]
    fn back_returns_through_every_title_to_the_tab() {
        let mut trail = after([title(1), title(2)]);
        assert_eq!(
            drawn(&trail),
            (title(2), vec![Screen::Library, title(1), title(2)])
        );
        trail.back();
        assert_eq!(drawn(&trail), (title(1), vec![Screen::Library, title(1)]));
        trail.back();
        trail.back();
        assert_eq!(trail, Trail::new(Screen::Library), "nothing under a tab");
    }

    #[test]
    fn a_tab_left_stays_built_and_is_never_built_twice() {
        let trail = after([title(1), STATS]);
        assert_eq!(drawn(&trail), (STATS, vec![Screen::Library, STATS]));
        let trail = after([STATS, Screen::Library]);
        assert_eq!(
            drawn(&trail),
            (Screen::Library, vec![Screen::Library, STATS])
        );
    }

    #[test]
    fn signing_out_and_in_keeps_nothing() {
        let mut trail = after([STATS, title(1), Screen::SignIn]);
        assert_eq!(trail, Trail::new(Screen::SignIn));
        trail.go(Screen::Library);
        assert_eq!(trail, Trail::new(Screen::Library));
    }

    #[test]
    fn the_same_title_twice_has_two_keys() {
        let layers = after([title(1), title(1)]).layers();
        assert_ne!(layers[1].key, layers[2].key);
    }
}
