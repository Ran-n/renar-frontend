/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.259890
+ Revised: 	2026/12/25 14:19:28.259890
*/

//! Renar's in-app updater, without a screen, so every rule is tested without one: which copy this is ([`target`]),
//! how versions and Android build numbers compare ([`version`]), the release keys and signatures ([`signature`]),
//! what a feed may offer ([`release`], [`feed`]), the download that goes on where it stopped ([`download`]), whether
//! the file is the signed one ([`verify`]), handing it to the system ([`install`]), and the state the screens draw
//! ([`Updater`]).
//!
//! A phone asks the server the reader chose, as every other request does; only a computer's copy asks the forges.

mod controller;
pub mod download;
pub mod feed;
pub mod install;
pub mod release;
mod runtime;
pub mod signature;
pub mod target;
pub mod verify;
pub mod version;

pub use controller::{CHECK_TTL, Checked, Device, Feed, Notice, Snapshot, State, Updater};
pub use download::Outcome;
pub use install::Handed;
pub use release::Offer;
pub use runtime::{for_this_copy, installed_build};
