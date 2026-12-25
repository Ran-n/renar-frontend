/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.198328
+ Revised: 	2026/12/25 02:50:28.198328
*/

//! What the screen shows of an import.

use renar_model_api::{ImportSource, ImportStatus};

use super::result::Summary;

/// Which apps' files can be imported.
#[derive(Debug, Clone, PartialEq)]
pub enum Offered {
    /// The server hasn't said yet.
    Waiting,
    /// Why it isn't known.
    Failed(String),
    /// These.
    Ready(Vec<ImportSource>),
}

/// What the screen is about now.
#[derive(Debug, Clone, PartialEq)]
pub enum Phase {
    /// Choosing the source and the file.
    Picking,
    /// The file is on its way.
    Sending,
    /// The server is at it.
    Running(ImportStatus),
    /// Everything is in.
    Complete {
        /// The kind of file it was.
        kind: String,
        /// The server's numbers.
        summary: Summary,
    },
}

/// The line under the button.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum Line {
    /// None.
    Nothing,
    /// How it goes.
    News(&'static str),
    /// What went wrong.
    Wrong(String),
}
