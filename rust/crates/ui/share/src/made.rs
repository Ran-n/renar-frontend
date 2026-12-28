/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/27 06:01:45.471398
+ Revised: 	2026/12/28 09:43:48.647147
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
use crate::grades::SeriesGrades;
use crate::send::{Paths, complain, fetch_backdrop, picture};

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
    /// What the file is called after.
    pub kind: &'static str,
    /// The whole picture, a PNG.
    pub picture: Option<Vec<u8>>,
    /// A smaller one for the sheet, as the address of an image.
    pub preview: Option<String>,
    /// The words with the link.
    pub text: Option<String>,
}

/// The choices something was made for: the last is whose grades a grid has.
type For = (Choices, Name, &'static str);

/// What the reader picks in the sheet.
#[derive(Clone, Copy, PartialEq)]
pub struct Picks {
    pub choices: Signal<Choices>,
    pub name: Signal<Name>,
    /// The key of whose grades the grid has.
    pub whose: Signal<&'static str>,
}

impl Picks {
    /// As they are; the caller runs again when one changes.
    fn now(self) -> For {
        ((self.choices)(), (self.name)(), (self.whose)())
    }
}

/// What came of making it.
#[derive(Debug, Clone, PartialEq, Eq)]
enum Outcome {
    Made(Rc<Ready>),
    /// The reader has been told.
    Failed,
    /// The grades picked couldn't be loaded; those of somebody else may be there.
    Missing,
}

/// What the last choices made, and the choices of now.
#[derive(Clone, Copy, PartialEq)]
pub struct Made {
    /// `None` while something it needs is on its way.
    last: Resource<Option<(For, Outcome)>>,
    picks: Picks,
    grades: Grades,
}

impl Made {
    /// What to send, or `None` while the picture of a choice just made is still being drawn.
    pub fn ready(self) -> Option<Rc<Ready>> {
        match self.outcome()? {
            Outcome::Made(ready) => Some(ready),
            Outcome::Failed | Outcome::Missing => None,
        }
    }

    /// Whether the grades picked couldn't be loaded. [`Self::load_again`] asks for them once more.
    pub fn lacks_grades(self) -> bool {
        self.outcome() == Some(Outcome::Missing)
    }

    /// Asks for the grades again. Those that are there stay.
    pub fn load_again(mut self) {
        self.grades.asking.set(true);
    }

    /// Whether it is still being made, or what it needs is on its way.
    pub fn is_waiting(self) -> bool {
        self.outcome().is_none()
    }

    fn outcome(self) -> Option<Outcome> {
        let now = self.picks.now();
        let last = self.last.read();
        let (made_for, outcome) = last.as_ref()?.as_ref()?;
        (*made_for == now).then(|| outcome.clone())
    }
}

/// Makes what `asked` sends for the choices as they are, and again when they change.
pub fn use_made(asked: &Rc<Asked>, picks: Picks) -> Made {
    let fetched = use_pictures(&asked.about.paths, picks);
    let grades = use_grades(asked, picks);
    let asked = asked.clone();
    let last = use_resource(move || {
        let (asked, wanted) = (asked.clone(), picks.now());
        let art = fetched.art(wanted.0.picture);
        let card = grades.picked_card(&asked, wanted);
        async move {
            let Ok(card) = card? else {
                return Some((wanted, Outcome::Missing));
            };
            let ready = make((&asked, card), wanted, art?, picks.name).await;
            let outcome = ready.map_or(Outcome::Failed, |ready| Outcome::Made(Rc::new(ready)));
            Some((wanted, outcome))
        }
    });
    Made {
        last,
        picks,
        grades,
    }
}

/// The file of a picture that was asked for, unless it couldn't be had.
#[derive(Clone, Default)]
struct Came(Option<Vec<u8>>);

/// A picture; `None` until it has come.
type Fetched = Signal<Option<Came>>;

/// The pictures a card is drawn with, each fetched the first time a choice needs it: a backdrop is large, and most
/// cards go without.
#[derive(Clone, Copy)]
struct Pictures {
    poster: Fetched,
    backdrop: Fetched,
}

const fn needs_poster(picture: Picture) -> bool {
    !matches!(picture, Picture::Without)
}

const fn needs_backdrop(picture: Picture) -> bool {
    matches!(picture, Picture::Header | Picture::Grades)
}

fn use_pictures(paths: &Paths, picks: Picks) -> Pictures {
    let (poster, backdrop) = (paths.poster.clone(), paths.backdrop.clone());
    let shown = move || (picks.choices)().picture;
    Pictures {
        poster: use_fetched(
            move || needs_poster(shown()),
            move || picture(poster.clone()),
        ),
        backdrop: use_fetched(
            move || needs_backdrop(shown()),
            move || fetch_backdrop(backdrop.clone()),
        ),
    }
}

/// What `fetch` answers, asked the first time it is `needed`.
fn use_fetched<F: Future<Output = Option<Vec<u8>>> + 'static>(
    needed: impl Fn() -> bool + 'static,
    fetch: impl Fn() -> F + 'static,
) -> Fetched {
    let mut came = use_signal(|| None);
    let needed = use_memo(needed);
    use_resource(move || {
        let fetching = (needed() && came.peek().is_none()).then(&fetch);
        async move {
            if let Some(fetching) = fetching {
                came.set(Some(Came(fetching.await)));
            }
        }
    });
    came
}

