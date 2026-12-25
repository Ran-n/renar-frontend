/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:35.346799
+ Revised: 	2026/12/25 02:50:35.346799
*/

//! Notifications in the reader's language.
//!
//! The server writes a new episode's in English, always in the same shape, and it is said again here. Anything else, a
//! legal notice or a badge, already comes in the reader's language and is shown as it came.

use renar_model_api::Notification;
use renar_model_i18n::{Lang, fill};

const NEW_EPISODE: &str = "new_episode";

/// What the notification is called.
pub fn title(notice: &Notification, lang: Lang) -> String {
    let is_episode = notice.kind == NEW_EPISODE;
    let show = notice.title.strip_prefix("New episode: ");
    match show.filter(|show| is_episode && !show.is_empty()) {
        Some(show) => fill(lang.tr("New episode: {show}"), &[("show", show)]),
        None => notice.title.clone(),
    }
}

/// What it says.
pub fn body(notice: &Notification, lang: Lang) -> String {
    let aired = Aired::read(&notice.body).filter(|_| notice.kind == NEW_EPISODE);
    aired.map_or_else(|| notice.body.clone(), |aired| aired.say(lang))
}

/// "S01E02 · A name · aired 2026-01-05", taken apart.
struct Aired<'a> {
    code: &'a str,
    name: &'a str,
    date: &'a str,
}

fn is_number(text: &str) -> bool {
    !text.is_empty() && text.bytes().all(|byte| byte.is_ascii_digit())
}

/// Whether `text` is a season and an episode: "S01E02".
fn is_code(text: &str) -> bool {
    let numbers = text.strip_prefix('S').and_then(|text| text.split_once('E'));
    numbers.is_some_and(|(season, episode)| is_number(season) && is_number(episode))
}

/// Whether `text` is written like "2026-01-05".
fn is_date(text: &str) -> bool {
    let parts: Vec<_> = text.split('-').collect();
    let lengths: Vec<_> = parts.iter().map(|part| part.len()).collect();
    lengths == [4, 2, 2] && parts.into_iter().all(is_number)
}

impl<'a> Aired<'a> {
    fn read(body: &'a str) -> Option<Self> {
        let (code, rest) = body.split_once(" · ")?;
        // the name can have the same words in it: the date is after the last ones
        let (name, date) = rest.rsplit_once(" · aired ")?;
        (is_code(code) && is_date(date)).then_some(Self { code, name, date })
    }

    fn say(&self, lang: Lang) -> String {
        let number = self.name.strip_prefix("Episode ");
        let name = match number.filter(|number| is_number(number)) {
            Some(number) => fill(lang.tr("Episode {n}"), &[("n", number)]),
            None => self.name.to_owned(),
        };
        let values = [
            ("code", self.code),
            ("name", name.as_str()),
            ("date", self.date),
        ];
        fill(lang.tr("{code} · {name} · aired {date}"), &values)
    }
}

#[cfg(test)]
mod tests {
    use renar_model_api::Notification;
    use renar_model_i18n::Lang;

    use super::{body, title};

    fn notice(kind: &str, title: &str, body: &str) -> Notification {
        Notification {
            kind: kind.into(),
            title: title.into(),
            body: body.into(),
            ..Notification::default()
        }
    }

    #[test]
    fn a_new_episode_is_said_in_the_reader_s_language() {
        let named = notice(
            "new_episode",
            "New episode: Winter Meridian",
            "S01E02 · The Pass · aired 2026-01-05",
        );
        let lang = Lang::Galician;
        assert_eq!(title(&named, lang), "Novo episodio: Winter Meridian");
        assert_eq!(
            body(&named, lang),
            "S01E02 · The Pass · emitido o 2026-01-05"
        );
        let unnamed = notice("new_episode", "", "S01E02 · Episode 2 · aired 2026-01-05");
        assert_eq!(
            body(&unnamed, lang),
            "S01E02 · Episodio 2 · emitido o 2026-01-05"
        );
    }

    #[test]
    fn anything_else_is_shown_as_it_came() {
        let lang = Lang::Galician;
        let text = "S01E02 · The Pass · aired 2026-01-05";
        assert_eq!(body(&notice("legal_update", "", text), lang), text);
        for odd in ["", "S1 · aired", "S01E02 · The Pass · aired soon"] {
            assert_eq!(body(&notice("new_episode", odd, odd), lang), odd);
            assert_eq!(title(&notice("new_episode", odd, odd), lang), odd);
        }
    }
}
