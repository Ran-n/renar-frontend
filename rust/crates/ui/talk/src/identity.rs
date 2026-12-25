/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:44.135365
+ Revised: 	2026/12/25 02:50:44.135365
*/

//! What tells one discussion from another.

use renar_platform_api::Thread;

/// The same for two screens that name one title differently, translated or not: a title's id tells which it is, and its
/// name only without one.
pub fn identity(thread: &Thread) -> String {
    let title = &thread.title;
    let name = title.id.map_or_else(
        || format!("{} {}", title.kind.wire(), title.name),
        |id| id.to_string(),
    );
    let (season, episode) = thread.episode.unwrap_or((-1, -1));
    format!("{season} {episode} {name}")
}

#[cfg(test)]
mod tests {
    use renar_model_api::Kind;
    use renar_platform_api::{Thread, TitleRef};

    use super::identity;

    fn named(id: Option<i64>, name: &str, episode: Option<(i32, i32)>) -> String {
        let title = TitleRef {
            kind: Kind::TvShow,
            id,
            name: name.into(),
        };
        identity(&Thread { title, episode })
    }

    #[test]
    fn a_title_is_known_by_its_id_and_by_its_name_without_one() {
        let first = named(Some(1), "Winter Meridian", None);
        assert_eq!(first, named(Some(1), "Meridiano de inverno", None));
        assert_ne!(first, named(Some(2), "Winter Meridian", None));
        assert_ne!(first, named(None, "Winter Meridian", None));
        assert_ne!(first, named(Some(1), "Winter Meridian", Some((1, 1))));
    }
}
