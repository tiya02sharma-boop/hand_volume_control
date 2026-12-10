"""
audio_control.py  --  Talks to your computer's volume

Every operating system controls volume differently, so each one gets its own
small class. They all offer the SAME four methods:

    get_volume()   -> float between 0.0 and 1.0
    set_volume(v)  -> set volume (0.0 to 1.0)
    get_mute()     -> True / False
    set_mute(m)    -> mute or un-mute

The rest of the project only calls make_audio() and never needs to know
which operating system it is running on.
"""

import platform
import re
import subprocess


class WindowsAudio:
    """Windows: uses the pycaw library (pip install pycaw comtypes)."""

    def __init__(self):
        from ctypes import POINTER, cast

        from comtypes import CLSCTX_ALL
        from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume

        speakers = AudioUtilities.GetSpeakers()
        if hasattr(speakers, "EndpointVolume"):      # newer pycaw versions
            self.endpoint = speakers.EndpointVolume
        else:                                        # older pycaw versions
            iface = speakers.Activate(IAudioEndpointVolume._iid_, CLSCTX_ALL, None)
            self.endpoint = cast(iface, POINTER(IAudioEndpointVolume))

    def get_volume(self):
        return float(self.endpoint.GetMasterVolumeLevelScalar())

    def set_volume(self, v):
        self.endpoint.SetMasterVolumeLevelScalar(float(v), None)

    def get_mute(self):
        return bool(self.endpoint.GetMute())

    def set_mute(self, m):
        self.endpoint.SetMute(1 if m else 0, None)


class MacAudio:
    """
    macOS: uses 'osascript' for exact volume, and (when Accessibility permission
    is granted) sends native media-key events so the macOS volume HUD pops out.
    """

    def __init__(self):
        self._hud_ready = False
        self._last_hud_v = self.get_volume()
        try:
            import ctypes
            import AppKit
            import Quartz

            app_services = ctypes.cdll.LoadLibrary(
                "/System/Library/Frameworks/ApplicationServices.framework/ApplicationServices"
            )
            app_services.AXIsProcessTrusted.restype = ctypes.c_bool
            self._hud_ready = bool(app_services.AXIsProcessTrusted())
            self._AppKit = AppKit
            self._Quartz = Quartz
        except Exception:
            self._hud_ready = False

    @staticmethod
    def _run(script):
        return subprocess.run(["osascript", "-e", script],
                              capture_output=True, text=True).stdout.strip()

    def _send_media_key(self, key_code, fine=False):
        """Post a macOS media key event (0=up, 1=down, 7=mute) to trigger the HUD."""
        mod = (
            self._AppKit.NSEventModifierFlagShift
            | self._AppKit.NSEventModifierFlagOption
        ) if fine else 0
        for state in (0xA, 0xB):
            flags = (state << 8) | mod
            ev = self._AppKit.NSEvent.otherEventWithType_location_modifierFlags_timestamp_windowNumber_context_subtype_data1_data2_(
                14, (0, 0), flags, 0, 0, None, 8, (key_code << 16) | (state << 8), -1
            )
            self._Quartz.CGEventPost(0, ev.CGEvent())

    def get_volume(self):
        return int(self._run("output volume of (get volume settings)")) / 100.0

    def set_volume(self, v):
        v = max(0.0, min(1.0, float(v)))
        if self._hud_ready:
            # Fine-grained macOS volume step is 1/64 (~1.56%) with Shift+Option
            step = 1.0 / 64.0
            diff = v - self._last_hud_v
            steps = int(round(diff / step))
            if steps != 0:
                key_code = 0 if steps > 0 else 1
                for _ in range(min(abs(steps), 8)):
                    self._send_media_key(key_code, fine=True)
                self._last_hud_v = max(0.0, min(1.0, self._last_hud_v + steps * step))
            return

        # Fallback: silent osascript (Popen = "fire and forget")
        subprocess.Popen(["osascript", "-e",
                          f"set volume output volume {int(round(v * 100))}"])

    def get_mute(self):
        return self._run("output muted of (get volume settings)") == "true"

    def set_mute(self, m):
        if self._hud_ready and m != self.get_mute():
            self._send_media_key(7)
            return
        subprocess.Popen(["osascript", "-e",
                          f"set volume output muted {'true' if m else 'false'}"])


class LinuxAudio:
    """Linux: uses the 'pactl' command (PulseAudio / PipeWire)."""

    def get_volume(self):
        out = subprocess.run(["pactl", "get-sink-volume", "@DEFAULT_SINK@"],
                             capture_output=True, text=True).stdout
        match = re.search(r"(\d+)%", out)
        return int(match.group(1)) / 100.0 if match else 0.5

    def set_volume(self, v):
        subprocess.Popen(["pactl", "set-sink-volume", "@DEFAULT_SINK@",
                          f"{int(round(v * 100))}%"])

    def get_mute(self):
        out = subprocess.run(["pactl", "get-sink-mute", "@DEFAULT_SINK@"],
                             capture_output=True, text=True).stdout
        return "yes" in out.lower()

    def set_mute(self, m):
        subprocess.Popen(["pactl", "set-sink-mute", "@DEFAULT_SINK@",
                          "1" if m else "0"])


def make_audio():
    """Pick the right class for the current operating system."""
    system = platform.system()
    if system == "Windows":
        return WindowsAudio()
    if system == "Darwin":
        return MacAudio()
    return LinuxAudio()
