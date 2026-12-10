"""
config.py  --  Command-line settings

All the numbers you may want to tune live here, so you never have to dig
through the other files. Example:

    python main.py --gain 1.2 --deadzone 0.004
"""

import argparse


def parse_args():
    p = argparse.ArgumentParser(description="Hand gesture volume control")

    # --- camera ---
    p.add_argument("--camera", type=int, default=0,
                   help="webcam index (0 = default camera)")

    # --- how volume reacts to your fingers ---
    p.add_argument("--gain", type=float, default=0.5,
                   help="how much volume changes per finger movement "
                        "(higher = more sensitive)")
    p.add_argument("--deadzone", type=float, default=0.003,
                   help="ignore tiny finger movements smaller than this "
                        "(higher = ignores more hand tremor)")

    # --- debouncing (how many frames a pose must last before it counts) ---
    p.add_argument("--activate-frames", type=int, default=5,
                   help="frames the hand must be visible before volume control starts")
    p.add_argument("--fist-frames", type=int, default=6,
                   help="frames a fist must be held before it mutes")
    p.add_argument("--lock-frames", type=int, default=8,
                   help="frames a peace sign must be held to lock/unlock volume")

    # --- smoothing (One Euro filter) ---
    p.add_argument("--min-cutoff", type=float, default=1.5,
                   help="lower = smoother but laggier")
    p.add_argument("--beta", type=float, default=1.0,
                   help="higher = less lag when the hand moves fast")

    # --- MediaPipe ---
    p.add_argument("--model-complexity", type=int, default=0, choices=[0, 1],
                   help="0 = faster, 1 = more accurate")

    # --- evaluation ---
    p.add_argument("--log", type=str, default=None,
                   help="CSV file to save per-frame data (e.g. run1.csv)")

    return p.parse_args()
