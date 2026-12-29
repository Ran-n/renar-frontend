/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 20:30:03.775086
+ Revised: 	2026/12/29 21:51:38.143876
*/

//! Files in a browser: its file picker, a download in place of "save as" and of the share sheet, and its clipboard.

use std::path::Path;

use wasm_bindgen::{JsCast, JsValue};
use wasm_bindgen_futures::JsFuture;
use wasm_bindgen_futures::js_sys::{Array, Promise, Uint8Array};
use web_sys::{Blob, BlobPropertyBag, Document, HtmlAnchorElement, HtmlInputElement, Url, window};

use crate::{File, FileError, Saved, Shared};

#[expect(clippy::needless_pass_by_value, reason = "what `map_err` hands over")]
fn refused(error: JsValue) -> FileError {
    FileError::System(format!("{error:?}"))
}

fn page() -> Result<Document, FileError> {
    let page = window().and_then(|window| window.document());
    page.ok_or_else(|| FileError::System("there is no page".into()))
}

/// Asks the browser's picker, which must be opened by the reader's own press. Closing it answers `None`.
pub async fn pick(kinds: &[&str], limit: usize) -> Result<Option<File>, FileError> {
    let input: HtmlInputElement = page()?
        .create_element("input")
        .map_err(refused)?
        .unchecked_into();
    input.set_type("file");
    input.set_accept(&kinds.join(","));
    let ended = Promise::new(&mut |done, _| {
        input.set_onchange(Some(&done));
        input.set_oncancel(Some(&done));
    });
    input.click();
    JsFuture::from(ended).await.map_err(refused)?;
    let Some(picked) = input.files().and_then(|files| files.get(0)) else {
        return Ok(None);
    };
    #[expect(clippy::cast_precision_loss, reason = "limits are far below 2^52")]
    if picked.size() > limit as f64 {
        return Err(FileError::TooLarge(limit));
    }
    let bytes = JsFuture::from(picked.array_buffer())
        .await
        .map_err(refused)?;
    Ok(Some(File {
        name: picked.name(),
        bytes: Uint8Array::new(&bytes).to_vec(),
    }))
}

/// Hands `bytes` to the browser as a download named `name`; the browser decides where it goes.
///
/// # Errors
/// [`FileError`] when the browser refuses.
pub fn download(name: &str, bytes: &[u8], kind: &str) -> Result<Saved, FileError> {
    let parts = Array::of1(&Uint8Array::from(bytes));
    let typed = BlobPropertyBag::new();
    typed.set_type(kind);
    let blob = Blob::new_with_u8_array_sequence_and_options(&parts, &typed).map_err(refused)?;
    let address = Url::create_object_url_with_blob(&blob).map_err(refused)?;
    let link: HtmlAnchorElement = page()?
        .create_element("a")
        .map_err(refused)?
        .unchecked_into();
    link.set_href(&address);
    link.set_download(name);
    link.click();
    // the browser reads the address after the press has been handled
    wasm_bindgen_futures::spawn_local(async move {
        renar_platform_time::sleep(std::time::Duration::from_mins(1)).await;
        drop(Url::revoke_object_url(&address));
    });
    Ok(Saved::Done)
}

#[expect(
    clippy::unused_async,
    reason = "the same call as Android's, which waits"
)]
pub async fn save(_file: &Path, _name: &str, _kind: &str) -> Result<Saved, FileError> {
    // a browser has no files of the app's to copy: `download` takes the bytes
    Err(FileError::Unsupported)
}

pub async fn copied_text() -> Result<Option<String>, FileError> {
    let clipboard = window().map(|window| window.navigator().clipboard());
    let clipboard = clipboard.ok_or_else(|| FileError::System("there is no page".into()))?;
    let text = JsFuture::from(clipboard.read_text())
        .await
        .map_err(refused)?;
    Ok(text.as_string().filter(|text| !text.is_empty()))
}

/// A file is downloaded; words alone are copied.
pub fn share(shared: &Shared, kind: &str) -> Result<(), FileError> {
    if let Some(file) = &shared.file {
        download(&file.name, &file.bytes, kind)?;
    }
    if let Some(text) = &shared.text {
        let clipboard = window().map(|window| window.navigator().clipboard());
        let clipboard = clipboard.ok_or_else(|| FileError::System("there is no page".into()))?;
        let written = clipboard.write_text(text);
        wasm_bindgen_futures::spawn_local(async move {
            if let Err(error) = JsFuture::from(written).await {
                tracing::warn!(?error, "the words to share couldn't be copied");
            }
        });
    }
    Ok(())
}
