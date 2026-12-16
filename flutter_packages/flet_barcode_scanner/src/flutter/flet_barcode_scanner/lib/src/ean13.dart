/// The ISBN-13 a scanned code names, or null when it isn't a book barcode.
///
/// A book's barcode is an EAN-13 whose first three digits are 978 or 979 (the ISBN "Bookland" prefixes).
/// Anything else, including a code with letters or another length, is not a book.
String? bookIsbnOf(String? code) {
  if (code == null) return null;
  final digits = code.trim();
  if (!RegExp(r'^\d{13}$').hasMatch(digits)) return null;
  if (!digits.startsWith('978') && !digits.startsWith('979')) return null;
  return digits;
}
