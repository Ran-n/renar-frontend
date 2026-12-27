/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.757412
+ Revised: 	2026/12/27 23:47:13.631624
*/

//! Which component draws each screen.

use dioxus::prelude::*;
use renar_platform_api::Api;
use renar_ui_about::{AboutScreen, LegalScreen, LicenseScreen, LicensesScreen};
use renar_ui_auth::{
    AuthenticatorScreen, ConfirmEmailScreen, ConfirmReminder, SignInScreen, SignUpScreen,
    WelcomeScreen,
};
use renar_ui_data::{ExportScreen, ImportScreen};
use renar_ui_explore::{ExploreScreen, Handed};
use renar_ui_home::{EpisodeLabelStyleScreen, HomeProgressStyleScreen, HomeScreen};
use renar_ui_library::{LibraryScreen, Wanted};
use renar_ui_lists::{ListScreen, ListsScreen};
use renar_ui_profile::{EditProfileScreen, ProfileScreen};
use renar_ui_security::SecurityScreen;
use renar_ui_shared::{Loading, Nav, Screen, TabBar, Within, use_return};
use renar_ui_social::{BlockedScreen, NotificationsScreen, SocialScreen, UserScreen};
use renar_ui_stats::{
    BadgeCardScreen, BadgeScreen, BadgesScreen, DiaryScreen, RankingScreen, StatsActivityScreen,
    StatsGenresScreen, StatsRatingsScreen, StatsScreen, StatsShowsScreen, StreakCalendarScreen,
};
use renar_ui_themes::{
    AppearanceColorsScreen, CustomThemesScreen, PremiumScreen, ThemeBuilderScreen,
};
use renar_ui_title::{EpisodeScreen, GradesScreen, TitleScreen};
use renar_ui_upcoming::UpcomingScreen;

use crate::session::catch_up;

/// The screen `screen`; a tab has the bar under it and the reminder to confirm the address above it.
/// `number` is its layer's key, for what has to know whether its screen is the open one.
#[component]
pub fn OneScreen(number: u64, screen: Screen) -> Element {
    use_context_provider(|| Within(number));
    match screen {
        Screen::Starting => rsx! { div { class: "screen", Loading {} } },
        Screen::SignIn => rsx! { SignInScreen {} },
        Screen::SignUp => rsx! { SignUpScreen {} },
        Screen::ConfirmEmail(who) => rsx! { ConfirmEmailScreen { who: *who } },
        Screen::Authenticator(challenge) => rsx! { AuthenticatorScreen { challenge } },
        Screen::Welcome => rsx! { WelcomeScreen {} },
        Screen::Security => rsx! { SecurityScreen {} },
        Screen::Home => rsx! { HomeScreen {} },
        Screen::HomeProgressStyle => rsx! { HomeProgressStyleScreen {} },
        Screen::EpisodeLabelStyle => rsx! { EpisodeLabelStyleScreen {} },
        Screen::Library => rsx! { Tab { open: "Library", Shelves {} } },
        Screen::Lists => rsx! { ListsScreen {} },
        Screen::List(id) => rsx! { ListScreen { id } },
        Screen::Explore => rsx! { Tab { open: "Explore", ExploreScreen {} } },
        Screen::Upcoming => rsx! { Tab { open: "Upcoming", UpcomingScreen {} } },
        Screen::Title(opening) => rsx! { TitleScreen { opening: *opening } },
        Screen::Episode {
            title,
            season,
            episode,
        } => {
            rsx! { EpisodeScreen { title: *title, season, episode } }
        }
        Screen::Grades(title) => rsx! { GradesScreen { title: *title } },
        Screen::Stats => rsx! { Tab { open: "Stats", StatsScreen {} } },
        Screen::StatsActivity => rsx! { StatsActivityScreen {} },
        Screen::StreakCalendar => rsx! { StreakCalendarScreen {} },
        Screen::StatsShows => rsx! { StatsShowsScreen {} },
        Screen::StatsRatings => rsx! { StatsRatingsScreen {} },
        Screen::StatsGenres => rsx! { StatsGenresScreen {} },
        Screen::Diary => rsx! { DiaryScreen {} },
        Screen::Ranking => rsx! { RankingScreen {} },
        Screen::Badges(user) => rsx! { BadgesScreen { user } },
        Screen::Badge(badge) => rsx! { BadgeScreen { badge } },
        Screen::BadgeCard => rsx! { BadgeCardScreen {} },
        Screen::Social => rsx! { SocialScreen {} },
        Screen::User(username) => rsx! { UserScreen { username } },
        Screen::Notifications => rsx! { NotificationsScreen {} },
        Screen::Blocked => rsx! { BlockedScreen {} },
        Screen::Profile => rsx! { Tab { open: "Profile", ProfileScreen {} } },
        Screen::EditProfile => rsx! { EditProfileScreen {} },
        Screen::Premium => rsx! { PremiumScreen {} },
        Screen::AppearanceColors => rsx! { AppearanceColorsScreen {} },
        Screen::CustomThemes => rsx! { CustomThemesScreen {} },
        Screen::ThemeBuilder(id) => rsx! { ThemeBuilderScreen { id } },
        Screen::Import => rsx! { ImportScreen {} },
        Screen::Export => rsx! { ExportScreen {} },
        Screen::About => rsx! { AboutScreen {} },
        Screen::Legal => rsx! { LegalScreen {} },
        Screen::License => rsx! { LicenseScreen {} },
        Screen::Licenses => rsx! { LicensesScreen {} },
    }
}

/// The library, whose search can go on in Explore.
#[component]
fn Shelves() -> Element {
    let nav = use_context::<Nav>();
    let handed = use_context::<Handed>();
    rsx! {
        LibraryScreen {
            onshare: move |entry: renar_model_api::Entry| renar_ui_share::share_entry(&entry),
            onexplore: move |wanted: Wanted| {
                handed.search(wanted.search, wanted.kind);
                nav.go(Screen::Explore);
            },
        }
    }
}

/// One of the bar's tabs. It stays built, so after a while without the server's news a return to it asks for them.
#[component]
fn Tab(open: &'static str, children: Element) -> Element {
    let nav = use_context::<Nav>();
    use_return(Screen::of_tab(open), || {
        let api = consume_context::<Api>();
        if api.has_missed_news() {
            spawn(async move { catch_up(&api).await });
        }
    });
    rsx! {
        div { class: "screen",
            {children}
            ConfirmReminder {}
            TabBar { open, onpick: move |name| nav.go(Screen::of_tab(name)) }
        }
    }
}
