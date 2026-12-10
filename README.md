# Hand Gesture Volume Control

Control your computer's volume with your thumb and index finger.

| Gesture | Result |
|---|---|
| Open thumb and index finger apart | Volume goes **up** while you keep opening |
| Close them together | Volume goes **down** while you keep closing |
| Hold still | Volume stays |
| Make a **fist** (hold briefly) | **Mute** (moving your fingers again un-mutes) |

Keys: `q` quit, `m` toggle mute.

## Run it

```bash
pip install -r requirements.txt
python main.py
```

Optional: `python main.py --log run1.csv` saves per-frame data for evaluation.
Tuning: `python main.py --gain 1.2 --deadzone 0.004` (see `config.py` for all options).

## What each file does

```
hand_volume_control/
├── main.py               START HERE. Webcam loop: frame -> MediaPipe -> controller -> draw
├── config.py             All tunable settings (command-line options)
├── gestures.py           Hand geometry: pinch distance, palm size, fist detection
├── volume_controller.py  The brain: gestures -> volume up / down / mute (state machine)
├── one_euro_filter.py    Smoothing filter that removes landmark jitter
├── audio_control.py      Sets the system volume (Windows / macOS / Linux)
├── ui.py                 Everything drawn on screen (volume bar, pinch line, text)
├── logger.py             Optional CSV logging for evaluation
├── requirements.txt      Libraries to install
└── README.md             This file
```

## How data flows

```
webcam frame
    |
    v
MediaPipe Hands  --->  21 landmark points
    |
    v
gestures.py      --->  pinch distance (normalized by palm size), fist or not
    |
    v
one_euro_filter  --->  smoothed pinch distance
    |
    v
volume_controller --->  volume up / down / mute
    |
    +--> audio_control.py  (changes the real system volume)
    +--> ui.py             (draws the bar and status on screen)
```

## Good order to read the code

1. `gestures.py` (just math, easiest)
2. `one_euro_filter.py` (the smoothing idea)
3. `volume_controller.py` (the decision logic)
4. `main.py` (how it all connects)
5. `audio_control.py`, `ui.py`, `logger.py` (supporting parts)

## Troubleshooting

- `module 'mediapipe' has no attribute 'solutions'` -> `pip install mediapipe==0.10.14`
- Volume too jumpy or too slow -> change `--gain`
- Volume changes when your hand is still -> raise `--deadzone`
- Fist triggers by accident -> make a firmer fist, or raise `--fist-frames`
- Camera does not open -> try `--camera 1`
