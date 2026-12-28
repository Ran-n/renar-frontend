# What is drawn into every picture

These files are compiled into the crate (`src/kit.rs`, `src/font.rs`). They are the old app's own:

- `fonts/Poppins-Regular.ttf`, `fonts/Poppins-Medium.ttf`, `fonts/Poppins-SemiBold.ttf`, `fonts/Poppins-ExtraBold.ttf`
  and `fonts/OFL.txt`, from `src/renar_frontend/assets/fonts/` (SIL Open Font License 1.1).
- `tests/blocks.ttf` and `tests/blocks-bold.ttf`: two fonts of plain blocks, 900 and 1000 wide on an em of 2000, made with
  fontTools for the tests alone (`src/faces.rs`). They have 東, 京, あ, Я, й and ★; `tests/blocks.ttc` is three of
  them, 700, 800 and 900 wide, in one file. None is in the app.
- `icon.png`, from `src/renar_frontend/assets/icon.png` (1024 x 1024, Renar's mark).
