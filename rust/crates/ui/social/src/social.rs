/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.601304
+ Revised: 	2026/12/25 10:20:10.173107
*/

//! The feed, finding people, and the ones the reader follows.

use dioxus::prelude::*;
use renar_platform_settings::Settings;
use renar_ui_shared::{Icon, Screen, Symbol, use_words};
use renar_ui_stats::{List, Loaded, Page, Scroll, Tail, own_key, use_fresh, use_list};
use renar_ui_watch::use_here;

use crate::Social;
use crate::feed::FeedList;
use crate::find::{Find, FindPeople};
use crate::follow::Follows;
use crate::person_row::PersonRow;
use crate::sources::Following;

/// The place of the tab last open; the reader's id follows it.
const TAB: &str = "renar.social.tab";

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
enum Tab {
    Feed,
    Find,
    Following,
}

impl Tab {
    const ALL: [Self; 3] = [Self::Feed, Self::Find, Self::Following];

    /// The tab in this place, or the first.
    fn at(place: Option<usize>) -> Self {
        let tab = place.and_then(|place| Self::ALL.get(place));
        tab.copied().unwrap_or(Self::Feed)
    }

    const fn name(self) -> &'static str {
        match self {
            Self::Feed => "Feed",
            Self::Find => "Find",
            Self::Following => "Following",
        }
    }

    const fn symbol(self) -> Symbol {
        match self {
            Self::Feed => Symbol::Feed,
            Self::Find => Symbol::PersonSearch,
            Self::Following => Symbol::Group,
        }
    }
}

/// The screen's state.
#[derive(Clone, Copy, PartialEq)]
struct People {
    tab: Signal<Tab>,
    social: Social,
    find: Find,
    following: List<Following>,
    /// Whether the screen was open before.
    opened: Signal<bool>,
}

impl People {
    fn open(mut self) {
        if !*self.opened.peek() {
            self.opened.set(true);
            self.social.open();
        }
        self.load();
    }

    /// Loads what the open tab shows.
    fn load(self) {
        match *self.tab.peek() {
            Tab::Feed => self.social.feed.refresh(),
            Tab::Find => self.find.again(),
            Tab::Following => self.following.refresh(),
        }
    }

    fn pick(mut self, tab: Tab) {
        if *self.tab.peek() == tab {
            return;
        }
        self.tab.set(tab);
        let place = Tab::ALL.iter().position(|other| *other == tab);
        consume_context::<Settings>().set(&own_key(TAB), &place);
        self.load();
    }

    fn followed(self, id: i64, follows: Follows) {
        self.following.edit(|users| {
            let of_them = users.iter_mut().filter(|user| user.id == id);
            of_them.for_each(|user| user.is_following = follows.into());
        });
        self.following.refresh();
    }
}

/// The reader and the others.
#[component]
pub fn SocialScreen() -> Element {
    let _here = use_here();
    let words = use_words();
    let social = use_context::<Social>();
    let following = use_list(Following);
    let people = use_hook(|| People {
        tab: Signal::new(Tab::at(consume_context::<Settings>().get(&own_key(TAB)))),
        social,
        find: Find::new(),
        following,
        opened: Signal::new(false),
    });
    use_fresh(Screen::Social, move || people.open());
    let open = (people.tab)();
    rsx! {
        Page { title: words.tr("Social"),
            div { class: "tabs", role: "tablist",
                for tab in Tab::ALL {
                    button { key: "{tab.name()}", r#type: "button", role: "tab", aria_selected: tab == open,
                        class: if tab == open { "on" },
                        onclick: move |_| people.pick(tab),
                        Icon { symbol: tab.symbol() }
                        span { {words.tr(tab.name())} }
                    }
                }
            }
            match open {
                Tab::Feed => rsx! { FeedList {} },
                Tab::Find => rsx! { FindPeople { find: people.find } },
                Tab::Following => rsx! { FollowingList { people } },
            }
        }
    }
}

#[component]
fn FollowingList(people: People) -> Element {
    let words = use_words();
    let list = people.following;
    let rows = list.rows.read().clone().unwrap_or_default();
    let empty = rsx! { p { class: "dim", {words.tr("You are not following anyone yet")} } };
    rsx! {
        Scroll { list,
            Loaded { list, empty,
                div {
                    for user in rows {
                        PersonRow { key: "{user.id}", user: user.clone(),
                            ondone: move |follows: Follows| people.followed(user.id, follows),
                        }
                    }
                }
                Tail { list, says_end: true }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::Tab;

    #[test]
    fn a_place_nobody_knows_is_the_feed() {
        assert_eq!(Tab::at(Some(2)), Tab::Following);
        assert_eq!(Tab::at(Some(3)), Tab::Feed);
        assert_eq!(Tab::at(None), Tab::Feed);
    }
}
