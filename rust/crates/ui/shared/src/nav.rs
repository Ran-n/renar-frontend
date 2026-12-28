/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 01:41:24.468932
+ Revised: 	2026/12/28 05:51:21.729023
*/

//! Which screen is open and the ones kept under it. Screens ask to go somewhere; the workspace draws them.
//!
//! A screen stays built while it can be returned to, hidden under the open one: a long library keeps its place, and
//! going back shows it at once instead of building thousands of posters again.

use dioxus::prelude::*;
use renar_model_api::{Entry, Kind};
use renar_platform_api::Challenge;
use renar_platform_settings::Settings;

use crate::{Confirming, Theme};

/// A title to open: what the screen that opens it already knows, shown while the rest loads.
#[derive(Debug, Clone, PartialEq)]
pub struct Opening {
    /// What it is.
    pub kind: Kind,
    /// Its id in the catalog, when it has one.
    pub title_id: Option<i64>,
    /// Its name.
    pub name: String,
    /// Its poster's address.
    pub poster: Option<String>,
    /// The reader's own entry, when it is in their library.
    pub entry: Option<Box<Entry>>,
    /// The edition it was found by, when it is a book somebody looked up by its ISBN.
    pub isbn: Option<String>,
}

impl From<Entry> for Opening {
    fn from(entry: Entry) -> Self {
        Self {
            kind: entry.media_type,
            title_id: entry.title_id,
            name: entry.display_title.clone(),
            poster: entry.poster_url.clone(),
            entry: Some(Box::new(entry)),
            isbn: None,
        }
    }
}

/// A place in the app.
#[derive(Debug, Clone, PartialEq)]
#[expect(missing_docs, reason = "each name says which screen it is")]
pub enum Screen {
    /// Waiting for the saved session's answer.
    Starting,
    SignIn,
    SignUp,
    ConfirmEmail(Box<Confirming>),
    /// The authenticator's part of signing in.
    Authenticator(Challenge),
    Welcome,
    Home,
    Library,
    Explore,
    Upcoming,
    Stats,
    Profile,
    Title(Box<Opening>),
    /// One episode of a series.
    Episode {
        title: Box<Opening>,
        season: i32,
        episode: i32,
    },
    /// The grades of every episode of a series.
    Grades(Box<Opening>),
    Lists,
    List(i64),
    Social,
    /// A reader's page, by username.
    User(String),
    Notifications,
    Ranking,
    StatsActivity,
    StreakCalendar,
    StatsShows,
    StatsRatings,
    StatsGenres,
    Diary,
    EditProfile,
    Security,
    Premium,
    HomeProgressStyle,
    EpisodeLabelStyle,
    AppearanceColors,
    CustomThemes,
    /// The builder, on a new theme or on the one with this id.
    ThemeBuilder(Option<i64>),
    Import,
    Export,
    About,
    Legal,
    License,
    Licenses,
    Blocked,
    /// Every badge of the reader with this id, or of the signed-in one.
    Badges(Option<i64>),
    /// What one badge means, by its key.
    Badge(String),
    /// The card that celebrates new badges.
    BadgeCard,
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
            Self::Home
            | Self::Library
            | Self::Explore
            | Self::Upcoming
            | Self::Stats
            | Self::Profile => Place::Tab,
            Self::Starting | Self::SignIn | Self::Welcome => Place::Alone,
            _ => Place::Over,
        }
    }

    /// The name it has in [`Screen`], for a test that looks which one is open.
    #[must_use]
    pub fn name(&self) -> String {
        let whole = format!("{self:?}");
        let end = whole.find(|letter: char| !letter.is_alphanumeric());
        whole[..end.unwrap_or(whole.len())].to_owned()
    }

    /// The name on the bar of the tab it is, if it is one of the bar's.
    #[must_use]
    pub const fn tab(&self) -> Option<&'static str> {
        match self {
            Self::Library => Some("Library"),
            Self::Explore => Some("Explore"),
            Self::Upcoming => Some("Upcoming"),
            Self::Stats => Some("Stats"),
            Self::Profile => Some("Profile"),
            _ => None,
        }
    }

    /// The tab with `name` on the bar.
    #[must_use]
    pub fn of_tab(name: &str) -> Self {
        let tabs = [Self::Explore, Self::Upcoming, Self::Stats, Self::Profile];
        let mut tabs = tabs.into_iter();
        tabs.find(|tab| tab.tab() == Some(name))
            .unwrap_or(Self::Library)
    }
}

