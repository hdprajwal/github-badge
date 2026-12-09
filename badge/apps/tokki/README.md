# Tokki

A pocket pet that eats your Claude Code tokens and dresses for the weather outside.

![Tokki running on the badge](../../../.github/screenshots/tokki/demo.gif)

<p>
  <img src="../../../.github/screenshots/tokki/feeding.png" alt="Eating new tokens" width="260">
  <img src="../../../.github/screenshots/tokki/petting.png" alt="Being petted" width="260">
  <img src="../../../.github/screenshots/tokki/stats.png" alt="The stats page" width="260">
  <img src="../../../.github/screenshots/tokki/sunny.png" alt="Sunny" width="260">
  <img src="../../../.github/screenshots/tokki/rainy.png" alt="Rainy" width="260">
  <img src="../../../.github/screenshots/tokki/snowy.png" alt="Snowy" width="260">
  <img src="../../../.github/screenshots/tokki/cold.png" alt="Cold" width="260">
  <img src="../../../.github/screenshots/tokki/night.png" alt="Asleep at night" width="260">
</p>

The octo-cat from [Octo Dash](../octo_dash/) lives on a little meadow. Its food
bar empties over about a day, and it eats whenever you use Claude Code: a small
server on your computer counts your tokens and the badge picks them up over
Wi-Fi. Each new batch of tokens drops in as snacks. The current weather from
[Open-Meteo](https://open-meteo.com) (free, no key) decides its outfit and the
sky.

## Usage

- **SELECT**: pet it.
- **LEFT / RIGHT**: switch between the pet and a stats page (food, pets, and a
  7-day token chart).
- **UP**: fetch tokens and weather right now.
- **DOWN**: preview the outfits for other weather. Press it through all eight
  to get back to the real weather.
- **HOME**: back to the menu.

| Weather | Outfit |
|---|---|
| Clear and 20C or warmer | Sun hat and sunglasses |
| Rain or drizzle | Rain hat, raincoat and umbrella |
| Thunderstorm | Same as rain, with lightning |
| Snow | Earmuffs and scarf |
| Below 5C | Beanie and scarf |
| Below 12C | Scarf |
| Night | Nightcap. It falls asleep if you leave it alone for 20 seconds. |

How it feels:

| Food | Mood |
|---|---|
| Over 70% | Happy, wanders around |
| 35-70% | Content |
| 10-35% | Hungry: "feed me!" |
| Under 10% | Starving, with tears |
| 2.5M+ tokens today | Food coma: round belly, snoring |

1M tokens fills the bar from empty, and it drains at about 4% an hour. The bar
is saved on the badge, and the time it was away is counted the next time the
app reaches the feeder. The very first time it connects, all of today's tokens
arrive as a welcome feast.

## Setup

### 1. Run the feeder on your computer

[`tools/tokki_feeder.py`](../../../tools/tokki_feeder.py) reads Claude Code's
logs in `~/.claude/projects/` and serves today's count at
`http://<your-computer>:8765/tokki.json`. It counts input, cache-write and
output tokens. Cache reads are left out, because every turn re-reads the whole
conversation and those would swamp everything else. Only Claude Code on that
computer is counted, not claude.ai chats.

```sh
python3 tools/tokki_feeder.py --print     # check the numbers once
python3 tools/tokki_feeder.py             # serve on port 8765
```

To keep it running in the background on Linux:

```sh
cp tools/tokki-feeder.service ~/.config/systemd/user/
systemctl --user enable --now tokki-feeder
```

If you have a firewall, let your home network reach the port, e.g.
`sudo ufw allow from 10.0.0.0/24 to any port 8765 proto tcp`.

### 2. Add these to `secrets.py` on the badge

```python
WIFI_SSID = "your-home-wifi"        # the same network as the computer
WIFI_PASSWORD = "..."
TOKKI_URL = "http://10.0.0.209:8765/tokki.json"   # your computer's LAN address
WEATHER_LAT = 40.71
WEATHER_LON = -74.01
```

If the computer's address changes, the bottom bar shows `feeder: OSError` and
the pet stops eating. Update `TOKKI_URL`, or give the computer a fixed address
in your router. Without the feeder, Tokki still shows the weather. Without
Wi-Fi, it carries on from its saved food level.
