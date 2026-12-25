/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.877873
+ Revised: 	2026/12/25 03:01:19.628713
*/

//! What each step of the tour says, and where its light falls.

use renar_ui_shared::{TABS, Words};

/// Steps in the tour.
pub(super) const STEPS: usize = 2 + TABS.len();
/// The light is clear up to the first radius and gone at the second, in pixels.
const LIGHT: (u32, u32) = (40, 56);
/// Half of a copied bar's height, as in the stylesheet: the light fits inside.
const HALF_BAR: u32 = 70;
/// The middle of the mark on the top bar, from the left.
const MARK_AT: u32 = 32;

/// What a step shows.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub(super) enum Shows {
    Greeting,
    Home,
    /// One of [`TABS`].
    Tab(usize),
}

impl Shows {
    pub const fn at(step: usize) -> Self {
        match step {
            0 => Self::Greeting,
            1 => Self::Home,
            step => Self::Tab(step - 2),
        }
    }

    /// The dark with its round hole, as a CSS picture; none where there is nothing to light.
    pub fn dark(self) -> Option<String> {
        let middle = match self {
            Self::Greeting => return None,
            Self::Home => format!("{MARK_AT}px {HALF_BAR}px"),
            Self::Tab(tab) => {
                let across = (2 * tab + 1) * 100 / (2 * TABS.len());
                format!("left {across}% bottom {HALF_BAR}px")
            }
        };
        let (clear, gone) = LIGHT;
        Some(format!(
            "radial-gradient(circle at {middle}, transparent {clear}px, var(--page) {gone}px)"
        ))
    }

    /// The name on the copied top bar: Library's is the app's own.
    pub fn bar_title(self, words: Words) -> &'static str {
        match self {
            Self::Greeting | Self::Tab(0) => "Renar",
            Self::Home => words.tr("Home"),
            Self::Tab(tab) => words.tr(TABS[tab].1),
        }
    }

    pub fn title(self, words: Words) -> &'static str {
        match self {
            Self::Greeting => words.tr("Welcome to Renar"),
            Self::Home => words.tr("Home"),
            Self::Tab(0) => words.tr("Library"),
            Self::Tab(1) => words.tr("Explore"),
            Self::Tab(2) => words.tr("Upcoming"),
            Self::Tab(3) => words.tr("Stats"),
            Self::Tab(_) => words.tr("Profile & friends"),
        }
    }

    pub fn text(self, words: Words) -> &'static str {
        match self {
            Self::Greeting => words.tr("Your films, shows & books in one place. Here's a quick look at what's where."),
            Self::Home => words.tr("Your continue-watching hub — pick up where you left off. The logo in the top-left corner (shown the same way on every other tab) always brings you back here."),
            Self::Tab(0) => words.tr("Everything you're watching, watched, or plan to watch. Add titles and track progress season by season."),
            Self::Tab(1) => words.tr("Discover new films and shows, browse by genre, and see what's trending."),
            Self::Tab(2) => words.tr("New episodes and releases for the titles you follow, so you never miss a premiere."),
            Self::Tab(3) => words.tr("Your watch time, ratings, and genre breakdown — a look back at everything you've watched."),
            Self::Tab(_) => words.tr("Customize your profile, follow friends, and see their activity from the Profile tab."),
        }
    }

    pub fn hint(self, words: Words) -> &'static str {
        match self {
            Self::Greeting => "",
            Self::Home => words.tr("Tap the highlighted logo above to continue"),
            Self::Tab(_) => words.tr("Tap the highlighted tab below to continue"),
        }
    }
}

#[cfg(test)]
mod tests {
    use renar_ui_shared::TABS;

    use super::{STEPS, Shows};

    #[test]
    fn the_tour_greets_then_shows_home_and_every_tab() {
        let steps: Vec<_> = (0..STEPS).map(Shows::at).collect();
        assert_eq!(steps[..2], [Shows::Greeting, Shows::Home]);
        assert_eq!(steps[2..], [0, 1, 2, 3, 4].map(Shows::Tab));
        assert_eq!(
            TABS.map(|(_, name)| name),
            ["Library", "Explore", "Upcoming", "Stats", "Profile"]
        );
    }

    #[test]
    fn the_light_falls_on_the_middle_of_each_tab() {
        let across = |tab| Shows::Tab(tab).dark().expect("a light");
        for (tab, middle) in [(0, "left 10% "), (2, "left 50% "), (4, "left 90% ")] {
            assert!(across(tab).contains(middle), "{}", across(tab));
        }
        assert_eq!(Shows::Greeting.dark(), None);
    }
}
