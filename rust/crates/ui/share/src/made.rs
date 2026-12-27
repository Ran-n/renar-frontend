/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:01:45.471398
+ Revised: 	2026/12/27 07:04:34.248025
*/

//! What the sheet is about to send, made again with every choice: the title's name is looked up, the card drawn off
//! the screen's thread, and the words written.

use std::rc::Rc;

use base64::Engine as _;
use base64::engine::general_purpose::STANDARD;
use dioxus::prelude::*;
use renar_model_i18n::Lang;
use renar_platform_api::Api;
use renar_platform_links::address;
use renar_share::Art;
use renar_ui_profile::aside;
use renar_ui_shared::{Toasts, Words};

use crate::asked::{Asked, Card, words_of};
use crate::choices::{Choices, Picture};
use crate::send::{art, complain};

/// Which of its names the title goes by.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Name {
    /// The one the app shows, in its language.
    Ours,
    /// The one in the title's own language.
    Original,
    /// The one in another of the app's languages.
    Of(Lang),
}

/// What is sent, once it is made.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Ready {
    /// The whole picture, a PNG.
    pub picture: Option<Vec<u8>>,
    /// A smaller one for the sheet, as the address of an image.
    pub preview: Option<String>,
    /// The words with the link.
    pub text: Option<String>,
}

/// The choices something was made for.
type For = (Choices, Name);

/// What the last choices made, and the choices of now.
#[derive(Clone, Copy, PartialEq)]
pub struct Made {
    last: Resource<Option<(For, Rc<Ready>)>>,
    choices: Signal<Choices>,
    name: Signal<Name>,
}

impl Made {
    /// What to send, or `None` while the picture of a choice just made is still being drawn.
    pub fn ready(self) -> Option<Rc<Ready>> {
        let now = ((self.choices)(), (self.name)());
        let last = self.last.read();
        let (made_for, ready) = last.as_ref()?.as_ref()?;
        (*made_for == now).then(|| ready.clone())
    }
}

/// Makes what `asked` sends for the choices as they are, and again when they change.
pub fn use_made(asked: &Rc<Asked>, choices: Signal<Choices>, name: Signal<Name>) -> Made {
    let paths = asked.about.paths.clone();
    let art = use_resource(move || {
        let paths = paths.clone();
        async move { Rc::new(art(paths).await) }
    });
    let asked = asked.clone();
    let last = use_resource(move || {
        let (asked, wanted) = (asked.clone(), (choices(), name()));
        let art = art.read().clone();
        async move {
            let ready = make(&asked, wanted, art?, name).await?;
            Some((wanted, Rc::new(ready)))
        }
    });
    Made {
        last,
        choices,
        name,
    }
}

/// `asked` as `wanted` has it. `None`, and the reader is told, when it can't be made: a name that can't be looked up
/// puts `name` back on the app's own, which makes it again.
async fn make(asked: &Asked, wanted: For, art: Rc<Art>, mut name: Signal<Name>) -> Option<Ready> {
    let (choices, which) = wanted;
    let Some(called) = look_up(asked, which).await else {
        name.set(Name::Ours);
        return None;
    };
    let linked = asked.about.title_id.filter(|_| choices.link);
    let card = asked.card.clone().ready(called, linked.map(address));
    let text = linked.map(|id| words_of(&card, id));
    let art = match choices.picture {
        Picture::Without => {
            return Some(Ready {
                picture: None,
                preview: None,
                text,
            });
        }
        Picture::Poster => Art {
            backdrop: None,
            poster: art.poster.clone(),
        },
        Picture::Header => Art::clone(&art),
    };
    let (picture, preview) = drawn(card, art).await?;
    Some(Ready {
        picture: Some(picture),
        preview: Some(preview),
        text,
    })
}

/// The name `which` of the title; `None`, with a message, when the server can't say it.
async fn look_up(asked: &Asked, which: Name) -> Option<String> {
    let ours = || asked.card.name().to_owned();
    let lang = match which {
        Name::Ours => return Some(ours()),
        Name::Original => return Some(asked.about.original.clone().unwrap_or_else(ours)),
        Name::Of(lang) => lang,
    };
    let answer = consume_context::<Api>()
        .details(asked.about.title_id?, lang)
        .await;
    match answer {
        Ok(details) => Some(details.title),
        Err(error) => {
            tracing::warn!(%error, "a title's name in another language couldn't be loaded");
            let words = consume_context::<Words>();
            consume_context::<Toasts>().complain(words.error(&error));
            None
        }
    }
}

/// The card as a PNG, and a small one for the sheet.
async fn drawn(card: Card, art: Art) -> Option<(Vec<u8>, String)> {
    let made = aside(move || {
        let picture = card.draw(&art)?;
        let small = STANDARD.encode(renar_share::preview(&picture)?);
        let preview = format!("data:image/jpeg;base64,{small}");
        Ok::<_, renar_share::Error>((picture, preview))
    });
    let failure = match made.await {
        Some(Ok(made)) => return Some(made),
        Some(Err(error)) => error.to_string(),
        None => "the drawing stopped".to_owned(),
    };
    tracing::warn!(error = failure, "a share card couldn't be drawn");
    complain("Could not create share image");
    None
}
