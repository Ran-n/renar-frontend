/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/28 09:31:06.111133
+ Revised: 	2026/12/28 09:33:17.290409
*/

//! Kinds of letters: those that are never drawn, those that can't be drawn one by one, those a line may break between,
//! and whose shapes the Chinese characters take. `font` finds the letters themselves.

/// Whose shapes the characters that Chinese and Japanese share are drawn with.
#[derive(Debug, Clone, Copy, Default, PartialEq, Eq, Hash)]
pub enum Han {
    /// The Chinese ones, which are read by the most: also for a text that doesn't tell.
    #[default]
    Chinese,
    Japanese,
    Korean,
}

/// The common characters that only Japan writes so: in the first level of JIS X 0208, and neither in GB 2312 nor in
/// Big5. A title without kana or any of them, as "東京物語", takes the Chinese shapes, which read as well.
const ONLY_JAPANESE: &str = "\
    両乗亀亜仏仮価侭値倶倹働兎児円冨冴処凧凪剣剤剰労効勅勧勲匁匂単厳収呉呑呪咲唖啓喰営噛噺嚢団囲図圏圧堺\
    塀塁塩増壊壌壱売壷変奨妬姉姫娯嬢宍実寛対専尭峠峯嶋巌巣巻帯帰庁広廃廻廼弐弾従徳徴応恵悩悪惣懐戦戯戸戻\
    払抜択拝拠拡挙挿捜掲掻揺摂撃撹斉斎晩暁暦曽杢枠査柾栂栃栄栢桜桝桟梶梼椀椙椛検楕楳楽榊様樋権樫欝歓歩歯\
    歳歴殻毎気氷汚沢浄涙涜渇済渉渋渓満溌滝潅瀞瀬焔焼犠狛猟獣瑠産畑畠畳疎痩発皐県砕砿硲碁稲穂穏穐穣窓竃竜\
    竪笹箆篭籾粂粋粛粧経絵絶継続総緑縁縄縦繊繋繍聡聴脇脳臓舎舗舘艶苅荘菓蔵薗薫薬蛍蝋蝿衆袴裏覇覚覧観訳説\
    読諌謡譲讃讐賎賛贋転軽辺辻込逓遅遡郷酔醗醤醸釈鈎鉄鉢鉱銭鋭鋲鋳錬録鑓関閲闘陥険隠隣隷雑雫霊靭韮頚頬頴\
    頼顔顕駄駅駆駈騒験騨髄髪鮎鯵鰐鰯鴎鴫鴬鶏鹸麹麺麿黒黙齢";

impl Han {
    /// What the texts of one card tell: kana is Japanese, hangul Korean, and so on.
    pub fn of(texts: &[&str]) -> Self {
        let any = |of: fn(char) -> bool| texts.iter().any(|text| text.chars().any(of));
        if any(is_kana) {
            Self::Japanese
        } else if any(is_hangul) {
            Self::Korean
        } else if any(|letter| ONLY_JAPANESE.contains(letter)) {
            Self::Japanese
        } else {
            Self::Chinese
        }
    }
}

/// Not the middle dot between them, "・", which Chinese puts in foreign names too.
const fn is_kana(letter: char) -> bool {
    matches!(letter, '\u{3041}'..='\u{30fa}' | '\u{30fc}'..='\u{30ff}' | '\u{31f0}'..='\u{31ff}' | '\u{ff66}'..='\u{ff9f}')
}

const fn is_hangul(letter: char) -> bool {
    matches!(letter, '\u{1100}'..='\u{11ff}' | '\u{3131}'..='\u{318e}' | '\u{ac00}'..='\u{d7af}')
}

/// Whether `letter` is one of those Chinese and Japanese are written with, their punctuation too: set without spaces,
/// a line breaks between any two of them.
pub const fn is_ideographic(letter: char) -> bool {
    matches!(letter,
        '\u{2e80}'..='\u{312f}' | '\u{3190}'..='\u{a4cf}' | '\u{f900}'..='\u{faff}' | '\u{fe30}'..='\u{fe4f}'
        | '\u{ff01}'..='\u{ff9f}' | '\u{20000}'..='\u{3ffff}')
}

/// Whether the fonts for Chinese, Japanese or Korean are the ones to look for `letter` in.
pub const fn is_east_asian(letter: char) -> bool {
    is_ideographic(letter) || is_hangul(letter)
}

