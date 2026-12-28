/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.646378
+ Revised: 	2026/12/28 07:30:13.077558
*/

//! How good a title is, as a small coloured number.

use dioxus::prelude::*;
use renar_model_api::Ratings;
use renar_model_i18n::{Lang, fill};
use renar_ui_shared::{grade_band, use_words};

use crate::store::Explore;

/// A number to show, and who gave it.
#[derive(Debug, Clone, PartialEq, Eq)]
struct Shown {
    value: i32,
    /// How many people it comes from, in words; none when it isn't known.
    from: Option<String>,
}

/// Renar's own average for `title`, else the catalog's; nothing for a title nobody graded.
#[component]
pub fn Grade(title: i64, catalog: Option<i32>, votes: i32) -> Element {
    let explore = use_context::<Explore>();
    let words = use_words();
    // until Renar's answer is there nothing shows, so the number never changes under the reader's eyes
    let renar = use_memo(move || explore.grades.read().get(&title).cloned());
    let shown = renar().and_then(|renar| shown(&renar, catalog, votes, words.lang()));
    let Some(Shown { value, from }) = shown else {
        return rsx! {};
    };
    rsx! {
        span { class: "explore-grade grade-{grade_band(value)}", title: from, "{value}" }
    }
}

fn shown(renar: &Ratings, catalog: Option<i32>, votes: i32, lang: Lang) -> Option<Shown> {
    let counted =
        |text: &str, count: i32| (count > 0).then(|| fill(text, &[("count", &count.to_string())]));
    if let Some(average) = renar.average {
        let text = match renar.count {
            1 => lang.tr("Renar \u{b7} 1 rating"),
            _ => lang.tr("Renar \u{b7} {count} ratings"),
        };
        return Some(Shown {
            value: average.clamp(0, 100),
            from: counted(text, renar.count),
        });
    }
    // the catalog's 0 means that nobody voted
    let average = catalog.filter(|&average| average != 0)?;
    let text = if votes == 1 {
        lang.tr("1 vote")
    } else {
        lang.tr("{count} votes")
    };
    Some(Shown {
        value: average.clamp(0, 100),
        from: counted(text, votes),
    })
}

#[cfg(test)]
mod tests {
    use renar_model_api::Ratings;
    use renar_model_i18n::Lang;

    use super::shown;

    fn text(
        average: Option<i32>,
        count: i32,
        catalog: Option<i32>,
        votes: i32,
    ) -> Option<(i32, Option<String>)> {
        let renar = Ratings { average, count };
        shown(&renar, catalog, votes, Lang::English).map(|shown| (shown.value, shown.from))
    }

    #[test]
    fn renar_s_own_grade_comes_before_the_catalog_s() {
        assert_eq!(
            text(Some(85), 2, Some(70), 900),
            Some((85, Some("Renar \u{b7} 2 ratings".into())))
        );
        assert_eq!(
            text(Some(85), 1, None, 0),
            Some((85, Some("Renar \u{b7} 1 rating".into())))
        );
        assert_eq!(
            text(None, 0, Some(70), 900),
            Some((70, Some("900 votes".into())))
        );
        assert_eq!(
            text(None, 0, Some(70), 1),
            Some((70, Some("1 vote".into())))
        );
        assert_eq!(text(None, 0, Some(70), 0), Some((70, None)));
    }

    #[test]
    fn a_title_nobody_graded_has_no_number() {
        assert_eq!(text(None, 0, None, 0), None);
        assert_eq!(text(None, 0, Some(0), 0), None);
    }
}
