/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:38.931543
+ Revised: 	2026/12/25 00:06:38.931543
*/

//! The server's pictures.

use std::borrow::Cow;

use crate::call::Bearer;
use crate::{Api, ApiError};

/// A size the server keeps posters and backdrops in, by its name (`w342`).
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PictureSize(pub &'static str);

/// The picture at `path`, as the server names it, in `size` where it has several (a title's poster or backdrop).
#[must_use]
pub fn sized(path: &str, size: PictureSize) -> Cow<'_, str> {
    let Some((place, query)) = path.split_once('?').filter(|(place, _)| has_sizes(place)) else {
        return Cow::Borrowed(path);
    };
    let kept = query.split('&').filter(|part| !part.starts_with("size="));
    let asked = format!("size={}", size.0);
    let query: Vec<_> = kept.chain([asked.as_str()]).collect();
    Cow::Owned(format!("{place}?{}", query.join("&")))
}

/// Whether `place` is `/images/titles/<id>/poster` or `…/backdrop`.
fn has_sizes(place: &str) -> bool {
    let parts: Vec<_> = place.split('/').collect();
    matches!(
        parts[..],
        ["", "images", "titles", _, "poster" | "backdrop"]
    )
}

impl Api {
    /// The file of the picture at `path`. Pictures are public: nobody's session goes with it.
    pub async fn load_picture(&self, path: &str) -> Result<Vec<u8>, ApiError> {
        let answer = self.get(path).bearer(Bearer::Nobody).raw().await?;
        Ok(answer.body)
    }
}

#[cfg(test)]
mod tests {
    use super::{PictureSize, sized};

    #[test]
    fn only_a_poster_or_backdrop_changes_size() {
        let small = PictureSize("w185");
        assert_eq!(
            sized("/images/titles/7/poster?size=w500&v=3", small),
            "/images/titles/7/poster?v=3&size=w185"
        );
        for same in ["/images/abc", "/images/people/7?size=w45"] {
            assert_eq!(sized(same, small), same);
        }
    }
}
