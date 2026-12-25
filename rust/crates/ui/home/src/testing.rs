/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:30.284586
+ Revised: 	2026/12/25 02:50:30.284586
*/

//! Made-up entries for the tests.

use renar_model_api::Entry;
use serde_json::{Value, json};

/// An entry under way with `fields` laid over it.
pub fn entry(fields: &Value) -> Entry {
    let mut whole = json!({
        "id": 1, "media_type": "tv_show", "title_id": 2, "title": "Winter Meridian",
        "display_title": "Winter Meridian", "status": "watching", "episodes_watched": 0, "is_favorite": false,
        "created_at": "2026-12-24T20:00:00Z", "updated_at": "2026-12-24T20:00:00Z"
    });
    let whole_fields = whole.as_object_mut().expect("an object");
    for (name, value) in fields.as_object().expect("an object") {
        whole_fields.insert(name.clone(), value.clone());
    }
    serde_json::from_value(whole).expect("a library entry")
}
