/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:42.671290
+ Revised: 	2026/12/25 02:50:42.671290
*/

//! Where the diary is read from.

use dioxus::prelude::*;
use renar_model_api::DiaryEntry;
use renar_platform_api::{Api, ApiError, Page};
use renar_ui_shared::Words;

use super::filter::Filter;
use crate::Source;

/// The watches the filter lets through.
#[derive(Clone, Copy, PartialEq)]
pub struct Watches(pub Signal<Filter>);

impl Source for Watches {
    type Row = DiaryEntry;
    const SIZE: usize = 50;

    async fn page(self, from: usize) -> Result<Page<DiaryEntry>, ApiError> {
        let (api, lang) = (consume_context::<Api>(), consume_context::<Words>().lang());
        let asked = self.0.peek().asked();
        api.diary(&asked, lang, from / Self::SIZE + 1).await
    }

    fn id(_: &DiaryEntry) -> Option<i64> {
        None // a watch has no number, and the same film can be there twice
    }
}
