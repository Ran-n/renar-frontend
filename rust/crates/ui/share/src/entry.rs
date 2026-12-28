/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:52:29.246655
+ Revised: 	2026/12/28 09:43:48.720548
*/

//! The card of a title as the library has it: without the average of Renar's readers, which a library's row doesn't
//! carry, so its pill shows the reader's own grade when they chose to share that, and is empty otherwise.

use renar_model_api::{Entry, User};
use renar_model_i18n::Lang;
use renar_share::TitleCard;
use renar_ui_home::wording::media::{kind_label, shown_title};

use crate::asked::About;
use crate::send::Paths;
use crate::wording::{show_facts, show_status};

/// What the library's "Share" draws for `entry`, and what the sheet has to know of it.
#[must_use]
pub fn entry_card(entry: &Entry, user: Option<&User>, lang: Lang) -> (TitleCard, About) {
    // a library's row doesn't know the year a series ended
    let status = show_status(entry.show_status.as_deref(), None, lang);
    let counts = (entry.total_seasons, entry.total_episodes);
    let (extra_meta, show_ended) = show_facts(counts, status, lang);
    let card = TitleCard {
        title: shown_title(entry, user).to_owned(),
        year: entry.year.map(|year| year.to_string()),
        kind: Some(lang.tr(kind_label(entry.media_type)).to_owned()),
        extra_meta,
        show_ended,
        ..TitleCard::default()
    };
    let paths = Paths {
        poster: entry.poster_url.clone(),
        backdrop: entry.backdrop_url.clone(),
    };
    let original = entry.original_title.clone();
    let about = About {
        paths,
        title_id: entry.title_id,
        translated: shown_title(entry, None).to_owned(),
        original: original.filter(|name| !name.is_empty()),
    };
    (card, about)
}
