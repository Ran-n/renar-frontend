/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:31:05.985664
+ Revised: 	2026/12/29 20:30:00.899290
*/

//! The device's own fonts, for the scripts Poppins doesn't write: Cyrillic, Greek, Japanese, Korean, Chinese and more.
//!
//! No file is opened until a letter is asked for. An opened one is mapped, not read: only the pages a letter needs come
//! into memory, of files of up to 20 MB, and all of it goes when the drawing ends. Nothing here is kept between two.

use std::cell::RefCell;
use std::collections::HashMap;
use std::fs::File;
use std::io::ErrorKind;
use std::path::{Path, PathBuf};
use std::rc::Rc;

use memmap2::Mmap;
use ttf_parser::{Face, GlyphId, Rect, Tag};

use crate::letters::{Han, is_east_asian};

/// How heavy the bold letters are in a font that holds every weight.
const BOLD: f32 = 700.0;

/// A font of the system: its bold file when it has one, its usual one, and which of the fonts in the file it is.
#[derive(Debug)]
pub struct Family {
    bold: Option<&'static str>,
    usual: &'static str,
    index: u32,
}

#[cfg(any(windows, target_os = "android", test))]
const fn family(bold: &'static str, usual: &'static str) -> Family {
    Family {
        bold: Some(bold),
        usual,
        index: 0,
    }
}

/// A font with one file, which may hold every weight; `index` says which one of it.
#[cfg(any(windows, target_os = "android", test))]
const fn single(usual: &'static str, index: u32) -> Family {
    Family {
        bold: None,
        usual,
        index,
    }
}

/// The fonts a system has, in the order a letter is looked for in them.
#[derive(Debug)]
pub struct System {
    /// For what isn't Chinese, Japanese or Korean.
    general: &'static [Family],
    chinese: &'static [Family],
    japanese: &'static [Family],
    korean: &'static [Family],
}

#[cfg(any(windows, test))]
pub static WINDOWS: System = System {
    general: &[
        family("segoeuib.ttf", "segoeui.ttf"),
        single("seguisym.ttf", 0),
        single("sylfaen.ttf", 0),
        family("ebrimabd.ttf", "ebrima.ttf"),
        family("gadugib.ttf", "gadugi.ttf"),
        single("msyi.ttf", 0),
        family("arialbd.ttf", "arial.ttf"),
    ],
    chinese: &[
        family("msyhbd.ttc", "msyh.ttc"),
        family("msjhbd.ttc", "msjh.ttc"),
        single("simsun.ttc", 0),
        single("simsunb.ttf", 0),
    ],
    japanese: &[
        family("YuGothB.ttc", "YuGothM.ttc"),
        family("meiryob.ttc", "meiryo.ttc"),
        single("msgothic.ttc", 0),
    ],
    korean: &[family("malgunbd.ttf", "malgun.ttf")],
};

/// Noto Sans CJK is one file with the shapes of every country, in this order: Japan, Korea, China. Until Android 14 it
/// has one weight; later ones have them all in it, as Roboto has.
#[cfg(any(target_os = "android", test))]
pub static ANDROID: System = System {
    general: &[
        family("Roboto-Bold.ttf", "Roboto-Regular.ttf"),
        single("RobotoStatic-Regular.ttf", 0),
        single("NotoSansSymbols-Regular-Subsetted.ttf", 0),
        single("NotoSansSymbols-Regular-Subsetted2.ttf", 0),
        family("NotoSansArmenian-Bold.ttf", "NotoSansArmenian-VF.ttf"),
        single("NotoSansArmenian-Regular.ttf", 0),
        family("NotoSansGeorgian-Bold.ttf", "NotoSansGeorgian-VF.ttf"),
        single("NotoSansGeorgian-Regular.ttf", 0),
        family("NotoSansEthiopic-Bold.ttf", "NotoSansEthiopic-VF.ttf"),
        single("NotoSansEthiopic-Regular.ttf", 0),
        single("NotoSansCherokee-Regular.ttf", 0),
        single("NotoSansCanadianAboriginal-Regular.ttf", 0),
        single("NotoSansTifinagh-Regular.otf", 0),
        single("NotoSansYi-Regular.ttf", 0),
    ],
    chinese: &[single("NotoSansCJK-Regular.ttc", 2)],
    japanese: &[single("NotoSansCJK-Regular.ttc", 0)],
    korean: &[single("NotoSansCJK-Regular.ttc", 1)],
};

/// How heavy a letter is asked for.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Hash)]
pub enum Heft {
    Usual,
    /// Bold where the font has it.
    Bold,
}

/// One font of a file, at one weight.
#[derive(Debug, Clone, Copy)]
struct Place {
    file: &'static str,
    index: u32,
    heft: Heft,
}

/// A letter as one of the device's fonts has it, in that font's own units.
#[derive(Debug, Clone, Copy)]
pub struct DeviceGlyph {
    place: Place,
    pub id: GlyphId,
    pub advance: u16,
    pub per_em: u16,
    pub bounds: Rect,
}

