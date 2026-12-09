# GitHub Universe 2026 badge apps

![My GitHub Universe 2026 badge showing the app menu, next to the list of apps in this repo](.github/banner.jpg)

These are the apps I built for the GitHub Universe 2026 badge. The badge is a
Tufty 2350 with a small screen, and it runs MicroPython. Each app has its own
folder in `badge/apps/` with a README for its controls and setup.

## How I got the badge

I went to AWS re:Invent 2026 in Las Vegas on the AWS All Builders Welcome
Grant. Companies like GitHub and Cloudflare run their own events around
re:Invent. On Wednesday, December 2, GitHub held the
[GitHub Social Club Las Vegas](https://luma.com/GitHubSocialClubVegas) at El
Segundo Sol in Fashion Show Las Vegas. I had another session planned, but I
skipped it to go. It was worth it.

They handed out badges you could customize and hack. I set mine up with a
custom profile card and wore it all day. It made starting conversations easy.
People at the expo and in sessions kept asking me about it.

Once the profile card was working, I kept going and built a few more apps.
Those are what's in this repo.

## Apps

| App | What it does |
|---|---|
| [Badge](badge/apps/badge/) | Shows QR codes for my GitHub and LinkedIn. The cards switch on their own, or with LEFT / RIGHT. |
| [Beam](badge/apps/beam/) | Type a short message on an on-screen keyboard and send it to a nearby badge over Bluetooth. |
| [Morse](badge/apps/morse/) | Tap out Morse code with the SELECT button and see it turn into text. Learn mode teaches you one letter at a time. |
| [Octo Dash](badge/apps/octo_dash/) | A running game. Jump over coral and duck under jellyfish as an octo-cat on the seabed. |
| [Tilt Racer](badge/apps/tilt_racer/) | A racing game. Tilt the badge to steer and reach each checkpoint before the timer runs out. |
| [Tokki](badge/apps/tokki/) | A pocket pet that eats your Claude Code tokens and dresses for the weather. Needs the feeder in `tools/` running on your computer. |

## Screenshots

<table>
<tr>
<td align="center"><img src=".github/screenshots/tokki/demo.gif" alt="Tokki" width="360"><br><b>Tokki</b></td>
<td align="center"><img src=".github/screenshots/octo_dash/demo.gif" alt="Octo Dash" width="360"><br><b>Octo Dash</b></td>
</tr>
<tr>
<td align="center"><img src=".github/screenshots/tilt_racer/demo.gif" alt="Tilt Racer" width="360"><br><b>Tilt Racer</b></td>
<td align="center"><img src=".github/screenshots/beam/demo.gif" alt="Beam" width="360"><br><b>Beam</b></td>
</tr>
<tr>
<td align="center"><img src=".github/screenshots/morse/demo.gif" alt="Morse" width="360"><br><b>Morse</b></td>
<td align="center"><img src=".github/screenshots/badge/demo.gif" alt="Badge" width="360"><br><b>Badge</b></td>
</tr>
</table>

## Setup

Nothing personal is stored in this repo. The apps read your details from
`secrets.py` on the badge.

Copy [`secrets.example.py`](secrets.example.py), fill in your Wi-Fi,
`GITHUB_USERNAME`, `CONTACT_NAME` and `CONTACT_LINKEDIN`, and save it on the
badge as `/system/secrets.py`. The Settings app on the badge edits the same
fields.

## Installing on the badge

1. Install Python 3.10 or newer, then `mpremote`:

   ```sh
   python3 -m pip install mpremote
   ```

2. Plug in the badge with a USB-C cable that carries data (some cables only
   charge). Run `mpremote devs` to check that it shows up.
3. Copy the app folder into `/system/apps/` on the badge. You can't write to
   that folder over serial, so do one of these:
   - Put the badge in USB Disk Mode and copy the folder onto the `BADGER`
     drive.
   - Use the deploy script from the skill:

     ```sh
     python3 ~/.copilot/skills/hyb26-skill/scripts/deploy_app.py badge/apps/morse          # preview
     python3 ~/.copilot/skills/hyb26-skill/scripts/deploy_app.py badge/apps/morse --write  # install
     ```

You can also try an app in the browser simulator before putting it on the
badge.

## Resources

- [badger.github.io](https://badger.github.io): the badge's home page, with an
  app store and USB disk tools at [/apps](https://badger.github.io/apps).
- [Simulator and editor](https://badger.github.io/editor): run and edit apps in
  the browser.
- [badger/home](https://github.com/badger/home): the official firmware and
  example apps for the 2026 badge. `badge/AGENTS.md` explains how apps work,
  and `hardware/USB_SERIAL.md` covers `mpremote`.
- [hyb26-skill](https://github.com/badger/home/tree/main/.github/skills/hyb26-skill):
  the agent skill I used to build, check and install these apps. It covers the
  badge's API, `mpremote`, USB Disk Mode, menu icons and the simulator. To
  install it for any project, clone `badger/home` and run
  `sh .github/skills/hyb26-skill/install-skill.sh` (on Windows,
  `install-skill.ps1`).
