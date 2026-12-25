/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:48.059909
+ Revised: 	2026/12/25 02:50:48.059909
*/

//! The platforms, asked for once while the app runs, and the ones this reader has used on this device.

use std::cell::RefCell;
use std::rc::Rc;

use dioxus::prelude::*;
use renar_model_api::StreamingProvider;
use renar_platform_api::{Api, ApiError};
use renar_platform_settings::Settings;
use renar_ui_shared::Account;

use super::services::countries;

/// The Flet app's key; the reader's id follows it.
const USED: &str = "renar.watch_places";
/// Enough for anyone's services; the rest follow in the server's order.
const MOST: usize = 12;

/// The platforms, in the server's order.
pub type Services = Rc<Vec<StreamingProvider>>;

/// The platforms once they have come, shared by every screen.
#[derive(Clone, Default)]
pub struct Known(Rc<RefCell<Option<Services>>>);

impl Known {
    /// Those that came already.
    pub fn now(&self) -> Option<Services> {
        self.0.borrow().clone()
    }

    /// The platforms, from the server the first time. A list the server couldn't complete isn't kept, so the next
    /// opening asks again.
    pub async fn ask(&self) -> Result<Services, ApiError> {
        if let Some(services) = self.now() {
            return Ok(services);
        }
        let api = consume_context::<Api>();
        let platforms = api.platforms(&device_countries().await).await?;
        let services = Rc::new(platforms.services);
        if platforms.complete {
            *self.0.borrow_mut() = Some(services.clone());
        }
        Ok(services)
    }
}

/// None when the device can't tell: the platforms then keep their general order.
async fn device_countries() -> Vec<String> {
    let languages = document::eval("return Array.from(navigator.languages || []);")
        .join::<Vec<String>>()
        .await;
    match languages {
        Ok(languages) => countries(&languages),
        Err(error) => {
            tracing::warn!(%error, "the device's languages couldn't be read");
            Vec::new()
        }
    }
}

fn key() -> String {
    let user = consume_context::<Account>().now();
    user.map_or_else(|| USED.to_owned(), |user| format!("{USED}.{}", user.id))
}

/// The platforms this reader used on this device, the last one first.
pub fn used() -> Vec<i64> {
    let saved = consume_context::<Settings>().get::<String>(&key());
    saved.map(|saved| read(&saved)).unwrap_or_default()
}

/// Puts `platform` first among the used ones.
pub fn note_used(platform: i64) {
    let ids = with(platform, used());
    // a list inside a text, as the Flet app left it
    let text = serde_json::to_string(&ids).expect("numbers are plain data");
    consume_context::<Settings>().set(&key(), &text);
}

fn read(saved: &str) -> Vec<i64> {
    let mut ids: Vec<i64> = serde_json::from_str(saved).unwrap_or_else(|error| {
        tracing::warn!(%error, "the platforms used before can't be read; starting afresh");
        Vec::new()
    });
    ids.truncate(MOST);
    ids
}

fn with(platform: i64, mut ids: Vec<i64>) -> Vec<i64> {
    ids.retain(|id| *id != platform);
    ids.insert(0, platform);
    ids.truncate(MOST);
    ids
}

#[cfg(test)]
mod tests {
    use super::{MOST, read, with};

    #[test]
    fn a_platform_used_again_comes_first_once() {
        assert_eq!(with(3, vec![1, 3, 2]), [3, 1, 2]);
        assert_eq!(with(0, (1..=20).collect()).len(), MOST);
    }

    #[test]
    fn a_damaged_list_starts_afresh() {
        assert_eq!(read("[8, 9]"), [8, 9]);
        assert!(read("{\"8\"").is_empty());
        assert!(read("\"8\"").is_empty());
    }
}
