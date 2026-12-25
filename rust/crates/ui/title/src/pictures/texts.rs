/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:46.803282
+ Revised: 	2026/12/25 02:50:46.803282
*/

//! What the dialog says of each kind of picture.

use super::Frame;

/// The texts of one kind of picture, all to be translated.
pub struct Texts {
    /// The dialog's title without premium.
    pub locked: &'static str,
    pub why: &'static str,
    pub change: &'static str,
    pub done: &'static str,
    pub restore: &'static str,
    pub official: &'static str,
    pub none: &'static str,
    pub failed: &'static str,
}

impl Texts {
    pub const fn of(frame: Frame) -> &'static Self {
        match frame {
            Frame::Poster => &POSTER,
            Frame::Backdrop => &BACKDROP,
            Frame::Still(_) => &STILL,
        }
    }
}

const POSTER: Texts = Texts {
    locked: "Custom posters",
    why: "Changing posters is a premium feature.",
    change: "Change poster",
    done: "Poster updated",
    restore: "Use default poster",
    official: "Official posters",
    none: "No alternate posters found",
    failed: "Could not load posters",
};

const BACKDROP: Texts = Texts {
    locked: "Custom backdrops",
    why: "Changing backdrops is a premium feature.",
    change: "Change backdrop",
    done: "Backdrop updated",
    restore: "Use default backdrop",
    official: "Official backdrops",
    none: "No alternate backdrops found",
    failed: "Could not load backdrops",
};

const STILL: Texts = Texts {
    locked: "Custom episode stills",
    why: "Changing episode stills is a premium feature.",
    change: "Change episode still",
    done: "Episode still updated",
    restore: "Use default still",
    official: "Official stills",
    none: "No alternate stills found",
    failed: "Could not load stills",
};
