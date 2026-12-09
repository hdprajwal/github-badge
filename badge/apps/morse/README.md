# Morse

Morse decodes the dots and dashes you key on the badge's diamond touch pad into text.

![Morse running on the badge](../../../.github/screenshots/morse/demo.gif)

<p>
  <img src="../../../.github/screenshots/morse/decoding-1.png" alt="Keying a dash" width="260">
  <img src="../../../.github/screenshots/morse/decoding-2.png" alt="HELLO decoded" width="260">
</p>

## Usage

Open **Morse** from the badge menu. No Wi-Fi or `secrets.py` is needed.

- **Diamond touch pad** (on the front): the Morse key. A short touch
  is a dot, a long touch is a dash; the bar under the symbols shows when a
  touch becomes a dash. The physical SELECT button works as a key too.
- Pause for about 3 dot-lengths to finish a letter, about 7 for a word space.
- **UP / DOWN** (physical buttons): speed in words per minute (5-25, saved). Slower is easier.
- **LEFT** (physical button, tap): cancel the letter being keyed, or delete the last character.
  **Hold LEFT**: clear all text.
- **RIGHT** (physical button, tap): add a space. **Hold RIGHT** (~0.7 s): next screen
  (Decoder, Learn, Cheat sheet).
- **Round touch pad** (the circle): same as the LEFT button. Tap to delete, hold to clear
  all text. In Learn it clears the marks you've keyed.
- **Left dash touch pad**: switch between the decoder and Learn.
- **HOME** (or the right dash touch pad): return to the badge menu.

## Learn mode

Touch the left dash, or hold **RIGHT**, to open **Learn**. A letter appears;
key its code on the diamond. Letters unlock in the order E T I A N M S O H R U W D K G V F L P J B
X C Y Z Q: every 5 correct answers in a row unlocks the next one. A new
letter shows its code as a hint until you have keyed it right twice; after a
mistake the hint comes back and the screen shows what you keyed. **LEFT**
skips a letter. Your unlocked letters and best streak are saved.

## Touch pads

The shapes under the octocat on the badge's front are touch pads. This is how
Morse uses them (firmware button name in brackets):

```text
        +-----------------------------------------------+
        |                    GitHub                     |
        |                  ( octocat )                  |
        |                                               |
        |    <>                               [ ]       |
        |  diamond                        [ ]     [ ]   |
        |  KEY (SELECT)                       [ ]       |
        |                                               |
        |  ( O )     /     /                off         |
        |  circle  left    right        (UP, DOWN,      |
        |  DELETE  dash    dash          LEFT, RIGHT)   |
        |  (BACK)  LEARN   HOME                         |
        |          (MENU)  (HOME)                       |
        +-----------------------------------------------+
        |                    screen                     |
        +-----------------------------------------------+
```

| Pad | Morse |
|---|---|
| Diamond | The key: short touch = dot, long touch = dash |
| Circle | Tap to delete, hold to clear all (in Learn: clear what you've keyed) |
| Left dash | Switch between the decoder and Learn |
| Right dash | HOME: back to the badge menu (always) |
| Four squares (direction pad) | Off. They're easy to brush by accident, so UP, DOWN, LEFT and RIGHT only respond to the physical buttons. |

Unknown sequences decode as `?`. Timing uses the standard PARIS ratios:
1 unit = 1200 / WPM milliseconds. A press of 1.5 units or longer counts as a
dash (180 ms at 10 wpm), so dashes don't need a long hold.
