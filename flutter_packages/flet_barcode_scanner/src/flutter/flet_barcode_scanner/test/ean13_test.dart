import 'package:flet_barcode_scanner/src/ean13.dart';
import 'package:flutter_test/flutter_test.dart';

void main() {
  test("a book's EAN-13 is kept, with the 978 and 979 prefixes", () {
    expect(bookIsbnOf("9780141439518"), "9780141439518");
    expect(bookIsbnOf("9791032305690"), "9791032305690");
  });

  test("surrounding spaces are dropped", () {
    expect(bookIsbnOf(" 9780141439518 "), "9780141439518");
  });

  test("another EAN-13 is not a book", () {
    expect(bookIsbnOf("4006381333931"), isNull);
  });

  test("a code of another length or with letters is not a book", () {
    expect(bookIsbnOf("978014143951"), isNull);
    expect(bookIsbnOf("97801414395180"), isNull);
    expect(bookIsbnOf("978014143951X"), isNull);
    expect(bookIsbnOf(""), isNull);
  });

  test("no code is no book", () {
    expect(bookIsbnOf(null), isNull);
  });
}
