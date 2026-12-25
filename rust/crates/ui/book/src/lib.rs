/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:27.210339
+ Revised: 	2026/12/25 02:50:27.210339
*/

//! A book's page: the book, how far the reader is, their edition, and what others say of it.

mod activity;
mod editions;
mod facts;
mod notes;
mod number;
mod on_screen;
mod owned;
mod page;
mod saves;
mod status;
mod store;
#[cfg(test)]
mod testing;
mod typed;

pub use page::BookPage;

/// This crate's part of the stylesheet.
pub const STYLES: &str = include_str!("styles.css");
