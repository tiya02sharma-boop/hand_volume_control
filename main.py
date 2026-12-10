"""
main.py  --  START HERE

This file only does the "plumbing" of the program:
    webcam frame -> MediaPipe finds the hand -> controller decides -> draw

Run:
    python main.py
    python main.py --log run1.csv

Keys:  q = quit,  m = toggle mute manually
"""

import time

import cv2
import mediapipe as mp
import numpy as np

import ui
from audio_control import make_audio
from config import parse_args
from gestures import is_fist, is_peace_sign, palm_size, pinch_distance
from logger import CsvLogger
from volume_controller import FrameResult, GestureVolumeController


def _select_active_hand(detections, width, height, prev_pinches, active_label, deadzone):
    """
    Pick the hand that is actively gesturing when multiple hands are visible.
    Priority: explicit gesture (peace/fist) > largest pinch motion > current/closest hand.
    """
    candidates = []
    seen_labels = set()
    for i, hand_lm in enumerate(detections.multi_hand_landmarks):
        label = f"hand_{i}"
        if detections.multi_handedness and i < len(detections.multi_handedness):
            raw_label = detections.multi_handedness[i].classification[0].label
            if raw_label not in seen_labels:
                label = raw_label
        seen_labels.add(label)

        pts = np.array([(lm.x * width, lm.y * height) for lm in hand_lm.landmark])
        d = pinch_distance(pts)
        motion = abs(d - prev_pinches[label]) if (d is not None and label in prev_pinches) else 0.0
        has_pose = is_peace_sign(pts) or is_fist(pts)
        candidates.append((label, hand_lm, pts, d, motion, has_pose))

    # Update pinch history for all currently visible hands
    new_pinches = {c[0]: c[3] for c in candidates if c[3] is not None}

    if len(candidates) == 1:
        chosen = candidates[0]
        return chosen[0], chosen[1], chosen[2], new_pinches

    # 1) Prefer a hand showing an explicit pose (fist or peace sign)
    pose_hands = [c for c in candidates if c[5]]
    if pose_hands:
        chosen = next((c for c in pose_hands if c[0] == active_label), pose_hands[0])
        return chosen[0], chosen[1], chosen[2], new_pinches

    # 2) Prefer the hand whose pinch distance is actively moving
    moving = [c for c in candidates if c[4] > deadzone]
    if moving:
        chosen = max(moving, key=lambda c: c[4])
        return chosen[0], chosen[1], chosen[2], new_pinches

    # 3) Keep tracking the same hand if it's still there, else pick the closest (largest palm)
    kept = next((c for c in candidates if c[0] == active_label), None)
    chosen = kept if kept is not None else max(candidates, key=lambda c: palm_size(c[2]))
    return chosen[0], chosen[1], chosen[2], new_pinches


def main():
    args = parse_args()

    # ---- set up the pieces ----
    audio = make_audio()
    controller = GestureVolumeController(audio, args)
    logger = CsvLogger(args.log) if args.log else None

    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils
    hands = mp_hands.Hands(
        static_image_mode=False,
        max_num_hands=2,
        model_complexity=args.model_complexity,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7,
    )

    cap = cv2.VideoCapture(args.camera)
    if not cap.isOpened():
        raise RuntimeError("Could not open webcam. Try --camera 1")

    fps = 0.0
    prev_pinches = {}
    active_label = None

    try:
        while True:
            frame_start = time.perf_counter()

            # 1) read a frame (mirrored, so it feels like a mirror)
            ok, frame = cap.read()
            if not ok:
                break
            frame = cv2.flip(frame, 1)
            height, width = frame.shape[:2]

            # 2) ask MediaPipe to find the hand
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)   # MediaPipe wants RGB
            detections = hands.process(rgb)

            # 3) let the controller decide what the hand means
            if detections.multi_hand_landmarks:
                label, hand, pts, prev_pinches = _select_active_hand(
                    detections, width, height, prev_pinches, active_label, args.deadzone
                )
                if active_label is not None and label != active_label:
                    controller.reset()      # switched hands -> avoid a sudden jump
                active_label = label

                result = controller.update(pts, time.perf_counter())

                if result.pinch_visible:
                    ui.draw_pinch_line(frame, pts)
                mp_draw.draw_landmarks(frame, hand, mp_hands.HAND_CONNECTIONS)
            else:
                controller.reset()          # hand lost -> avoid a sudden jump
                prev_pinches = {}
                active_label = None
                result = FrameResult(
                    state="LOCKED (SET)" if controller.locked else "NO HAND"
                )

            # 4) draw the interface
            ui.draw_volume_bar(frame, controller.volume, controller.muted,
                               controller.locked)
            ui.draw_status(frame, result.state, fps)
            cv2.imshow("Hand Gesture Volume Control", frame)

            # 5) bookkeeping: FPS and optional CSV log
            frame_ms = (time.perf_counter() - frame_start) * 1000.0
            instant_fps = 1000.0 / max(frame_ms, 1e-3)
            fps = 0.9 * fps + 0.1 * instant_fps if fps else instant_fps
            if logger:
                logger.log(result, controller.volume, controller.muted, frame_ms)

            # 6) keyboard
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("m"):
                controller.toggle_mute()
            if key == ord("s"):
                controller.set_lock(True)
            if key == ord("r"):
                controller.set_lock(False)

    finally:
        cap.release()
        cv2.destroyAllWindows()
        hands.close()
        if logger:
            logger.close()


if __name__ == "__main__":
    main()