/// A screen that is built, and whether it is the open one.
#[derive(Debug, Clone, PartialEq)]
pub struct Layer {
    /// Tells it apart from the others.
    pub key: u64,
    /// What it shows.
    pub screen: Screen,
    /// Whether it is the open one; the others are hidden.
    pub open: bool,
}

/// Which screen something is drawn in, by its [`Layer::key`]: in the context of everything a screen draws, and of nothing
/// drawn over them all.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct Within(pub u64);

/// A screen with its own number, which nothing built before or after it has.
type Built = (u64, Screen);

/// The tabs opened so far, and the screens on top of the open one.
#[derive(Debug, Clone, PartialEq)]
pub struct Trail {
    /// Never empty. A screen that stands alone is here by itself.
    tabs: Vec<Built>,
    /// The open one of `tabs`.
    tab: usize,
    over: Vec<Built>,
    /// The next screen's number.
    next: u64,
}

impl Trail {
    /// A trail with only `open` on it.
    #[must_use]
    pub fn new(open: Screen) -> Self {
        Self {
            tabs: vec![(0, open)],
            tab: 0,
            over: Vec::new(),
            next: 1,
        }
    }

    fn go(&mut self, screen: Screen) {
        let alone = self.tabs[self.tab].1.place() == Place::Alone;
        match screen.place() {
            Place::Over => {
                let built = self.number(screen);
                self.over.push(built);
            }
            Place::Tab if !alone => self.open_tab(screen),
            Place::Alone | Place::Tab => {
                self.over.clear();
                self.tab = 0;
                self.tabs = vec![self.number(screen)];
            }
        }
    }

    fn open_tab(&mut self, screen: Screen) {
        self.over.clear();
        let built = self.tabs.iter().position(|(_, tab)| *tab == screen);
        self.tab = built.unwrap_or_else(|| {
            let built = self.number(screen);
            self.tabs.push(built);
            self.tabs.len() - 1
        });
    }

    const fn number(&mut self, screen: Screen) -> Built {
        self.next += 1;
        (self.next - 1, screen)
    }

    fn open(&self) -> &Screen {
        &self.tabs[self.tab].1
    }

    fn back(&mut self) {
        self.over.pop();
    }

    fn is_inside(&self) -> bool {
        self.open().place() != Place::Alone
    }

    fn shows_title(&self, id: i64) -> bool {
        let shown = self.over.last().map(|(_, screen)| screen);
        matches!(shown, Some(Screen::Title(title)) if title.title_id == Some(id))
    }

    /// The number of the screen that is seen.
    fn top(&self) -> u64 {
        self.over.last().unwrap_or(&self.tabs[self.tab]).0
    }

    fn has(&self, screen: &Screen) -> bool {
        let mut built = self.tabs.iter().chain(&self.over);
        built.any(|(_, other)| other == screen)
    }

    fn is_open(&self, screen: &Screen) -> bool {
        let (_, open) = self.over.last().unwrap_or(&self.tabs[self.tab]);
        open == screen
    }

