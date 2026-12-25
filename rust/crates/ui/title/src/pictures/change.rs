/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.766103
+ Revised: 	2026/12/25 02:50:46.766103
*/

//! Sending the picture that was picked.

use base64::Engine;
use base64::engine::general_purpose::STANDARD;
use dioxus::prelude::*;
use renar_model_api::{Artwork, EpisodeCustomStill, EpisodeStill};
use renar_platform_api::{Api, ApiError, ArtworkKind, EpisodeRef, NewPicture, PictureOf};
use renar_ui_profile::{IMAGES, aside, pick_file};
use renar_ui_talk::is_over;
use renar_ui_watch::change;

use super::Frame;
use super::texts::Texts;
use crate::history::Spot;
use crate::page::{Answer, Page, use_this_page, words};

/// What the reader picked.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Pick {
    /// Their own, in base64.
    File(String),
    /// One of the catalog's, by its id.
    Official(String),
    /// The catalog's own choice again.
    Default,
}

impl Pick {
    fn picture(self) -> Option<NewPicture> {
        match self {
            Self::File(file) => Some(NewPicture::File(file)),
            Self::Official(id) => Some(NewPicture::Artwork(id)),
            Self::Default => None,
        }
    }
}

/// The dialog's state.
#[derive(Clone, Copy, PartialEq)]
pub struct Picking {
    pub page: Page,
    pub frame: Frame,
    pub art: Signal<Answer<Vec<Artwork>>>,
    /// Why the last pick wasn't taken.
    pub problem: Signal<String>,
    pub busy: Signal<bool>,
}

/// A dialog for `frame`, already asking for the catalog's pictures.
pub fn use_picking(frame: Frame) -> Picking {
    let picking = Picking {
        page: use_this_page(),
        frame,
        art: use_signal(|| Answer::Waiting),
        problem: use_signal(String::new),
        busy: use_signal(|| false),
    };
    use_future(move || picking.load());
    picking
}

impl Picking {
    async fn load(mut self) {
        let Some(title) = self.page.title_id() else {
            return;
        };
        let api = consume_context::<Api>();
        let art = match self.frame {
            Frame::Poster => api.artwork(title, ArtworkKind::Poster).await,
            Frame::Backdrop => api.artwork(title, ArtworkKind::Backdrop).await,
            Frame::Still((season, episode)) => {
                api.episode_artwork(EpisodeRef {
                    of: title,
                    season,
                    episode,
                })
                .await
            }
        };
        if let Some(art) = Answer::read(art, "the catalog's pictures") {
            self.art.set(art);
        }
    }

    /// Closes the dialog, unless a picture is on its way.
    pub fn close(self) {
        if !*self.busy.peek() {
            self.page.close();
        }
    }

    /// The catalog's id of the picture in use, when it was picked among them.
    pub fn current(self) -> Option<String> {
        let entry = self.page.entry.read();
        match self.frame {
            Frame::Poster => entry.as_ref()?.custom_poster_artwork_id.clone(),
            Frame::Backdrop => entry.as_ref()?.custom_backdrop_artwork_id.clone(),
            Frame::Still(spot) => self
                .page
                .history
                .read()
                .came()?
                .still(spot)?
                .still_artwork_id
                .clone(),
        }
    }

    /// Whether the picture in use was picked by the reader.
    pub fn has_own(self) -> bool {
        let entry = self.page.entry.read();
        match self.frame {
            Frame::Poster => entry
                .as_ref()
                .is_some_and(|entry| entry.custom_poster_url.is_some()),
            Frame::Backdrop => entry
                .as_ref()
                .is_some_and(|entry| entry.custom_backdrop_url.is_some()),
            Frame::Still(spot) => {
                let history = self.page.history.read();
                history
                    .came()
                    .is_some_and(|history| history.still(spot).is_some())
            }
        }
    }

    /// Lets the reader pick a file of their own and sends it.
    pub fn upload(mut self) {
        if *self.busy.peek() {
            return;
        }
        spawn(async move {
            self.problem.set(String::new());
            match pick_file(&IMAGES, words()).await {
                Ok(Some(file)) => {
                    self.busy.set(true);
                    let text = aside(move || STANDARD.encode(file.bytes)).await;
                    self.busy.set(false);
                    match text {
                        Some(text) => self.apply(Pick::File(text)),
                        None => self
                            .problem
                            .set(words().tr("Could not read that file").to_owned()),
                    }
                }
                Ok(None) => self.problem.set(words().tr("No file selected").to_owned()),
                Err(refused) => self.problem.set(refused),
            }
        });
    }

    /// Sends `pick` and closes the dialog, or says why it wasn't taken.
    pub fn apply(mut self, pick: Pick) {
        let Some(entry) = self.page.entry_id().filter(|_| !*self.busy.peek()) else {
            return;
        };
        self.busy.set(true);
        self.problem.set(String::new());
        spawn(async move {
            let done = self.send(entry, pick).await;
            self.busy.set(false);
            match done {
                Ok(()) => {
                    self.page.say(words().tr(Texts::of(self.frame).done));
                    self.page.close();
                }
                Err(error) if is_over(&error) => {}
                Err(error) => self.problem.set(words().error(&error)),
            }
        });
    }

    async fn send(mut self, entry: i64, pick: Pick) -> Result<(), ApiError> {
        let of = match self.frame {
            Frame::Poster => PictureOf::Poster(entry),
            Frame::Backdrop => PictureOf::Backdrop(entry),
            Frame::Still(spot) => return self.send_still(entry, (spot, pick)).await,
        };
        let changed = change(entry, move |api| async move {
            match pick.picture() {
                Some(picture) => api.set_picture(of, picture).await,
                None => api.clear_picture(of).await,
            }
        });
        let changed = changed.await?;
        self.page.entry.set(Some(changed));
        Ok(())
    }

    async fn send_still(self, entry: i64, (spot, pick): (Spot, Pick)) -> Result<(), ApiError> {
        let (season, episode) = spot;
        let of = EpisodeRef {
            of: entry,
            season,
            episode,
        };
        let still = change(entry, move |api| async move {
            match pick.picture() {
                Some(picture) => api.set_still(of, picture).await,
                None => api.clear_still(of).await,
            }
        });
        let EpisodeStill {
            still_url,
            still_artwork_id,
        } = still.await?;
        self.page.edit(|history| {
            history
                .stills
                .retain(|still| (still.season, still.episode) != spot);
            let new = still_url.map(|still_url| EpisodeCustomStill {
                season,
                episode,
                still_url,
                still_artwork_id,
            });
            history.stills.extend(new);
        });
        Ok(())
    }
}
