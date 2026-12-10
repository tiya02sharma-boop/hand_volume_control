"""
ui.py  --  Everything that is DRAWN on the video window

Only drawing code lives here. No volume logic, no detection.
"""

import cv2

from gestures import INDEX_TIP, THUMB_TIP

PINK = (255, 0, 255)
GREEN = (0, 220, 0)
RED = (0, 0, 255)
YELLOW = (255, 255, 0)
GREY = (200, 200, 200)


def draw_pinch_line(frame, pts):
    """Draw the line between thumb tip and index tip."""
    thumb = (int(pts[THUMB_TIP][0]), int(pts[THUMB_TIP][1]))
    index = (int(pts[INDEX_TIP][0]), int(pts[INDEX_TIP][1]))
    cv2.line(frame, thumb, index, PINK, 3)
    cv2.circle(frame, thumb, 9, PINK, -1)
    cv2.circle(frame, index, 9, PINK, -1)


def draw_volume_bar(frame, volume, muted, locked=False):
    """Vertical volume bar on the left side (red=muted, yellow=set/locked, green=active)."""
    height = frame.shape[0]
    x_left, x_right = 30, 60
    y_top, y_bottom = int(height * 0.2), int(height * 0.8)

    # outline
    cv2.rectangle(frame, (x_left, y_top), (x_right, y_bottom), GREY, 2)

    # filled part
    level = 0.0 if muted else volume
    y_fill = int(y_bottom - (y_bottom - y_top) * level)
    if muted:
        color = RED
    elif locked:
        color = YELLOW
    else:
        color = GREEN
    cv2.rectangle(frame, (x_left, y_fill), (x_right, y_bottom), color, -1)

    # label under the bar
    if muted:
        label = "MUTE"
    elif locked:
        label = f"{int(round(volume * 100))}% SET"
    else:
        label = f"{int(round(volume * 100))}%"
    cv2.putText(frame, label, (x_left - 5, y_bottom + 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)


def draw_status(frame, state, fps):
    """Gesture state, FPS, and key hints on the window."""
    cv2.putText(frame, f"State: {state}", (90, 40),
                cv2.FONT_HERSHEY_SIMPLEX, 0.8, YELLOW, 2)
    cv2.putText(frame, f"FPS: {fps:.0f}", (90, 75),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, GREY, 2)
    height = frame.shape[0]
    cv2.putText(frame, "Keys: [s] set/lock  [r] reset/unlock  [m] mute  [q] quit",
                (20, height - 15), cv2.FONT_HERSHEY_SIMPLEX, 0.55, GREY, 1)
