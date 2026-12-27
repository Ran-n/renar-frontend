/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:01:45.430242
+ Revised: 	2026/12/27 23:47:02.707094
*/

//! What a reader shares of a title, and what is remembered of it.

use serde::{Deserialize, Serialize};

/// Where the choices are kept on the device.
pub const CHOICES: &str = "share_choices";

/// The picture that is sent.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Picture {
    /// The card with the poster on a plain ground.
    #[default]
    Poster,
    /// The card over the title's header picture.
    Header,
    /// The grid of a series' grades. It is for that time only: the sheet opens on a title's own card.
    Grades,
    /// None: the link goes alone.
    Without,
}

impl Picture {
    pub const ALL: [Self; 4] = [Self::Poster, Self::Header, Self::Grades, Self::Without];

    /// Its name, a text to translate.
    pub const fn label(self) -> &'static str {
        match self {
            Self::Poster => "Poster",
            Self::Header => "With header",
            Self::Grades => "Grades",
            Self::Without => "No picture",
        }
    }
}

/// The choices the sheet opens with: the last ones that were sent.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(default)]
pub struct Choices {
    pub picture: Picture,
    pub link: bool,
    /// Whether the title goes by its original name; until the reader picks, as their profile says.
    pub original: Option<bool>,
}

impl Default for Choices {
    fn default() -> Self {
        Self {
            picture: Picture::Poster,
            link: true,
            original: None,
        }
    }
}

impl Choices {
    /// With `picture`; without any the link goes, or nothing would be sent.
    #[must_use]
    pub const fn with_picture(self, picture: Picture) -> Self {
        let link = self.link || matches!(picture, Picture::Without);
        Self {
            picture,
            link,
            ..self
        }
    }

    /// With the link when it had none, and the other way round.
    #[must_use]
    pub const fn with_link_flipped(self) -> Self {
        if self.link {
            return self.without_link();
        }
        Self { link: true, ..self }
    }

    /// The picture to remember of a title without a page, whose sheet opened on `self` [without the link](Self::without_link)
    /// and was sent with `picture`: "No picture" isn't offered there, so what stood in for it doesn't replace it.
    #[must_use]
    pub fn picture_after(self, picture: Picture) -> Picture {
        if picture == self.without_link().picture {
            self.picture
        } else {
            picture
        }
    }

    /// Without the link; a picture goes then, or nothing would be sent.
    #[must_use]
    pub const fn without_link(self) -> Self {
        let picture = match self.picture {
            Picture::Without => Picture::Poster,
            picture => picture,
        };
        Self {
            picture,
            link: false,
            ..self
        }
    }
}

#[cfg(test)]
mod tests {
    use super::{Choices, Picture};

    #[test]
    fn the_first_time_it_is_the_poster_with_the_link() {
        let first: Choices = serde_json::from_str("{}").expect("read");
        assert_eq!(first, Choices::default());
        assert_eq!((first.picture, first.link), (Picture::Poster, true));
    }

    #[test]
    fn something_is_always_sent() {
        let bare = Choices::default().with_link_flipped();
        assert_eq!((bare.picture, bare.link), (Picture::Poster, false));
        let alone = bare.with_picture(Picture::Without);
        assert_eq!((alone.picture, alone.link), (Picture::Without, true));
        let back = alone.with_link_flipped();
        assert_eq!((back.picture, back.link), (Picture::Poster, false));
        let kept = back.with_picture(Picture::Header).without_link();
        assert_eq!((kept.picture, kept.link), (Picture::Header, false));
    }

    #[test]
    fn no_picture_is_not_forgotten_where_it_is_not_offered() {
        let alone = Choices::default().with_picture(Picture::Without);
        assert_eq!(alone.picture_after(Picture::Poster), Picture::Without);
        assert_eq!(alone.picture_after(Picture::Header), Picture::Header);
        let header = Choices::default().with_picture(Picture::Header);
        assert_eq!(header.picture_after(Picture::Header), Picture::Header);
        assert_eq!(header.picture_after(Picture::Poster), Picture::Poster);
    }

    #[test]
    fn what_is_kept_is_read_back() {
        let choices = Choices {
            picture: Picture::Header,
            link: false,
            original: Some(true),
        };
        let text = serde_json::to_string(&choices).expect("written");
        assert_eq!(
            serde_json::from_str::<Choices>(&text).expect("read"),
            choices
        );
    }
}
