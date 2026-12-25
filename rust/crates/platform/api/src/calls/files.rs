/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 00:06:39.342009
+ Revised: 	2026/12/25 14:19:33.587192
*/

//! What comes in and out as a file: imports, the reader's data, and the app's own updates.

use std::time::Duration;

use percent_encoding::percent_decode_str;
use renar_model_api::{AppRelease, ExportStatus, ImportSource, ImportStatus};
use reqwest::Method;
use reqwest::header::RANGE;
use reqwest::multipart::{Form, Part};

use crate::call::found;
use crate::{Api, ApiError};

/// The longest a release's file may take to arrive, in place of the few seconds every other answer gets.
const RELEASE_FILE: Duration = Duration::from_mins(30);

/// What an export without a readable name is saved as.
const EXPORT: &str = "renar-export.7z";

/// A file from the server.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct Download {
    /// Its name, never a path.
    pub name: String,
    /// What it holds.
    pub bytes: Vec<u8>,
}

impl Api {
    /// The apps and sites a library can be imported from.
    pub async fn import_sources(&self) -> Result<Vec<ImportSource>, ApiError> {
        self.get("/import/sources").answer().await
    }

    /// Starts importing a file. `source` is what the reader says it is; the server refuses one that is something else.
    pub async fn import(
        &self,
        name: String,
        bytes: Vec<u8>,
        source: Option<String>,
    ) -> Result<(), ApiError> {
        let form = Form::new().part("file", Part::bytes(bytes).file_name(name));
        let form = match source {
            Some(source) => form.text("claimed_kind", source),
            None => form,
        };
        self.call(Method::POST, "/import").upload(form).done().await
    }

    /// How far the import is.
    pub async fn import_status(&self) -> Result<ImportStatus, ApiError> {
        self.get("/import/status").answer().await
    }

    /// Asks for a copy of all the reader's data.
    pub async fn request_export(&self) -> Result<(), ApiError> {
        self.call(Method::POST, "/export/data").done().await
    }

    /// Whether the copy is ready.
    pub async fn export_status(&self) -> Result<ExportStatus, ApiError> {
        self.get("/export/data/status").answer().await
    }

    /// The copy.
    pub async fn download_export(&self) -> Result<Download, ApiError> {
        let answer = self.get("/export/data/download").raw().await?;
        let name = answer
            .header("content-disposition")
            .and_then(attachment_name);
        Ok(Download {
            name: name.unwrap_or_else(|| EXPORT.to_owned()),
            bytes: answer.body,
        })
    }

    /// The newest app for `platform` (`android-arm64-v8a`…), or `None` when there is none.
    pub async fn latest_release(&self, platform: &str) -> Result<Option<AppRelease>, ApiError> {
        let call = self.get("/app-releases/latest").with("platform", platform);
        found(call.answer().await)
    }

    /// Where a release's file is.
    #[must_use]
    pub fn release_address(&self, release: &AppRelease) -> String {
        self.file_address(&release.download_url)
    }

    /// The whole address of `address`: a path of the server's own gets the server's address before it, any other
    /// address stays as it is.
    #[must_use]
    pub fn file_address(&self, address: &str) -> String {
        if address.starts_with('/') {
            format!("{}{address}", self.address())
        } else {
            address.to_owned()
        }
    }

    /// Asks for the release file at `address` from byte `from` on, and answers as soon as the first of it is there:
    /// the caller reads the rest piece by piece. It goes through the app's one client, so to the same server and
    /// with the same certificates as every other request, and without the session: the file is public.
    ///
    /// # Errors
    /// The request couldn't be sent, or went to a plain-http address.
    pub async fn release_file(
        &self,
        address: &str,
        from: u64,
    ) -> reqwest::Result<reqwest::Response> {
        let mut request = self.http().get(address).timeout(RELEASE_FILE);
        if from > 0 {
            request = request.header(RANGE, format!("bytes={from}-"));
        }
        request.send().await
    }
}

/// The file name in a `Content-Disposition` header, without any folders. `filename*`, which can hold any letter, wins
/// over the plain one (RFC 6266).
fn attachment_name(header: &str) -> Option<String> {
    let value = |wanted: &str| {
        header.split(';').find_map(|part| {
            let (name, value) = part.split_once('=')?;
            let named = name.trim().eq_ignore_ascii_case(wanted);
            named.then(|| value.trim().trim_matches('"'))
        })
    };
    let encoded = value("filename*").and_then(|value| value.splitn(3, '\'').nth(2));
    let name = match encoded {
        Some(encoded) => percent_decode_str(encoded).decode_utf8_lossy().into_owned(),
        None => value("filename")?.to_owned(),
    };
    let name = name.rsplit(['/', '\\']).next()?;
    (!matches!(name, "" | "." | "..")).then(|| name.to_owned())
}

#[cfg(test)]
mod tests {
    use super::attachment_name;

    #[test]
    fn a_file_name_is_read_without_its_folders() {
        for (header, name) in [
            (r#"attachment; filename="export.7z""#, Some("export.7z")),
            (
                "attachment; filename=plain.7z; filename*=UTF-8''c%C3%B3pia.7z",
                Some("cópia.7z"),
            ),
            (r#"attachment; filename="../../etc/passwd""#, Some("passwd")),
            (
                "attachment; filename*=UTF-8''..%5C..%5Cevil.exe",
                Some("evil.exe"),
            ),
            (r#"attachment; filename="..""#, None),
            ("attachment", None),
        ] {
            assert_eq!(attachment_name(header).as_deref(), name, "{header}");
        }
    }
}