/// What never starts a line: closing marks, small kana and what lengthens the letter before.
const NEVER_FIRST: &str = "、。，．・：；？！゛゜ヽヾゝゞ々ー’”）〕］｝〉》」』】〙〗〟｠»…‥–〜～ぁぃぅぇぉっゃゅょゎゕゖァィゥェォッャュョヮヵヶ,.!?:;)]}%‼⁇⁈⁉";
/// What never ends one: opening marks.
const NEVER_LAST: &str = "‘“（〔［｛〈《「『【〘〖〝｟«([{¿¡";

/// Whether a line may break between `before` and `after`, two letters without a space between them.
pub fn may_break(before: char, after: char) -> bool {
    (is_ideographic(before) || is_ideographic(after))
        && !NEVER_FIRST.contains(after)
        && !NEVER_LAST.contains(before)
}

/// Whether `letter` has nothing to show by itself: joiners, variation selectors, marks of direction, the hyphen that
/// shows only at a line's end, and an emoji's skin colour or half of a flag.
pub const fn is_unseen(letter: char) -> bool {
    matches!(letter,
        '\u{ad}' | '\u{34f}' | '\u{61c}' | '\u{115f}'..='\u{1160}' | '\u{17b4}'..='\u{17b5}'
        | '\u{180b}'..='\u{180f}' | '\u{200b}'..='\u{200f}' | '\u{202a}'..='\u{202e}' | '\u{2060}'..='\u{206f}'
        | '\u{3164}' | '\u{fe00}'..='\u{fe0f}' | '\u{feff}' | '\u{ffa0}' | '\u{fff0}'..='\u{fffd}'
        | '\u{1f1e6}'..='\u{1f1ff}' | '\u{1f3fb}'..='\u{1f3ff}' | '\u{e0000}'..='\u{e0fff}')
}

/// Whether `letter` is a mark that goes over or under the one before it. It is drawn only as part of a letter that has
/// it built in: placed by itself it would stand beside.
pub const fn is_mark(letter: char) -> bool {
    matches!(letter,
        '\u{300}'..='\u{36f}' | '\u{483}'..='\u{489}' | '\u{135d}'..='\u{135f}' | '\u{1ab0}'..='\u{1aff}'
        | '\u{1dc0}'..='\u{1dff}' | '\u{20d0}'..='\u{20ff}' | '\u{2cef}'..='\u{2cf1}' | '\u{2de0}'..='\u{2dff}'
        | '\u{302a}'..='\u{302f}' | '\u{3099}'..='\u{309a}' | '\u{a66f}'..='\u{a67d}' | '\u{fe20}'..='\u{fe2f}')
}

/// Whether `letter` may be part of a longer one: a mark, or a piece of a Korean syllable.
pub const fn is_part(letter: char) -> bool {
    is_mark(letter) || matches!(letter, '\u{1100}'..='\u{11ff}')
}

/// Whether `letter` belongs to a script that isn't written one letter after the other from left to right: Hebrew and
/// Arabic run the other way, and in Arabic, the scripts of India, Thai and others the letters change with their
/// neighbours. One by one they would be wrong, so they are not drawn (BACKLOG.md, B70).
pub const fn needs_shaping(letter: char) -> bool {
    matches!(letter,
        '\u{590}'..='\u{109f}' | '\u{1100}'..='\u{11ff}' | '\u{1700}'..='\u{18af}' | '\u{1900}'..='\u{1cff}'
        | '\u{a800}'..='\u{aaff}' | '\u{abc0}'..='\u{abff}' | '\u{d7b0}'..='\u{d7ff}' | '\u{fb1d}'..='\u{fdff}'
        | '\u{fe70}'..='\u{fefe}' | '\u{10800}'..='\u{11fff}' | '\u{1e800}'..='\u{1efff}')
}

#[cfg(test)]
mod tests {
    use super::{Han, may_break};

    #[test]
    fn a_card_s_own_words_tell_whose_characters_it_has() {
        assert_eq!(Han::of(&["東京", "千と千尋の神隠し"]), Han::Japanese);
        assert_eq!(Han::of(&["乱", "戦場"]), Han::Japanese);
        assert_eq!(Han::of(&["기생충 半地下"]), Han::Korean);
        assert_eq!(Han::of(&["霸王别姬"]), Han::Chinese);
        assert_eq!(Han::of(&["Winter"]), Han::Chinese);
    }

    #[test]
    fn a_line_breaks_between_characters_but_not_before_what_closes() {
        assert!(may_break('千', 'と') && may_break('話', 'A') && may_break('A', '話'));
        assert!(!may_break('君', '。') && !may_break('「', '君') && !may_break('ゼ', 'ー'));
        assert!(!may_break('a', 'b') && !may_break('기', '생') && !may_break('д', 'а'));
    }
}
