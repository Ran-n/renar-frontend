/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.195773
+ Revised: 	2026/12/25 02:50:48.195773
*/

//! The platforms a watch can name: what each is called, and their order in the picker.

use renar_model_api::StreamingProvider;
use renar_ui_shared::{Symbol, Words};

/// How a platform that is no streaming service is drawn.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Mark {
    Icon(Symbol),
    /// A product's own logo.
    Logo(&'static str),
}

/// The platforms that are no streaming service, in the picker's order: the server's word, how it is drawn, and its name,
/// a text to translate (none for a product, which keeps its own).
const OWN: [(&str, Mark, Option<&str>); 9] = [
    ("plex", Mark::Icon(Symbol::Dns), None),
    (
        "jellyfin",
        Mark::Logo(include_str!("../platforms/jellyfin.svg")),
        None,
    ),
    (
        "emby",
        Mark::Logo(include_str!("../platforms/emby.svg")),
        None,
    ),
    (
        "kodi",
        Mark::Logo(include_str!("../platforms/kodi.svg")),
        None,
    ),
    ("pirated", Mark::Icon(Symbol::Sailing), Some("Pirated")),
    ("broadcast", Mark::Icon(Symbol::LiveTv), Some("TV channel")),
    ("disc", Mark::Icon(Symbol::Album), Some("Disc")),
    ("file", Mark::Icon(Symbol::VideoFile), Some("File")),
    ("other", Mark::Icon(Symbol::MoreHoriz), Some("Other")),
];

fn own(service: &StreamingProvider) -> Option<usize> {
    let word = service.own.as_deref()?;
    OWN.iter().position(|(own, ..)| *own == word)
}

/// How `service` is drawn without a picture of its own.
pub fn mark(service: Option<&StreamingProvider>) -> Mark {
    let own = service.and_then(own);
    own.map_or(Mark::Icon(Symbol::Streaming), |at| OWN[at].1)
}

/// What `service` is called: ours in the reader's language, a product as it is.
pub fn name(service: &StreamingProvider, words: Words) -> String {
    match own(service).and_then(|at| OWN[at].2) {
        Some(english) => words.tr(english).to_owned(),
        None => service.name.clone(),
    }
}

/// What the picker shows for a search.
#[derive(Debug, Clone, Default, PartialEq)]
pub struct Shelf {
    /// Those used before, then the streaming services.
    pub listed: Vec<StreamingProvider>,
    /// Those that are no streaming service, unless they are searched for or were used before.
    pub own: Vec<StreamingProvider>,
}

/// The platforms as the picker orders them.
pub struct Order<'a> {
    pub services: &'a [StreamingProvider],
    /// Come first: the one chosen when the picker opened, then those used before.
    pub first: &'a [i64],
    pub chosen: Option<i64>,
}

impl Order<'_> {
    /// One platform for each name. The catalog lists some twice, once for each group of countries: the one that comes
    /// first stays, except that the chosen one takes its name's place where it stands.
    fn named(&self, words: Words) -> Vec<(String, StreamingProvider)> {
        let known = |id: &i64| self.services.iter().find(|service| service.id == *id);
        let mut kept: Vec<(String, StreamingProvider)> = Vec::with_capacity(self.services.len());
        for service in self.first.iter().filter_map(known).chain(self.services) {
            let name = name(service, words).to_lowercase();
            match kept.iter_mut().find(|(other, _)| *other == name) {
                None => kept.push((name, service.clone())),
                Some((_, place)) if Some(service.id) == self.chosen => *place = service.clone(),
                Some(_) => {}
            }
        }
        kept
    }

    /// Those whose name holds `search`; all of them when it is empty.
    pub fn shelf(&self, search: &str, words: Words) -> Shelf {
        let search = search.trim().to_lowercase();
        let found = self
            .named(words)
            .into_iter()
            .filter(|(name, _)| name.contains(&search));
        let apart = |service: &StreamingProvider| {
            search.is_empty() && service.own.is_some() && !self.first.contains(&service.id)
        };
        let (mut own_ones, listed): (Vec<_>, Vec<_>) =
            found.map(|(_, service)| service).partition(apart);
        own_ones.sort_by_key(|service| own(service).unwrap_or(OWN.len()));
        Shelf {
            listed,
            own: own_ones,
        }
    }
}

/// The countries of the device's `languages` ("ES" of "es-ES"), in their order.
pub fn countries(languages: &[String]) -> Vec<String> {
    const MOST: usize = 5;
    let mut found = Vec::new();
    for language in languages {
        let mut parts = language.split(['-', '_']).skip(1);
        let country = parts
            .find(|part| part.len() == 2 && part.bytes().all(|letter| letter.is_ascii_uppercase()));
        if let Some(country) = country
            .map(str::to_owned)
            .filter(|country| !found.contains(country))
        {
            found.push(country);
        }
    }
    found.truncate(MOST);
    found
}

#[cfg(test)]
mod tests {
    use super::countries;

    #[test]
    fn the_device_s_countries_come_from_its_languages_once_each() {
        let languages = ["gl-ES", "es-ES", "pt", "zh-Hans-CN", "en_US"].map(str::to_owned);
        assert_eq!(countries(&languages), ["ES", "CN", "US"]);
    }
}
