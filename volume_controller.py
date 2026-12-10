"""
volume_controller.py  --  The brain: turns hand poses into volume changes

This is the "state machine". Every frame it receives the hand landmarks and
decides what to do:

    FIST held for a few frames          -> MUTE
    Fingers opening  (distance grows)   -> VOLUME UP
    Fingers closing  (distance shrinks) -> VOLUME DOWN
    Fingers still / tiny movement       -> do nothing
    Hand disappears                     -> reset (so there is no sudden jump)

Volume is RELATIVE: it changes by how much your fingers moved since the last
frame, so you can repeat open/close strokes like turning a dial.

It knows nothing about the camera or drawing. That keeps it easy to test.
"""

from dataclasses import dataclass

import numpy as np

from gestures import is_fist, is_peace_sign, pinch_distance
from one_euro_filter import OneEuroFilter


@dataclass
class FrameResult:
    """What happened this frame (used for the on-screen text and the CSV log)."""
    state: str = "NO HAND"
    pinch_visible: bool = False                 # draw the thumb-index line?
    d_raw: float = float("nan")                 # raw normalized pinch distance
    d_filtered: float = float("nan")            # smoothed pinch distance
    delta: float = float("nan")                 # change since last frame


class GestureVolumeController:
    def __init__(self, audio, args):
        self.audio = audio
        self.args = args

        # Current system state
        self.volume = audio.get_volume()
        self.muted = audio.get_mute()
        self.locked = False
        self._last_sent_volume = self.volume

        self.pinch_filter = OneEuroFilter(args.min_cutoff, args.beta)
        self.reset()

    # ------------------------------------------------------------------
    def reset(self):
        """Forget the hand's history. Called when the hand leaves the frame."""
        self.prev_d = None          # last smoothed pinch distance
        self.hand_frames = 0        # how many frames in a row we've seen an open hand
        self.fist_frames = 0        # how many frames in a row we've seen a fist
        self.fist_latched = False   # True once this fist has already muted
        self.lock_frames = 0        # how many frames in a row we've seen a peace sign
        self.lock_latched = False   # True once this peace sign has toggled lock
        self.pinch_filter.reset()

    def set_lock(self, locked):
        """Lock (set) or unlock (reset) volume adjustment."""
        self.locked = locked
        if not locked:
            self.reset()

    def toggle_mute(self):
        """Manual mute (bound to the 'm' key)."""
        self.muted = not self.muted
        self.audio.set_mute(self.muted)

    # ------------------------------------------------------------------
    def update(self, pts, t):
        """
        Process one frame.
            pts : (21, 2) numpy array of landmark pixel positions
            t   : timestamp in seconds (used by the smoothing filter)
        Returns a FrameResult.
        """
        d_raw = pinch_distance(pts)
        if d_raw is None:                       # bad detection, ignore frame
            return FrameResult(state="LOCKED (SET)" if self.locked else "NO HAND")

        if is_peace_sign(pts):
            return self._handle_lock_gesture()

        self.lock_frames = 0
        self.lock_latched = False

        if self.locked:
            return FrameResult(state="LOCKED (SET)")

        if is_fist(pts):
            return self._handle_fist()
        return self._handle_pinch(d_raw, t)

    # ------------------------------------------------------------------
    def _handle_lock_gesture(self):
        """Peace sign: count frames, toggle lock once when the count is reached."""
        self.lock_frames += 1
        self.hand_frames = 0
        self.fist_frames = 0
        self.prev_d = None
        self.pinch_filter.reset()

        if self.lock_frames >= self.args.lock_frames and not self.lock_latched:
            self.locked = not self.locked
            self.lock_latched = True

        state = "LOCKED (SET)" if self.locked else "UNLOCKED"
        return FrameResult(state=state)

    # ------------------------------------------------------------------
    def _handle_fist(self):
        """Fist: count frames, mute once when the count is reached."""
        self.fist_frames += 1
        self.hand_frames = 0
        self.prev_d = None
        self.pinch_filter.reset()

        if self.fist_frames >= self.args.fist_frames and not self.fist_latched:
            self.muted = True
            self.audio.set_mute(True)
            self.fist_latched = True      # don't re-trigger until fist is released

        state = "MUTED (fist)" if self.fist_latched else "FIST"
        return FrameResult(state=state)

    def _handle_pinch(self, d_raw, t):
        """Open hand: compare pinch distance with last frame."""
        # A fist was just released -> allow the next fist to mute again
        self.fist_frames = 0
        self.fist_latched = False
        self.hand_frames += 1

        d_f = self.pinch_filter(d_raw, t)
        result = FrameResult(state="READY", pinch_visible=True,
                             d_raw=d_raw, d_filtered=d_f)

        # Wait a few frames before reacting (debouncing)
        if self.hand_frames < self.args.activate_frames:
            self.prev_d = None
            return result

        result.state = "ADJUSTING"
        if self.prev_d is not None:
            delta = d_f - self.prev_d
            result.delta = delta

            # Ignore tiny movements (hand tremor)
            if abs(delta) > self.args.deadzone:
                self._apply_volume_change(delta)
                result.state = "VOLUME UP" if delta > 0 else "VOLUME DOWN"

        self.prev_d = d_f
        return result

    def _apply_volume_change(self, delta):
        """Change volume by delta * gain, and un-mute if we were muted."""
        if self.muted:
            self.muted = False
            self.audio.set_mute(False)

        self.volume = float(np.clip(self.volume + self.args.gain * delta, 0.0, 1.0))

        # Don't spam the OS: only send when the change is at least 1%
        at_limit = self.volume in (0.0, 1.0)
        if abs(self.volume - self._last_sent_volume) >= 0.01 or at_limit:
            self.audio.set_volume(self.volume)
            self._last_sent_volume = self.volume