    fn layers(&self) -> Vec<Layer> {
        let tabs = self.tabs.iter().enumerate();
        let tabs = tabs.map(|(at, built)| (built, at == self.tab && self.over.is_empty()));
        let over = self.over.iter().enumerate();
        let over = over.map(|(at, built)| (built, at + 1 == self.over.len()));
        tabs.chain(over)
            .map(|((number, screen), open)| Layer {
                key: *number,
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

    /// Opens `screen` in place of the open one, so back doesn't return to it. One of the tabs stays where it is.
    pub fn replace(mut self, screen: Screen) {
        let mut trail = self.0.write();
        trail.back();
        trail.go(screen);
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
        *trail.open() == Screen::SignIn
    }

    /// Whether somebody is signed in and past the welcome, so a title can open over what is there; the caller is redrawn
    /// when it changes.
    #[must_use]
    pub fn is_inside(self) -> bool {
        self.0.read().is_inside()
    }

    /// Whether the open screen is the page of the title `id`. The caller isn't redrawn when another opens.
    #[must_use]
    pub fn shows_title(self, id: i64) -> bool {
        self.0.peek().shows_title(id)
    }

    /// Whether `screen` is built, open or under another. The caller isn't redrawn when that changes.
    #[must_use]
    pub fn has(self, screen: &Screen) -> bool {
        self.0.peek().has(screen)
    }

    /// Whether `screen` is what the reader sees now. It redraws nobody.
    #[must_use]
    pub fn is_open(self, screen: &Screen) -> bool {
        self.0.peek().is_open(screen)
    }

    /// Whether the open screen has the system's look: nobody picked a theme on this device yet, and nobody is signed in or
    /// the account is new. The caller is redrawn when another screen opens, but has to watch the theme itself.
    #[must_use]
    pub fn follows_the_system(self) -> bool {
        let before_a_theme = matches!(self.0.read().open(), Screen::SignIn | Screen::Welcome);
        before_a_theme && !Theme::is_picked(&consume_context::<Settings>())
    }

    /// Whether something drawn `within` a screen is seen: that screen is the open one, or it is over them all. The caller
    /// is redrawn when another opens.
    #[must_use]
    pub fn shows(self, within: Option<Within>) -> bool {
        within.is_none_or(|Within(screen)| screen == self.0.read().top())
    }

    /// Every screen that is built, the lowest first; the caller is redrawn when they change.
    #[must_use]
    pub fn layers(self) -> Vec<Layer> {
        self.0.read().layers()
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Kind;

    use super::{Opening, Screen, Trail};

    const STATS: Screen = Screen::Stats;

    fn title(id: i64) -> Screen {
        Screen::Title(Box::new(Opening {
            kind: Kind::Film,
            title_id: Some(id),
            name: "Winter Meridian".into(),
            poster: None,
            entry: None,
            isbn: None,
        }))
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
        assert!(trail.is_open(&open));
        (open, layers.into_iter().map(|layer| layer.screen).collect())
    }

    #[test]
    fn a_screen_s_name_holds_nothing_of_what_it_shows() {
        assert_eq!(title(1).name(), "Title");
        assert_eq!(Screen::User("somebody".into()).name(), "User");
        assert_eq!(STATS.name(), "Stats");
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
        assert_eq!(
            drawn(&trail),
            (Screen::Library, vec![Screen::Library]),
            "nothing under a tab"
        );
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
        assert_eq!(drawn(&trail), (Screen::SignIn, vec![Screen::SignIn]));
        trail.go(Screen::Library);
        assert_eq!(drawn(&trail), (Screen::Library, vec![Screen::Library]));
    }

    #[test]
    fn a_link_waits_until_somebody_is_inside() {
        for alone in [Screen::Starting, Screen::SignIn, Screen::Welcome] {
            let mut trail = Trail::new(alone);
            assert!(!trail.is_inside());
            trail.go(Screen::SignUp);
            assert!(!trail.is_inside(), "signing up is over it");
            trail.go(Screen::Home);
            assert!(trail.is_inside());
        }
    }

    #[test]
    fn the_open_title_is_not_opened_again() {
        let mut trail = after([title(1), title(2)]);
        assert!(trail.shows_title(2));
        assert!(!trail.shows_title(1), "it is under the open one");
        trail.go(Screen::Stats);
        assert!(!trail.shows_title(2));
    }

    #[test]
    fn a_screen_is_known_to_be_built_also_under_another() {
        let mut trail = Trail::new(Screen::Welcome);
        trail.go(Screen::Legal);
        assert!(trail.has(&Screen::Welcome) && trail.has(&Screen::Legal));
        trail.go(Screen::Library);
        assert!(!trail.has(&Screen::Welcome));
    }

    #[test]
    fn no_screen_is_taken_for_another_one_built_in_its_place() {
        let mut trail = after([title(1), title(1)]);
        let before = trail.layers();
        assert_ne!(before[1].key, before[2].key);
        trail.back();
        trail.go(title(2));
        let after = trail.layers();
        assert_eq!(after[1].key, before[1].key);
        assert_ne!(after[2].key, before[2].key);
    }
}
