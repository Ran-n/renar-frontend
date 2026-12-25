/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:50:47.219208
+ Revised: 	2026/12/25 02:50:47.219208
*/

//! A day in words.

use jiff::civil::Date;
use renar_model_i18n::{Lang, fill};

/// "05 Jan 2010", with the month and the order of the language.
#[must_use]
pub fn written(day: Date, lang: Lang) -> String {
    let month = match day.month() {
        1 => lang.tr("Jan"),
        2 => lang.tr("Feb"),
        3 => lang.tr("Mar"),
        4 => lang.tr("Apr"),
        5 => lang.tr("May"),
        6 => lang.tr("Jun"),
        7 => lang.tr("Jul"),
        8 => lang.tr("Aug"),
        9 => lang.tr("Sep"),
        10 => lang.tr("Oct"),
        11 => lang.tr("Nov"),
        _ => lang.tr("Dec"),
    };
    let (number, year) = (format!("{:02}", day.day()), day.year().to_string());
    let values = [("day", &*number), ("month", month), ("year", &*year)];
    fill(lang.tr("{day} {month} {year}"), &values)
}

#[cfg(test)]
mod tests {
    use jiff::civil::date;
    use renar_model_i18n::Lang;

    use super::written;

    #[test]
    fn a_day_has_two_digits_and_the_month_s_name() {
        assert_eq!(written(date(2026, 3, 5), Lang::English), "05 Mar 2026");
        assert_eq!(written(date(2026, 12, 25), Lang::English), "25 Dec 2026");
    }
}
