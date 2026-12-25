/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:47.082929
+ Revised: 	2026/12/24 23:08:47.082929
*/

//! One table per language, each sorted by the English wording.

mod eo;
mod es;
mod gl;
mod pt;

pub use eo::EO;
pub use es::ES;
pub use gl::GL;
pub use pt::PT;
