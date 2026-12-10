"""
one_euro_filter.py  --  Removes jitter from a noisy number

Problem: hand-landmark positions wobble slightly every frame, even when your
hand is still. If we used the raw numbers, the volume would flicker.

Solution: the One Euro filter (Casiez et al., 2012).
    - When your fingers move SLOWLY -> smooth heavily (kills the jitter)
    - When your fingers move FAST   -> smooth lightly (so there is little lag)

The two knobs:
    min_cutoff : lower  = smoother but laggier when slow
    beta       : higher = less lag when moving fast

Usage:
    f = OneEuroFilter()
    smooth_value = f(raw_value, time_in_seconds)
    f.reset()          # call when the hand disappears
"""

import math


class OneEuroFilter:
    def __init__(self, min_cutoff=1.5, beta=1.0, d_cutoff=1.0):
        self.min_cutoff = min_cutoff
        self.beta = beta
        self.d_cutoff = d_cutoff
        self.reset()

    def reset(self):
        """Forget history (use when the hand leaves the screen)."""
        self.x_prev = None      # previous smoothed value
        self.dx_prev = 0.0      # previous smoothed speed
        self.t_prev = None      # previous timestamp

    @staticmethod
    def _alpha(cutoff, dt):
        """Converts a cutoff frequency into a blending weight (0..1)."""
        tau = 1.0 / (2.0 * math.pi * cutoff)
        return 1.0 / (1.0 + tau / dt)

    def __call__(self, x, t):
        # First value ever: nothing to smooth against yet
        if self.x_prev is None:
            self.x_prev, self.t_prev = x, t
            return x

        dt = max(t - self.t_prev, 1e-6)

        # 1) estimate how fast the value is changing (and smooth that too)
        dx = (x - self.x_prev) / dt
        a_d = self._alpha(self.d_cutoff, dt)
        dx_hat = a_d * dx + (1 - a_d) * self.dx_prev

        # 2) faster movement -> higher cutoff -> less smoothing
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._alpha(cutoff, dt)

        # 3) blend the new value with the previous smoothed value
        x_hat = a * x + (1 - a) * self.x_prev

        self.x_prev, self.dx_prev, self.t_prev = x_hat, dx_hat, t
        return x_hat
