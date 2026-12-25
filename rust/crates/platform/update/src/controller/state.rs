/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:26.975832
+ Revised: 	2026/12/25 14:19:26.975832
*/

//! What the screens see of the updater, and where it asks.

use std::path::PathBuf;
use std::time::SystemTime;

use renar_platform_api::Api;
use reqwest::Client;

use crate::feed::Notice;
use crate::feed::backend::Device;
use crate::release::Offer;

/// How far an update is.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Default)]
pub enum State {
    /// No newer version known.
    #[default]
    Idle,
    /// A newer version known, not downloaded.
    Available,
    /// Being downloaded.
    Downloading,
    /// The verified file is on disk, waiting for the installer.
    Ready,
    /// Handed to the installer, which waits for the app to close (a computer's copy).
    Installing,
}

/// What the screens draw.
#[derive(Debug, Clone, PartialEq, Eq, Default)]
pub struct Snapshot {
    /// How far the update is.
    pub state: State,
    /// The version that runs.
    pub current: String,
    /// The update on offer.
    pub offer: Option<Offer>,
    /// How much of it is downloaded.
    pub percent: u8,
    /// The verified file.
    pub file: Option<PathBuf>,
    /// What to say when there is nothing to download.
    pub notice: Option<Notice>,
    /// The newest version the feed named, when it is newer than this copy.
    pub newest: Option<String>,
    /// When the feed last answered.
    pub answered: Option<SystemTime>,
}

/// Where this copy asks for releases.
#[derive(Clone)]
pub enum Feed {
    /// The reader's own server: a phone.
    Server {
        /// The server, as every other request reaches it.
        api: Api,
        /// The phone's copy.
        device: Device,
    },
    /// GitHub and GitLab: a computer.
    Forges {
        /// The updater's own client.
        client: Client,
    },
}
