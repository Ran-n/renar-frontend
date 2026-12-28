/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.513372
+ Revised: 	2026/12/28 06:59:46.007303
*/

//! The reader's own lists of titles.

use renar_model_api::{ListDetail, ListItem, ListItemCreate, TitleList};
use renar_model_i18n::Lang;
use reqwest::Method;
use serde::de::DeserializeOwned;
use serde_json::json;

use crate::call::Call;
use crate::{Api, ApiError, Page, TitleRef};

const LISTS: usize = 60;

/// Some of what `call` lists, in pages of `size`, from `from`.
async fn page_of<T: DeserializeOwned>(
    call: Call<'_>,
    size: usize,
    from: usize,
) -> Result<Page<T>, ApiError> {
    let rows: Vec<T> = call.page(size, from).answer().await?;
    let more = rows.len() == size;
    Ok(Page { rows, more })
}

impl Api {
    /// Some of a list the server gives in pages of `size`, from `from`.
    pub(crate) async fn rows<T: DeserializeOwned>(
        &self,
        path: &str,
        size: usize,
        from: usize,
    ) -> Result<Page<T>, ApiError> {
        page_of(self.get(path), size, from).await
    }

    /// As [`Self::rows`], of titles named in `lang`.
    pub(crate) async fn titled_rows<T: DeserializeOwned>(
        &self,
        path: &str,
        lang: Lang,
        (size, from): (usize, usize),
    ) -> Result<Page<T>, ApiError> {
        let call = self.get(path).with("lang", lang.server_code());
        page_of(call, size, from).await
    }

    /// Some of the reader's lists, from `from`, the newest first.
    pub async fn lists(&self, from: usize) -> Result<Page<TitleList>, ApiError> {
        self.rows("/lists", LISTS, from).await
    }

    /// Every list the reader has.
    pub async fn all_lists(&self) -> Result<Vec<TitleList>, ApiError> {
        let mut all = Vec::new();
        loop {
            let page = self.lists(all.len()).await?;
            all.extend(page.rows);
            if !page.more {
                return Ok(all);
            }
        }
    }

    /// A list and what is on it, its titles named in `lang`.
    pub async fn list(&self, list: i64, lang: Lang) -> Result<ListDetail, ApiError> {
        let call = self.get(&format!("/lists/{list}"));
        call.with("lang", lang.server_code()).answer().await
    }

    /// Makes an empty list.
    pub async fn create_list(&self, name: &str) -> Result<TitleList, ApiError> {
        let call = self.call(Method::POST, "/lists");
        call.json(&json!({ "name": name })).answer().await
    }

    /// Gives a list another name.
    pub async fn rename_list(&self, list: i64, name: &str) -> Result<TitleList, ApiError> {
        let call = self.call(Method::PATCH, &format!("/lists/{list}"));
        call.json(&json!({ "name": name })).answer().await
    }

    /// Deletes a list; its titles stay in the library.
    pub async fn delete_list(&self, list: i64) -> Result<(), ApiError> {
        let call = self.call(Method::DELETE, &format!("/lists/{list}"));
        call.done().await
    }

    /// Puts a title on a list.
    pub async fn add_to_list(&self, list: i64, title: &TitleRef) -> Result<ListItem, ApiError> {
        let body = ListItemCreate {
            media_type: title.kind,
            title_id: title.id,
            title: Some(title.name.clone()),
        };
        let call = self.call(Method::POST, &format!("/lists/{list}/items"));
        call.json(&body).answer().await
    }

    /// Takes an item off a list.
    pub async fn remove_from_list(&self, list: i64, item: i64) -> Result<(), ApiError> {
        let call = self.call(Method::DELETE, &format!("/lists/{list}/items/{item}"));
        call.done().await
    }

    /// Puts a list's items in the order of `items`.
    pub async fn reorder_list(&self, list: i64, items: &[i64]) -> Result<ListDetail, ApiError> {
        let call = self.call(Method::PUT, &format!("/lists/{list}/items/reorder"));
        call.json(&json!({ "item_ids": items })).answer().await
    }
}
