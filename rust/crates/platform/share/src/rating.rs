/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:26.815145
+ Revised: 	2026/12/25 13:52:26.815145
*/

//! Which grade a card's pill shows. A title's or an episode's card carries the app's own (the average of Renar's
//! readers, or else TMDB's) unless the reader chose to share theirs and has given one.

use crate::badges::Grade;
use crate::icons::Source;

/// Whose grade the reader shares.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub enum RatingChoice {
    /// The app's.
    #[default]
    App,
    /// Their own.
    Own,
}

/// The grade for a card's pill: the reader's `own` when they chose that and have one, else `app`. So a title they
/// haven't graded still shows the app's, and never a grade nobody gave.
#[must_use]
pub fn pick_share_rating(own: Option<i32>, app: Grade, choice: RatingChoice) -> Grade {
    match (choice, own) {
        (RatingChoice::Own, Some(own)) => Grade {
            value: Some(own),
            source: Some(Source::Own),
        },
        _ => app,
    }
}

#[cfg(test)]
mod tests {
    use super::{RatingChoice, pick_share_rating};
    use crate::badges::Grade;
    use crate::icons::Source;

    const APP: Grade = Grade {
        value: Some(72),
        source: Some(Source::Renar),
    };
    const NONE: Grade = Grade {
        value: None,
        source: None,
    };

    #[test]
    fn the_app_s_grade_unless_the_reader_asked_for_their_own() {
        assert_eq!(pick_share_rating(Some(90), APP, RatingChoice::App), APP);
        assert_eq!(
            pick_share_rating(Some(90), APP, RatingChoice::default()),
            APP
        );
    }

    #[test]
    fn their_own_when_asked_and_given_even_without_an_average() {
        let own = Grade {
            value: Some(90),
            source: Some(Source::Own),
        };
        assert_eq!(pick_share_rating(Some(90), APP, RatingChoice::Own), own);
        assert_eq!(pick_share_rating(Some(90), NONE, RatingChoice::Own), own);
    }

    #[test]
    fn a_title_they_haven_t_graded_falls_back_and_nothing_is_invented() {
        assert_eq!(pick_share_rating(None, APP, RatingChoice::Own), APP);
        assert_eq!(pick_share_rating(None, NONE, RatingChoice::Own), NONE);
        assert_eq!(pick_share_rating(None, NONE, RatingChoice::App), NONE);
    }
}
