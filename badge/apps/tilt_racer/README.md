# Tilt Racer

Tilt Racer is a top-down road racer where you steer by tilting the badge and race the clock between checkpoints.

![Tilt Racer running on the badge](../../../.github/screenshots/tilt_racer/demo.gif)

<p>
  <img src="../../../.github/screenshots/tilt_racer/title.png" alt="Title screen" width="260">
  <img src="../../../.github/screenshots/tilt_racer/racing.png" alt="Racing" width="260">
  <img src="../../../.github/screenshots/tilt_racer/traffic.png" alt="Passing traffic" width="260">
</p>

## Usage

Open **Tilt Racer** from the badge menu. No Wi-Fi or extra hardware is needed.

### Controls

- **Tilt** the badge left or right to steer (LEFT / RIGHT buttons also steer).
- **UP** (hold) accelerates; **DOWN** (hold) brakes. Let go of both to coast.
- Grass slows you down a lot, and bumping into traffic costs most of your speed.
- Drive through chequered checkpoints to add time; the run ends when the timer hits zero.
- **UP** or **SELECT** starts a run and retries after "Time up!"; **BACK** on the
  game-over screen returns to the title.
- **HOME** returns to the menu.

### Calibration

The first launch opens a two-step tilt setup, and **BACK** or **MENU** on the
title screen opens it again:

1. Hold the badge the way you will play and press **SELECT** (records the neutral position).
2. Tilt it to the right and press **SELECT**. If the change is too small you will be
   asked to tilt a bit more.

The app picks whichever accelerometer axis changed most and saves it, along with
your best distance. Press **MENU** during setup to skip it and steer with the
LEFT / RIGHT buttons only.
