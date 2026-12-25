/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:43.817685
+ Revised: 	2026/12/25 02:50:43.817685
*/

//! The order a reader likes discussions in, kept for each account under the Flet app's key.

use dioxus::prelude::*;
use renar_platform_api::Order;
use renar_platform_settings::Settings;
use renar_ui_shared::Account;

const KEY: &str = "renar.comments.sort";

fn key(reader: Option<i64>) -> String {
    reader.map_or_else(|| KEY.to_owned(), |reader| format!("{KEY}.{reader}"))
}

fn read(settings: &Settings, reader: Option<i64>) -> Order {
    let saved = settings.get::<String>(&key(reader));
    if saved.as_deref() == Some(Order::OldestFirst.wire()) {
        Order::OldestFirst
    } else {
        Order::NewestFirst
    }
}

fn reader() -> Option<i64> {
    consume_context::<Account>().now().map(|user| user.id)
}

/// The saved order, or the newest first.
pub fn saved() -> Order {
    read(&consume_context::<Settings>(), reader())
}

/// Remembers `order`.
pub fn save(order: Order) {
    consume_context::<Settings>().set(&key(reader()), &order.wire());
}

/// The other order.
pub const fn other(order: Order) -> Order {
    match order {
        Order::NewestFirst => Order::OldestFirst,
        Order::OldestFirst => Order::NewestFirst,
    }
}

#[cfg(test)]
mod tests {
    use renar_platform_api::Order;
    use renar_platform_settings::Settings;

    use super::{key, read};

    #[test]
    fn each_account_has_its_order_and_anything_else_is_the_newest_first() {
        let settings = Settings::default();
        settings.set(&key(Some(1)), &"asc");
        settings.set(&key(Some(2)), &"sideways");
        assert_eq!(read(&settings, Some(1)), Order::OldestFirst);
        assert_eq!(read(&settings, Some(2)), Order::NewestFirst);
        assert_eq!(read(&settings, None), Order::NewestFirst);
    }
}