impl Pictures {
    /// The ones a card with `picture` is drawn with; `None` while one is on its way. The caller runs again when it came.
    fn art(self, picture: Picture) -> Option<Art> {
        let of = |needed: bool, came: Fetched| {
            if needed {
                came()
            } else {
                Some(Came::default())
            }
        };
        Some(Art {
            poster: of(needs_poster(picture), self.poster)?.0,
            backdrop: of(needs_backdrop(picture), self.backdrop)?.0,
        })
    }
}

/// The series' grades, as far as they came.
#[derive(Clone, Copy, PartialEq)]
struct Grades {
    /// `None` until they were loaded once. Whose grades aren't in it couldn't be had.
    came: Signal<Option<Rc<SeriesGrades>>>,
    /// They are being asked for, or are the next time the grid is picked.
    asking: Signal<bool>,
}

/// The grades picked couldn't be had.
struct Missing;

/// The series' grades, loaded the first time their grid is picked. When none of it can be had the reader is told, and the
/// picture is the poster again.
fn use_grades(asked: &Rc<Asked>, picks: Picks) -> Grades {
    let mut choices = picks.choices;
    let mut grades = Grades {
        came: use_signal(|| None),
        asking: use_signal(|| true),
    };
    let wanted = use_memo(move || choices().picture == Picture::Grades);
    let asked = asked.clone();
    use_resource(move || {
        let is_needed = wanted() && (grades.asking)();
        let of = asked.grades.clone().filter(|_| is_needed);
        async move {
            let Some(of) = of else { return };
            let came = of.load().await;
            if came.is_none() {
                complain("Could not load episode grades");
            }
            if came.is_some() || grades.came.peek().is_some() {
                grades.take(came.unwrap_or_default());
                return;
            }
            let poster = choices.peek().with_picture(Picture::Poster);
            choices.set(poster);
        }
    });
    grades
}

impl Grades {
    /// Takes over `new`; what isn't in it stays as it was.
    fn take(&mut self, new: SeriesGrades) {
        let before = self.came.peek().clone();
        let mut all = before.map_or_else(SeriesGrades::new, Rc::unwrap_or_clone);
        all.extend(new);
        self.came.set(Some(Rc::new(all)));
        self.asking.set(false);
    }

    /// The card the picks ask for; `None` while the grades of a grid are on their way.
    fn picked_card(self, asked: &Asked, (choices, _, whose): For) -> Option<Result<Card, Missing>> {
        if choices.picture != Picture::Grades {
            return Some(Ok(asked.card.clone()));
        }
        let came = self.came.read();
        let picked = came.as_ref().and_then(|came| came.get(whose));
        match picked.cloned() {
            Some((card, seasons)) => Some(Ok(Card::Grades(card, seasons))),
            None if (self.asking)() => None,
            None => Some(Err(Missing)),
        }
    }
}

/// `card` of `asked` as the picks have it. `None`, and the reader is told, when it can't be made: a name that can't be looked up
/// puts `name` back on the app's own, which makes it again.
async fn make(
    (asked, card): (&Asked, Card),
    (choices, which, _): For,
    art: Art,
    mut name: Signal<Name>,
) -> Option<Ready> {
    let kind = card.kind();
    let Some(called) = look_up(asked, which).await else {
        name.set(Name::Ours);
        return None;
    };
    let linked = asked.about.title_id.filter(|_| choices.link);
    let card = card.ready(called, linked.map(address));
    let text = linked.map(|id| words_of(&card, id));
    if choices.picture == Picture::Without {
        return Some(Ready {
            kind,
            picture: None,
            preview: None,
            text,
        });
    }
    let translated = asked.about.translated.clone();
    let (picture, preview) = drawn(card, translated, art).await?;
    Some(Ready {
        kind,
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

/// The card as a PNG, and a small one for the sheet. A name that can't be written gives way to the `translated` one.
async fn drawn(card: Card, translated: String, art: Art) -> Option<(Vec<u8>, String)> {
    let made = aside(move || {
        let picture = card.written(translated, renar_share::writes).draw(&art)?;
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

#[cfg(test)]
mod tests;
