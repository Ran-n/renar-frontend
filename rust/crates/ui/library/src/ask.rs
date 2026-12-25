/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.648379
+ Revised: 	2026/12/25 02:50:30.648379
*/

//! Asking the server for the shelf, a page or several at a time.

use futures_util::{StreamExt, TryStreamExt, stream};
use renar_model_api::Entry;
use renar_model_i18n::Lang;
use renar_platform_api::{Api, ApiError, LibraryFilter, Page, Span};

use crate::rows::{Row, joined};

/// Pages asked for together when several are open.
const AT_ONCE: usize = 6;

/// What to ask the server for.
pub struct Ask {
    /// The server.
    pub api: Api,
    /// Which titles.
    pub filter: LibraryFilter,
    /// The language of their names.
    pub lang: Lang,
    /// How many at a time.
    pub size: usize,
}

impl Ask {
    /// At most `size` entries, from `from`.
    pub async fn page(&self, from: usize, size: usize) -> Result<Page<Entry>, ApiError> {
        let span = Span { from, size };
        self.api.library(&self.filter, self.lang, span).await
    }

    /// As many pages as hold `open` entries, at least one.
    pub async fn pages(&self, open: usize) -> Result<Page<Row>, ApiError> {
        let pages = self.pages_of(self.size, open).await?;
        let first = pages.first().filter(|page| page.more);
        match first.map(|page| page.rows.len()) {
            // the server allows this account fewer at a time than were asked for
            Some(allowed) if allowed < self.size && allowed < open => {
                Ok(joined(self.pages_of(allowed, open).await?, allowed))
            }
            _ => Ok(joined(pages, self.size)),
        }
    }

    async fn pages_of(&self, size: usize, open: usize) -> Result<Vec<Page<Entry>>, ApiError> {
        let starts = (0..open.max(1)).step_by(size);
        stream::iter(starts.map(|from| self.page(from, size)))
            .buffered(AT_ONCE)
            .try_collect()
            .await
    }
}
