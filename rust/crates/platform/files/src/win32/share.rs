/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 13:57:07.990017
+ Revised: 	2026/12/27 06:01:47.107195
*/

//! Windows 10's and 11's share sheet, the one the Flet app opened. It asks for what is shared once it is open, and is
//! answered from a thread of its own.

mod cards;

use std::cell::RefCell;
use std::path::Path;

use renar_platform_settings::cache_folder;
use windows::ApplicationModel::DataTransfer::{
    DataPackage, DataRequest, DataRequestedEventArgs, DataTransferManager,
};
use windows::Foundation::TypedEventHandler;
use windows::Storage::{IStorageItem, StorageFile};
use windows::Win32::Foundation::{E_HANDLE, HWND, LPARAM};
use windows::Win32::System::Threading::GetCurrentThreadId;
use windows::Win32::UI::Shell::IDataTransferManagerInterop;
use windows::Win32::UI::WindowsAndMessaging::{
    EnumThreadWindows, GW_OWNER, GetWindow, IsWindowVisible,
};
use windows::core::{BOOL, Error, HSTRING, Interface, factory};
use windows_collections::IIterable;

use super::refused;
use crate::{FileError, Shared};

thread_local! {
    /// Who answers the sheet now: the next share takes its place, or the sheet would be answered twice.
    static ANSWERING: RefCell<Option<(DataTransferManager, i64)>> = const { RefCell::new(None) };
}

pub fn share(shared: &Shared, _kind: &str) -> Result<(), FileError> {
    open(shared.clone()).map_err(refused)
}

#[expect(
    unsafe_code,
    reason = "the sheet is asked for over `window`, one of this thread's own"
)]
fn open(shared: Shared) -> Result<(), Error> {
    let window = own_window().ok_or_else(|| Error::new(E_HANDLE, "no window on this thread"))?;
    let sheet = factory::<DataTransferManager, IDataTransferManagerInterop>()?;
    let manager: DataTransferManager = unsafe { sheet.GetForWindow(window) }?;
    let answer =
        TypedEventHandler::<DataTransferManager, DataRequestedEventArgs>::new(move |_, asked| {
            hand_over(&asked.ok()?.Request()?, shared.clone())
        });
    let token = manager.DataRequested(&answer)?;
    let before = ANSWERING.replace(Some((manager, token)));
    if let Some((manager, token)) = before {
        manager.RemoveDataRequested(token)?;
    }
    unsafe { sheet.ShowShareUIForWindow(window) }
}

/// The app's window: the one this thread has on screen that belongs to no other.
#[expect(
    unsafe_code,
    reason = "`found` outlives the call that `look` writes it from, and the windows are only asked about"
)]
fn own_window() -> Option<HWND> {
    unsafe extern "system" fn look(window: HWND, found: LPARAM) -> BOOL {
        unsafe {
            let own = IsWindowVisible(window).as_bool() && GetWindow(window, GW_OWNER).is_err();
            if own {
                *(found.0 as *mut HWND) = window;
            }
            BOOL::from(!own) // whether to go on looking
        }
    }

    let mut found = HWND::default();
    let _ = unsafe {
        EnumThreadWindows(
            GetCurrentThreadId(),
            Some(look),
            LPARAM(&raw mut found as isize),
        )
    };
    (!found.is_invalid()).then_some(found)
}

/// Answers the sheet, which waits until the file is on the disk.
fn hand_over(request: &DataRequest, shared: Shared) -> Result<(), Error> {
    let package = request.Data()?;
    package.Properties()?.SetTitle(&title_of(&shared))?;
    if let Some(text) = &shared.text {
        package.SetText(&HSTRING::from(text))?;
    }
    let Some(file) = shared.file else {
        return Ok(());
    };
    let waiting = request.GetDeferral()?;
    std::thread::spawn(move || {
        // without a file in it, the sheet itself says that there is nothing to share
        if let Err(error) = fill(&package, &file) {
            tracing::warn!(%error, "a file couldn't be handed to the share sheet");
        }
        if let Err(error) = waiting.Complete() {
            tracing::warn!(%error, "the share sheet is gone");
        }
    });
    Ok(())
}

/// What the sheet calls it, which it can't do without: the words' first line, or the file's name.
fn title_of(shared: &Shared) -> HSTRING {
    let line = shared.text.as_deref().and_then(|text| text.lines().next());
    let name = shared.file.as_ref().map(|file| Path::new(&file.name));
    let name = name.and_then(Path::file_stem).unwrap_or_default();
    line.map_or_else(|| HSTRING::from(name), HSTRING::from)
}

fn fill(package: &DataPackage, file: &crate::File) -> Result<(), FileError> {
    let folder = cache_folder().unwrap_or_else(std::env::temp_dir);
    let path = cards::keep(&folder.join("share"), file).map_err(refused)?;
    put_in(package, &path).map_err(refused)
}

fn put_in(package: &DataPackage, path: &Path) -> Result<(), Error> {
    let stored = StorageFile::GetFileFromPathAsync(&HSTRING::from(path))?.get()?;
    let item: IStorageItem = stored.cast()?;
    package.SetStorageItemsReadOnly(&IIterable::<IStorageItem>::from(vec![Some(item)]))
}
