# Beam

Beam lets you type a short message on an on-screen keyboard and send it to a nearby badge.

## Usage

Open **Beam** on both badges. No Wi-Fi is needed: badges talk over Bluetooth
when they are held close together.

1. Press **SELECT** to write. Move around the keyboard with the arrow buttons
   (like the menu), press **SELECT** to type the highlighted key, and **BACK**
   to delete. `#+=` switches to symbols, `shift` toggles capitals, and `done`
   saves the message (up to 120 characters).
2. Hold the two badges **back to back** until they connect. Each badge sends
   its waiting message, if it has one, and saves the one it receives.
3. Press **RIGHT** on the home screen to open the inbox, **SELECT** to read a
   message, and **RIGHT** while reading to delete it. **LEFT** goes back.

The sender name comes from `CONTACT_NAME` (or `GITHUB_USERNAME`) in the
badge's `secrets.py`. The inbox keeps the 20 newest messages in `/state`.
Both badges must have Beam open at the same time.
