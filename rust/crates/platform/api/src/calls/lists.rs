/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.513372
+ Revised: 	2026/12/25 00:06:39.513372
*/

//! The reader's own lists of titles.

use renar_model_api::{ListDetail, ListItem, ListItemCreate, TitleList};
use reqwest::Method;
use serde::de::DeserializeOwned;
use serde_json::json;

use crate::{Api, ApiError, Page, TitleRef};

const LISTS: usize = 60;

impl Api {
    /// Some of a list the server gives in pages of `size`, from `from`.
    pub(crate) async fn rows<T: DeserializeOwned>(
        &self,
        path: &str,
        size: usize,
        from: usize,
    ) -> Result<Page<T>, ApiError> {
        let rows: Vec<T> = self.get(path).page(size, from).answer().await?;
        let more = rows.len() == size;
        Ok(Page { rows, more })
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

    /// A list and what is on it.
    pub async fn list(&self, list: i64) -> Result<ListDetail, ApiError> {
        self.get(&format!("/lists/{list}")).answer().await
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
