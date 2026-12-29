/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/29 20:30:04.174240
+ Revised: 	2026/12/29 20:30:04.174240
*/

//! A browser's store is written at once, on the page's one thread: nothing is ever on its way.

/// Does `work`, a write to the store.
pub fn later(work: impl FnOnce() + Send + 'static) {
    work();
}

/// Every write asked for so far is done.
pub fn settle() {}
