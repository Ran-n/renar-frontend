/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:36.672891
+ Revised: 	2026/12/29 15:35:25.897188
*/

//! One badge up close: its drawing, why it was earned, whether its show goes higher, and the day of each
//! tier.

use dioxus::prelude::*;
use renar_model_api::Badge;
use renar_model_i18n::fill;
use renar_ui_shared::use_words;
use renar_ui_watch::day_text;

use super::BadgeQueue;
use super::art::Art;
use super::words::{about, level_name, name, reason, top_reached};
use crate::day_of;
use crate::pieces::Page;

/// The badge kept under the key `badge`.
#[component]
pub fn BadgeScreen(badge: String) -> Element {
    let words = use_words();
    let tiers = use_context::<BadgeQueue>().tiers(&badge);
    rsx! {
        Page { title: words.tr("Badge"),
            main { class: "page stats-page stats-best",
                if let Some(best) = tiers.first() {
                    Best { badge: best.clone() }
                    ul {
                        for badge in tiers.iter() {
                            Tier { key: "{badge.id}", badge: badge.clone() }
                        }
                    }
                } else {
                    p { class: "dim", {words.tr("No badges yet")} }
                }
            }
        }
    }
}

#[component]
fn Best(badge: Badge) -> Element {
    let lang = use_words().lang();
    let title = about(&badge);
    rsx! {
        Art { badge: badge.clone(), size: 128 }
        strong { {name(&badge, lang)} }
        if let Some(level) = level_name(&badge, lang) {
            b { {level} }
        }
        if let Some(title) = title {
            p { {title} }
        }
        p { class: "dim", {reason(&badge, lang)} }
        if let Some(top) = top_reached(&badge, lang) {
            p { class: "dim", {top} }
        }
    }
}

/// One earned tier: what it took and the day it was reached.
#[component]
fn Tier(badge: Badge) -> Element {
    let words = use_words();
    let lang = words.lang();
    let day = day_text(day_of(badge.earned_at, None), words);
    let earned = fill(words.tr("Earned {date}"), &[("date", &day)]);
    let what = level_name(&badge, lang)
        .or_else(|| Some(reason(&badge, lang)).filter(|reason| !reason.is_empty()))
        .unwrap_or_else(|| name(&badge, lang));
    rsx! {
        li {
            Art { badge, size: 36 }
            span { class: "stats-grow",
                {what}
                small { {earned} }
            }
        }
    }
}
