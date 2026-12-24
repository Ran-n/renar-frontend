/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 21:32:08.014500
+ Revised: 	2026/12/24 23:00:21.689624
*/

//! Platforms without a store: every call says so.

use crate::VaultError;

pub fn load(_name: &str) -> Result<Option<String>, VaultError> {
    Err(VaultError::Unsupported)
}

pub fn save(_name: &str, _value: &str) -> Result<(), VaultError> {
    Err(VaultError::Unsupported)
}

pub fn forget(_name: &str) -> Result<(), VaultError> {
    Err(VaultError::Unsupported)
}