/// The device's fonts, for one drawing.
pub struct Device {
    fonts: Option<(PathBuf, &'static System)>,
    /// The files opened, by name; `None` for one that isn't there.
    files: RefCell<HashMap<&'static str, Option<Rc<Mmap>>>>,
    /// The letters asked for, by weight and by whose shapes they take.
    found: RefCell<HashMap<(char, Heft, Han), Option<DeviceGlyph>>>,
}

impl Device {
    /// The fonts of the system this copy runs on; none on one whose fonts aren't known.
    pub fn here() -> Self {
        #[cfg(windows)]
        {
            let windows = std::env::var_os("WINDIR").unwrap_or_else(|| r"C:\Windows".into());
            Self::of(Some((Path::new(&windows).join("Fonts"), &WINDOWS)))
        }
        #[cfg(target_os = "android")]
        {
            Self::of(Some((PathBuf::from("/system/fonts"), &ANDROID)))
        }
        #[cfg(not(any(windows, target_os = "android")))]
        {
            Self::of(None)
        }
    }

    fn of(fonts: Option<(PathBuf, &'static System)>) -> Self {
        Self {
            fonts,
            files: RefCell::default(),
            found: RefCell::default(),
        }
    }

    /// The fonts of `system`, in `folder`.
    #[cfg(test)]
    pub fn at(folder: &Path, system: &'static System) -> Self {
        Self::of(Some((folder.to_owned(), system)))
    }

    /// `letter` from the first font that has an outline for it, bold where there is a bold one.
    pub fn letter(&self, letter: char, heft: Heft, han: Han) -> Option<DeviceGlyph> {
        let asked = (letter, heft, han);
        if let Some(known) = self.found.borrow().get(&asked) {
            return *known;
        }
        let found = self.look_for(asked);
        self.found.borrow_mut().insert(asked, found);
        found
    }

    fn look_for(&self, (letter, heft, han): (char, Heft, Han)) -> Option<DeviceGlyph> {
        let (_, system) = self.fonts.as_ref()?;
        let [first, second, third] = match han {
            Han::Chinese => [system.chinese, system.japanese, system.korean],
            Han::Japanese => [system.japanese, system.chinese, system.korean],
            Han::Korean => [system.korean, system.chinese, system.japanese],
        };
        let order = if is_east_asian(letter) {
            [first, second, third, system.general]
        } else {
            [system.general, first, second, third]
        };
        let mut families = order.into_iter().flatten();
        families.find_map(|family| {
            let bold = family.bold.filter(|_| heft == Heft::Bold);
            let files = bold.into_iter().chain([family.usual]);
            files
                .map(|file| Place {
                    file,
                    index: family.index,
                    heft,
                })
                .find_map(|place| self.glyph(letter, place))
        })
    }

    fn glyph(&self, letter: char, place: Place) -> Option<DeviceGlyph> {
        self.with_face(place, |face| {
            let id = face.glyph_index(letter).filter(|id| id.0 != 0)?;
            Some(DeviceGlyph {
                place,
                id,
                advance: face.glyph_hor_advance(id)?,
                per_em: face.units_per_em(),
                // a font of pictures, as those for emoji, has the letter but no outline of it
                bounds: face.glyph_bounding_box(id)?,
            })
        })?
    }

    /// Hands the outline of `glyph`, one that came from here, to `pen`.
    pub fn outline(&self, glyph: &DeviceGlyph, pen: &mut dyn ttf_parser::OutlineBuilder) {
        self.with_face(glyph.place, |face| face.outline_glyph(glyph.id, pen));
    }

    fn with_face<T>(&self, place: Place, ask: impl FnOnce(&Face<'_>) -> T) -> Option<T> {
        let bytes = self.open(place.file)?;
        // reads the tables' places only: about a microsecond
        let mut face = Face::parse(&bytes, place.index).ok()?;
        if place.heft == Heft::Bold {
            // nothing changes in a font with one weight
            let _ = face.set_variation(Tag::from_bytes(b"wght"), BOLD);
        }
        Some(ask(&face))
    }

    fn open(&self, file: &'static str) -> Option<Rc<Mmap>> {
        if let Some(opened) = self.files.borrow().get(file) {
            return opened.clone();
        }
        let (folder, _) = self.fonts.as_ref()?;
        let opened = map(&folder.join(file)).map(Rc::new);
        self.files.borrow_mut().insert(file, opened.clone());
        opened
    }

    /// The names of the files opened so far.
    #[cfg(test)]
    pub fn opened(&self) -> Vec<&'static str> {
        let files = self.files.borrow();
        let there = files.iter().filter(|(_, bytes)| bytes.is_some());
        there.map(|(name, _)| *name).collect()
    }
}

/// The bytes of a system font; `None` when it isn't there, which is usual: not every device has every one.
fn map(path: &Path) -> Option<Mmap> {
    let file = File::open(path);
    #[expect(
        unsafe_code,
        reason = "the system's own fonts, which nobody but the system's updates may write"
    )]
    let mapped = file.and_then(|file| unsafe { Mmap::map(&file) });
    mapped
        .inspect_err(|error| {
            if error.kind() != ErrorKind::NotFound {
                tracing::warn!(%error, path = %path.display(), "a font of the system couldn't be opened");
            }
        })
        .ok()
}
