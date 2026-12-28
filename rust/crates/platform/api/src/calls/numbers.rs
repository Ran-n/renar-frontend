/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.671147
+ Revised: 	2026/12/28 06:59:46.065886
*/

//! What the reader's watching adds up to, and what comes next.

use jiff::civil::Date;
use renar_model_api::{
    DiaryEntry, DiaryKind, Kind, Ranking, RankingMetric, Stats, Status, UpcomingItem,
};
use renar_model_i18n::Lang;

use crate::{Api, ApiError, Page};

/// Upcoming is drawn whole, so it is read in the largest pages the server gives.
const UPCOMING: usize = 500;
const DIARY: usize = 50;

/// Which watches the diary lists. The days are the reader's own: each offset, in minutes east of UTC, is their clock's
/// at the midnight that opens `since` and at the one that closes `until`, which differ when the clocks changed between.
#[derive(Debug, Clone, Default, PartialEq, Eq)]
pub struct DiaryFilter {
    /// Only these.
    pub kind: Option<DiaryKind>,
    /// From this day on.
    pub since: Option<Date>,
    /// Up to this day, itself too.
    pub until: Option<Date>,
    /// The clock at the start.
    pub offset: Option<i32>,
    /// The clock at the end.
    pub offset_until: Option<i32>,
}

/// Which releases Upcoming lists.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq)]
pub struct UpcomingFilter {
    /// Only of titles with this status.
    pub status: Option<Status>,
    /// Only of this kind.
    pub kind: Option<Kind>,
}

impl Api {
    /// The reader's statistics, with days as their clock counts them (`offset`, minutes east of UTC).
    pub async fn stats(&self, offset: Option<i32>) -> Result<Stats, ApiError> {
        let call = self.get("/stats").maybe("utc_offset", offset);
        call.answer().await
    }

    /// Where the reader stands among everyone, by `metric` or the server's first.
    pub async fn ranking(&self, metric: Option<&str>) -> Result<Ranking, ApiError> {
        let call = self.get("/stats/ranking").maybe("metric", metric);
        call.answer().await
    }

    /// What there is a ranking of.
    pub async fn ranking_metrics(&self) -> Result<Vec<RankingMetric>, ApiError> {
        self.get("/stats/ranking/metrics").answer().await
    }

    /// Page `page` (the first is 1) of the reader's watches, the newest first.
    pub async fn diary(
        &self,
        filter: &DiaryFilter,
        lang: Lang,
        page: usize,
    ) -> Result<Page<DiaryEntry>, ApiError> {
        let rows: Vec<_> = self
            .get("/diary")
            .with("page", page)
            .with("page_size", DIARY)
            .maybe("type", filter.kind.map(DiaryKind::wire))
            .maybe("from", filter.since)
            .maybe("to", filter.until)
            .with("lang", lang.server_code())
            .maybe("utc_offset", filter.offset)
            .maybe("utc_offset_to", filter.offset_until)
            .answer()
            .await?;
        let more = rows.len() == DIARY;
        Ok(Page { rows, more })
    }

    /// Everything in the library still to come, the soonest first.
    pub async fn upcoming(
        &self,
        filter: UpcomingFilter,
        lang: Lang,
    ) -> Result<Vec<UpcomingItem>, ApiError> {
        let mut all = Vec::new();
        loop {
            let call = self
                .get("/upcoming")
                .with("lang", lang.server_code())
                .maybe("status_filter", filter.status.map(Status::wire))
                .maybe("media_type", filter.kind.map(Kind::wire));
            let page: Vec<_> = call.page(UPCOMING, all.len()).answer().await?;
            let last = page.len() < UPCOMING;
            all.extend(page);
            if last {
                return Ok(all);
            }
        }
    }

    /// The last `size` releases before the day `before` (today when it is `None`), the newest first.
    pub async fn already_out(
        &self,
        filter: UpcomingFilter,
        lang: Lang,
        (before, size): (Option<&str>, usize),
    ) -> Result<Vec<UpcomingItem>, ApiError> {
        self.get("/upcoming/history")
            .with("limit", size)
            .with("lang", lang.server_code())
            .maybe("status_filter", filter.status.map(Status::wire))
            .maybe("media_type", filter.kind.map(Kind::wire))
            .maybe("before", before)
            .answer()
            .await
    }
}
