"""
gestures.py  --  Hand geometry (pure math, no camera, no audio)

MediaPipe gives us 21 points ("landmarks") per hand. Useful ones:

        8   12  16  20        <- fingertips (index, middle, ring, pinky)
        |    |   |   |
        7   11  15  19
        |    |   |   |
        6   10  14  18        <- middle joints ("PIP")
        |    |   |   |
        5    9  13  17        <- knuckles (9 = middle-finger base)
         \\   |   |  /
    4     \\  |   | /
    |      \\ |   |/           4 = thumb tip
    3       \\|   |
    |        +---+
    2        palm
     \\       |
       1-----0                0 = wrist

The functions here take `pts`: a numpy array of shape (21, 2) holding the
(x, y) pixel position of each landmark.
"""

import numpy as np

# Landmark numbers we care about
WRIST = 0
THUMB_TIP = 4
INDEX_TIP = 8
MIDDLE_BASE = 9          # knuckle of the middle finger

# (fingertip, middle-joint) pairs for index, middle, ring, pinky
FINGER_JOINTS = [(8, 6), (12, 10), (16, 14), (20, 18)]


def distance(a, b):
    """Straight-line distance between two points."""
    return float(np.linalg.norm(a - b))


def palm_size(pts):
    """Wrist -> middle-finger base. Used as a 'ruler' that scales with the hand."""
    return distance(pts[WRIST], pts[MIDDLE_BASE])


def pinch_distance(pts):
    """
    Distance between thumb tip and index tip, divided by palm size.

    Dividing by palm size makes the value the same whether your hand is
    close to the camera or far away (this is called scale invariance).
    Returns None if the palm size is zero (bad detection).
    """
    palm = palm_size(pts)
    if palm < 1e-6:
        return None
    return distance(pts[THUMB_TIP], pts[INDEX_TIP]) / palm


def is_fist(pts):
    """
    A finger is 'folded' when its tip is closer to the wrist than its middle
    joint is. If all four fingers are folded, it is a fist.
    """
    for tip, joint in FINGER_JOINTS:
        if distance(pts[WRIST], pts[tip]) >= distance(pts[WRIST], pts[joint]):
            return False
    return True


def is_peace_sign(pts):
    """
    Index and middle fingers extended; ring and pinky fingers folded.
    Used to toggle locking/setting the current volume.
    """
    extended = [
        distance(pts[WRIST], pts[tip]) > distance(pts[WRIST], pts[joint])
        for tip, joint in FINGER_JOINTS
    ]
    return extended[0] and extended[1] and not extended[2] and not extended[3]
