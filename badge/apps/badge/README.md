# Badge

Badge flips between QR cards for your GitHub and LinkedIn so people can scan either one.

![Badge running on the badge](../../../.github/screenshots/badge/demo.gif)

<p>
  <img src="../../../.github/screenshots/badge/github-card.png" alt="GitHub card" width="260">
  <img src="../../../.github/screenshots/badge/linkedin-card.png" alt="LinkedIn card" width="260">
</p>

## Usage

Open **Badge** from the badge menu. Each card shows your name, the profile
handle and a QR code that opens the profile on a phone.

- **LEFT / RIGHT**: switch between the GitHub and LinkedIn cards.
- **SELECT**: pause or resume the automatic rotation (every 8 seconds).
- **HOME**: return to the menu.

## Setup

No Wi-Fi is needed. The cards read `GITHUB_USERNAME`, `CONTACT_NAME` and
`CONTACT_LINKEDIN` from the badge's `secrets.py`, the same fields the Settings
app edits. A card whose field is empty says which one to set.
