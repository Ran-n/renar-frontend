/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:28.794654
+ Revised: 	2026/12/25 02:50:28.794654
*/

//! What an ISBN is, so a slip of the finger never costs a request. The server checks the same.

/// How a book's barcode starts.
const BOOKS: [&str; 2] = ["978", "979"];

/// The ISBN-13 that `text` names, hyphens and spaces allowed, or what is wrong with it as a text to translate.
pub fn isbn13(text: &str) -> Result<String, &'static str> {
    let text: String = text
        .chars()
        .filter(|sign| !matches!(sign, ' ' | '-' | '\t'))
        .collect();
    if text.is_empty() {
        return Err("Type the ISBN");
    }
    let digits = digits(&text.to_uppercase()).unwrap_or_default();
    match digits.len() {
        10 if is_isbn10(&digits) => Ok(from_isbn10(&digits)),
        13 if is_isbn13(&digits) => Ok(written(&digits)),
        _ => Err("Not a valid ISBN"),
    }
}

/// Whether a barcode is a book's.
pub fn is_book(code: &str) -> bool {
    let plain = code.len() == 13 && code.bytes().all(|sign| sign.is_ascii_digit());
    plain && BOOKS.iter().any(|start| code.starts_with(start))
}

/// The value of each sign; an ISBN-10 can end in X, which is ten.
fn digits(text: &str) -> Option<Vec<u32>> {
    let last = text.chars().count().checked_sub(1)?;
    let value = |(at, sign): (usize, char)| match sign {
        'X' if at == last => Some(10),
        _ => sign.to_digit(10),
    };
    text.chars().enumerate().map(value).collect()
}

fn is_isbn10(digits: &[u32]) -> bool {
    let sum: u32 = (1..=10)
        .rev()
        .zip(digits)
        .map(|(weight, digit)| weight * digit)
        .sum();
    sum.is_multiple_of(11)
}

fn is_isbn13(digits: &[u32]) -> bool {
    digits.iter().all(|&digit| digit < 10) && weighed(digits).is_multiple_of(10)
}

/// The digits added up with the weights 1 and 3 in turn, as an ISBN-13 is checked.
fn weighed(digits: &[u32]) -> u32 {
    [1, 3]
        .into_iter()
        .cycle()
        .zip(digits)
        .map(|(weight, digit)| weight * digit)
        .sum()
}

fn from_isbn10(digits: &[u32]) -> String {
    let mut all = vec![9, 7, 8];
    all.extend(&digits[..9]);
    all.push((10 - weighed(&all) % 10) % 10);
    written(&all)
}

fn written(digits: &[u32]) -> String {
    digits.iter().map(ToString::to_string).collect()
}

#[cfg(test)]
mod tests {
    use super::{is_book, isbn13};

    #[test]
    fn an_isbn_is_read_with_or_without_hyphens() {
        for text in ["9780306406157", "978-0-306-40615-7", " 978 0306406157\t"] {
            assert_eq!(isbn13(text).as_deref(), Ok("9780306406157"), "{text}");
        }
    }

    #[test]
    fn an_isbn_of_ten_becomes_one_of_thirteen() {
        assert_eq!(isbn13("0-306-40615-2").as_deref(), Ok("9780306406157"));
        assert_eq!(isbn13("080442957x").as_deref(), Ok("9780804429573"));
    }

    #[test]
    fn a_slip_is_told_from_an_empty_field() {
        assert_eq!(isbn13(" - "), Err("Type the ISBN"));
        for wrong in [
            "9780306406158",
            "0306406153",
            "X306406152",
            "978030640615X",
            "97803064",
            "abc",
            "978030640615\u{b2}",
        ] {
            assert_eq!(isbn13(wrong), Err("Not a valid ISBN"), "{wrong}");
        }
    }

    #[test]
    fn only_a_book_s_barcode_starts_with_978_or_979() {
        assert!(is_book("9780306406157") && is_book("9791000000000"));
        for other in ["4006381333931", "978030640615", "978030640615a"] {
            assert!(!is_book(other), "{other}");
        }
    }
}
