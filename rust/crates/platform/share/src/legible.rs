/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:31:06.052082
+ Revised: 	2026/12/28 09:33:17.257090
*/

//! What is left of a text once the letters no font has are taken out of it, as emoji are: no box in their place, no
//! two spaces where one stood, and never nothing at all.

use icu_normalizer::ComposingNormalizerBorrowed;

use crate::font::Fonts;
use crate::letters::{Han, is_part};

/// What a text is written as when none of it can be.
const NOTHING_LEFT: &str = "…";
/// Holds several emoji together as one: what comes after it is a part of the first.
const JOINER: char = '\u{200d}';
/// What stands against the word before it: a letter taken out in between leaves no space either.
const CLOSING: &str = ",.!?:;)]}…";

/// A text as it can be written.
#[derive(Debug, PartialEq, Eq)]
struct Legible {
    text: String,
    /// Whether it lost a letter or a digit of its words, and not just an emoji or a mark.
    lost_words: bool,
}

/// The letters of a text that stay, one after the other.
#[derive(Default)]
struct Kept {
    text: String,
    /// Something was taken out since the last letter that stayed.
    is_after_gap: bool,
}

impl Kept {
    fn push(&mut self, letter: char) {
        if std::mem::take(&mut self.is_after_gap) && self.text.ends_with(' ') {
            if letter == ' ' {
                return;
            }
            if CLOSING.contains(letter) {
                self.text.pop();
            }
        }
        self.text.push(letter);
    }
}

impl Fonts {
    /// Takes out of the `texts` of one card what can't be written, and settles from all of them whose shapes their
    /// Chinese characters take.
    pub fn settle<const N: usize>(&self, texts: [&mut String; N]) {
        let words = texts.each_ref().map(|text| text.as_str());
        self.set_han(Han::of(&words));
        for text in texts {
            if !self.has_all(text) {
                *text = self.legible(text).text;
            }
        }
    }

    /// Whether every word of `text` can be written.
    pub fn writes(&self, text: &str) -> bool {
        if self.has_all(text) {
            return true;
        }
        self.set_han(Han::of(&[text]));
        let legible = self.legible(text);
        !legible.lost_words && legible.text != NOTHING_LEFT
    }

    /// Whether the typeface itself has all of it, as it does for nearly every text; then there is nothing to do.
    fn has_all(&self, text: &str) -> bool {
        let has = |letter: char| letter == '\n' || self.has_own(letter);
        text.chars().all(has)
    }

    fn legible(&self, text: &str) -> Legible {
        // a letter and the mark over it, or the pieces of a Korean syllable, are one letter where there is one
        let whole = if text.contains(is_part) {
            ComposingNormalizerBorrowed::new_nfc().normalize(text)
        } else {
            text.into()
        };
        let (mut kept, mut lost_words, mut before) = (Kept::default(), false, None);
        for letter in whole.chars() {
            let is_joined = before.replace(letter) == Some(JOINER) && !letter.is_alphanumeric();
            if letter.is_whitespace() {
                kept.push(' ');
            } else if !is_joined && self.has(letter) {
                kept.push(letter);
            } else {
                kept.is_after_gap = true;
                lost_words |= letter.is_alphanumeric();
            }
        }
        let left = kept.text.trim();
        let is_gone = says_something(&whole) && !says_something(left);
        let text = if is_gone { NOTHING_LEFT } else { left };
        Legible {
            text: text.to_owned(),
            lost_words,
        }
    }
}

/// Whether `text` has more than spaces and punctuation.
fn says_something(text: &str) -> bool {
    text.chars()
        .any(|letter| !letter.is_whitespace() && !letter.is_ascii_punctuation())
}
