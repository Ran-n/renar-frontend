/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 14:19:27.355354
+ Revised: 	2026/12/25 14:19:27.355354
*/

//! The phone's feed: the newest release the reader's own server has for this CPU, and whether it may be offered.

use renar_model_api::AppRelease;
use renar_platform_api::{Api, ApiError};

use super::{Checked, Notice};
use crate::release::{Offer, Refusal, refusal_of};
use crate::signature::PublicKey;
use crate::signature::minisign::{Statement, check_statement};
use crate::target::{Abi, apk_name};
use crate::version::{installs_over, is_newer};

/// The phone's copy, as far as an update cares.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Device {
    /// The version that runs.
    pub version: String,
    /// The CPU its file is for.
    pub abi: Abi,
    /// The build number Android knows the installed copy by, when it could be read.
    pub installed_build: Option<u64>,
}

/// The newest release the server has for `abi`, or `None` when it has none. It works without a session: the app may
/// update before anyone signs in.
///
/// # Errors
/// [`ApiError`] when the server couldn't be asked.
pub async fn latest(api: &Api, abi: Abi) -> Result<Option<AppRelease>, ApiError> {
    api.latest_release(&abi.platform()).await
}

/// What the server's answer means for `device`: the offer when the release is newer, may be downloaded, is signed
/// by one of `keys` as this version's file for this CPU, and Android would put it over the installed copy.
#[must_use]
pub fn judge(release: Option<&AppRelease>, device: &Device, keys: &[PublicKey]) -> Checked {
    let Some(release) = release.filter(|release| is_newer(&release.version, &device.version))
    else {
        return Checked::default();
    };
    let newest = Some(release.version.clone());
    if let Some(refusal) = refusal_of(release) {
        tracing::error!(version = %release.version, ?refusal, "a newer release is not offered");
        let notice = match refusal {
            Refusal::TooLarge => Some(Notice::ReleaseTooLarge),
            Refusal::NotHttps => Some(Notice::ReleaseNotHttps),
            Refusal::Malformed => None,
        };
        return Checked {
            offer: None,
            notice,
            newest,
        };
    }
    let offer = offer_of(release, device, keys);
    Checked {
        offer,
        notice: None,
        newest,
    }
}

fn offer_of(release: &AppRelease, device: &Device, keys: &[PublicKey]) -> Option<Offer> {
    let file = apk_name(&release.version, device.abi);
    let statement = Statement {
        version: release.version.clone(),
        file: file.clone(),
        blake3: release.blake3.clone(),
    };
    let Some(signature) = release.signature.as_deref() else {
        tracing::warn!(version = %release.version, "update not offered: the server sent no release signature");
        return None;
    };
    if let Err(problem) = check_statement(signature, &statement, keys) {
        tracing::warn!(version = %release.version, %problem, "update not offered");
        return None;
    }
    if !installs_over(&release.version, device.abi, device.installed_build) {
        let installed = device.installed_build;
        tracing::warn!(version = %release.version, ?installed, "update not offered: its build number isn't higher");
        return None;
    }
    Some(Offer {
        version: release.version.clone(),
        file,
        size: u64::try_from(release.size_bytes).ok(),
        sha256: Some(release.sha256.to_lowercase()),
        blake3: release.blake3.to_lowercase(),
        signature: signature.to_owned(),
        address: release.download_url.clone(),
        notes: release
            .notes
            .clone()
            .filter(|notes| !notes.trim().is_empty()),
    })
}

#[cfg(test)]
mod tests;
