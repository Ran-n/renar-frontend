/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/24 23:08:47.082929
+ Revised: 	2026/12/26 00:30:49.057162
*/

//! One table per language, each sorted by the English wording.

mod eo;
mod es;
mod gl;
mod pt;
mod pt_br;

pub use eo::EO;
pub use es::ES;
pub use gl::GL;
pub use pt::PT;
pub use pt_br::PT_BR;
