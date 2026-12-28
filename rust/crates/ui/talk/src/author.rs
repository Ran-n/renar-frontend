/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.545866
+ Revised: 	2026/12/28 07:30:16.221082
*/

//! Who wrote something: their picture, their name in the colour they picked, and their badges.

use std::sync::LazyLock;

use dioxus::prelude::*;
use renar_model_api::{Comment, Review};
use renar_ui_shared::{Icon, Nav, Picture, Screen, Symbol, Theme, use_words};

use crate::tint::{is_faint, name_style, parsed, surface};

static PREMIUM: LazyLock<String> =
    LazyLock::new(|| address(include_str!("badges/badge_premium.svg")));
static VERIFIED: LazyLock<String> =
    LazyLock::new(|| address(include_str!("badges/badge_verified.svg")));
static TESTER: LazyLock<String> =
    LazyLock::new(|| address(include_str!("badges/badge_tester.svg")));

/// A drawing as an address a picture can show.
fn address(svg: &str) -> String {
    let svg = svg.replace('%', "%25").replace('#', "%23");
    format!("data:image/svg+xml;charset=utf-8,{svg}")
}

/// What is shown of a reader next to their words.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Author {
    /// Their username.
    pub name: String,
    avatar: Option<String>,
    ring: Option<String>,
    colour: Option<String>,
    badge: Option<String>,
    is_reviewer: bool,
    is_tester: bool,
}

impl From<&Comment> for Author {
    fn from(comment: &Comment) -> Self {
        Self {
            name: comment.username.clone().unwrap_or_default(),
            avatar: comment.avatar.clone(),
            ring: comment.ring_color.clone(),
            colour: comment.name_color.clone(),
            badge: comment.badge.clone(),
            is_reviewer: comment.is_reviewer,
            is_tester: comment.is_tester,
        }
    }
}

impl From<&Review> for Author {
    fn from(review: &Review) -> Self {
        Self {
            name: review.username.clone(),
            avatar: review.avatar.clone(),
            ring: review.ring_color.clone(),
            colour: review.name_color.clone(),
            badge: review.badge.clone(),
            is_reviewer: review.is_reviewer,
            is_tester: review.is_tester,
        }
    }
}

/// Their picture, or the first letter of their name. A press opens their page.
#[component]
pub fn Face(author: Author) -> Element {
    let nav = use_context::<Nav>();
    let ring = parsed(author.ring.as_ref());
    let class = match ring {
        Some(ring) if is_faint(ring) => "talk-face ringed halo",
        Some(_) => "talk-face ringed",
        None => "talk-face",
    };
    let initial = author
        .name
        .chars()
        .next()
        .unwrap_or('?')
        .to_uppercase()
        .to_string();
    let name = author.name.clone();
    rsx! {
        button {
            class, r#type: "button", aria_label: author.name.clone(), style: ring.map(|ring| format!("border-color: {ring}")),
            onclick: move |_| nav.go(Screen::User(name.clone())),
            span { class: "talk-face-picture",
                if author.avatar.is_some() {
                    Picture { path: author.avatar.clone(), fallback: Symbol::Person }
                } else {
                    {initial}
                }
            }
        }
    }
}

/// Their name and badges. A press opens their page.
#[component]
pub fn Name(author: Author) -> Element {
    let nav = use_context::<Nav>();
    let words = use_words();
    let theme = use_context::<Signal<Theme>>();
    let style = name_style(author.colour.as_ref(), surface(&theme.read()));
    let (style, faint) = style.map_or((None, false), |(style, faint)| (Some(style), faint));
    let badge = match author.badge.as_deref() {
        Some("verified") => Some((VERIFIED.as_str(), words.tr("Verified"))),
        Some("premium") => Some((PREMIUM.as_str(), words.tr("Premium"))),
        _ => None,
    };
    let tester = author
        .is_tester
        .then(|| (TESTER.as_str(), words.tr("First crew")));
    let name = author.name.clone();
    rsx! {
        button { class: "talk-name", r#type: "button", onclick: move |_| nav.go(Screen::User(name.clone())),
            span { class: if faint { "talk-halo" }, style, dir: "auto", {author.name.clone()} }
            if let Some((src, label)) = tester {
                img { src, alt: label, title: label }
            }
            if author.is_reviewer {
                span { class: "talk-reviewer", role: "img", title: words.tr("Reviewer"), aria_label: words.tr("Reviewer"),
                    Icon { symbol: Symbol::Star, size: 14 }
                }
            }
            if let Some((src, label)) = badge {
                img { src, alt: label, title: label }
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::address;

    #[test]
    fn a_drawing_keeps_its_colours_inside_an_address() {
        assert!(address("<a fill=\"#fff\"/>").ends_with("fill=\"%23fff\"/>"));
    }
}
