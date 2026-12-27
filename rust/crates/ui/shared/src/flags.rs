/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:11.220712
+ Revised: 	2026/12/27 04:56:20.929525
*/

//! The languages' flags, drawn here at three by two: a system's own flag signs are letters on Windows.

use renar_model_i18n::Lang;

/// The flag of `lang` as an address a picture can show.
pub const fn flag(lang: Lang) -> &'static str {
    match lang {
        Lang::English => {
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 60 40'%3E%3Cpath fill='%23012169' d='M0 0h60v40H0z'/%3E%3Cpath stroke='%23fff' stroke-width='8' d='M0 0l60 40M60 0L0 40'/%3E%3Cpath stroke='%23c8102e' stroke-width='2.7' d='M0 0l60 40M60 0L0 40'/%3E%3Cpath stroke='%23fff' stroke-width='13.3' d='M30 0v40M0 20h60'/%3E%3Cpath stroke='%23c8102e' stroke-width='8' d='M30 0v40M0 20h60'/%3E%3C/svg%3E"
        }
        Lang::Galician => {
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 750 500'%3E%3Cpath fill='%23fff' d='M0 0h750v500H0z'/%3E%3Cpath fill='%2309c' d='M0 0h120l630 420v80H630L0 80z'/%3E%3C/svg%3E"
        }
        Lang::Portuguese => {
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 60 40'%3E%3Cpath fill='%23da291c' d='M0 0h60v40H0z'/%3E%3Cpath fill='%23046a38' d='M0 0h24v40H0z'/%3E%3Ccircle cx='24' cy='20' r='10' fill='%23ffe900'/%3E%3Cpath fill='%23da291c' d='M17.5 13h13v8a6.5 6.5 0 0 1-13 0z'/%3E%3Cpath fill='%23fff' d='M20 15.5h8V21a4 4 0 0 1-8 0z'/%3E%3Cpath fill='%23002d73' d='M23 16.5h2v2h-2zM23 19.5h2v2h-2zM23 22.5h2v1.5h-2zM20.5 19.5h1.800v2h-1.800zM25.700 19.5h1.800v2h-1.800z'/%3E%3C/svg%3E"
        }
        Lang::Brazilian => {
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 60 40'%3E%3Cpath fill='%23009739' d='M0 0h60v40H0z'/%3E%3Cpath fill='%23fedd00' d='M30 4l25 16-25 16L5 20z'/%3E%3Ccircle cx='30' cy='20' r='8.5' fill='%23012169'/%3E%3Cpath fill='none' stroke='%23fff' stroke-width='1.6' d='M22 17.700c6-.9 11.800.7 16 4.6'/%3E%3C/svg%3E"
        }
        Lang::Spanish => {
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 60 40'%3E%3Cpath fill='%23aa151b' d='M0 0h60v40H0z'/%3E%3Cpath fill='%23f1bf00' d='M0 10h60v20H0z'/%3E%3C/svg%3E"
        }
        Lang::Esperanto => {
            "data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 60 40'%3E%3Cpath fill='%23090' d='M0 0h60v40H0z'/%3E%3Cpath fill='%23fff' d='M0 0h20v20H0z'/%3E%3Cpath fill='%23090' d='M10 2.5l1.700 5.200h5.400l-4.400 3.200 1.700 5.200-4.400-3.200-4.400 3.200 1.700-5.200-4.400-3.200h5.400z'/%3E%3C/svg%3E"
        }
    }
}
