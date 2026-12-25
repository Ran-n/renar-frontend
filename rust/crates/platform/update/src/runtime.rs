/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:28.347850
+ Revised: 	2026/12/25 14:19:28.347850
*/

//! The one rule that picks this copy's updater.

use renar_platform_api::Api;

use crate::controller::{Device, Feed, Updater};
use crate::feed::forges;
use crate::install::downloads_folder;
use crate::signature::built_in_keys;
use crate::target::{Abi, Build, Kind, VERSION, update_kind};

/// This copy's updater, or `None` for a copy that doesn't update itself: one from a store, one built from source,
/// one for a system without a release file. A phone's asks `api`, the server the reader chose.
#[must_use]
pub fn for_this_copy(api: &Api) -> Option<Updater> {
    let kind = update_kind(Build::this());
    if kind == Kind::None {
        return None;
    }
    let keys = built_in_keys()
        .inspect_err(
            |error| tracing::error!(%error, "a built-in release key is malformed: no updates"),
        )
        .ok()?;
    let Some(folder) = downloads_folder() else {
        tracing::warn!("no folder to keep a download in: the app doesn't update itself");
        return None;
    };
    let feed = match kind {
        Kind::Android(abi) => Feed::Server {
            api: api.clone(),
            device: device(abi),
        },
        Kind::Windows => Feed::Forges {
            client: forge_client()?,
        },
        Kind::None => return None,
    };
    Some(Updater::new(feed, VERSION, folder, keys))
}

fn forge_client() -> Option<reqwest::Client> {
    forges::client()
        .inspect_err(|error| tracing::error!(%error, "no client for the forges: no updates"))
        .ok()
}

fn device(abi: Abi) -> Device {
    Device {
        version: VERSION.to_owned(),
        abi,
        installed_build: installed_build(),
    }
}

/// The build number Android knows the installed copy by; `None` off Android, or when it can't be read.
#[must_use]
pub fn installed_build() -> Option<u64> {
    #[cfg(target_os = "android")]
    {
        crate::install::android::installed_build()
    }
    #[cfg(not(target_os = "android"))]
    {
        None
    }
}
