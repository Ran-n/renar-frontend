/*
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/12/25 02:17:09.456504
+ Revised: 	2026/12/25 02:17:09.456504
*/

//! What people type for a name, an address and a code, as the server wants it.

/// An address without any whitespace: none has one, and some keyboards add a space after every full stop.
pub fn address(typed: &str) -> String {
    typed.split_whitespace().collect()
}

/// What "Username or email" sends: an address loses every space, a username only its ends ("ana lopez" and "analopez"
/// are two accounts).
pub fn sign_in_name(typed: &str) -> String {
    if typed.contains('@') {
        address(typed)
    } else {
        typed.trim().to_owned()
    }
}

/// A code without the spaces a pasted or grouped one has.
pub fn code(typed: &str) -> String {
    address(typed)
}

#[cfg(test)]
mod tests {
    use super::{code, sign_in_name};

    #[test]
    fn an_address_loses_every_space_and_a_name_only_its_ends() {
        assert_eq!(
            sign_in_name(" ana. lopez@example.org "),
            "ana.lopez@example.org"
        );
        assert_eq!(sign_in_name(" ana lopez "), "ana lopez");
        assert_eq!(code("123 456"), "123456");
    }
}
