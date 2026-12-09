# Morse

Morse decodes the dots and dashes you key with the SELECT button into text.

## Usage

Open **Morse** from the badge menu. No Wi-Fi or `secrets.py` is needed.

- **SELECT**: the Morse key. A short press is a dot, a long press is a dash;
  the bar under the symbols shows when a press becomes a dash.
- Pause for about 3 dot-lengths to finish a letter, about 7 for a word space.
- **UP / DOWN**: speed in words per minute (5-25, saved). Slower is easier.
- **LEFT** (tap): cancel the letter being keyed, or delete the last character.
  **Hold LEFT**: clear all text.
- **RIGHT** (tap): add a space. **Hold RIGHT** (~0.7 s): next screen
  (Decoder, Learn, Cheat sheet).
- **HOME**: return to the badge menu.

## Learn mode

Hold **RIGHT** once to open **Learn**. A letter appears; key its code with
SELECT. Letters unlock in the order E T I A N M S O H R U W D K G V F L P J B
X C Y Z Q: every 5 correct answers in a row unlocks the next one. A new
letter shows its code as a hint until you have keyed it right twice; after a
mistake the hint comes back and the screen shows what you keyed. **LEFT**
skips a letter. Your unlocked letters and best streak are saved.

Only the five front buttons are used. On this badge BACK and MENU come from the
touch pads, which can also trigger SELECT, so the app ignores them.

Unknown sequences decode as `?`. Timing uses the standard PARIS ratios:
1 unit = 1200 / WPM milliseconds; a dash is 2+ units.
