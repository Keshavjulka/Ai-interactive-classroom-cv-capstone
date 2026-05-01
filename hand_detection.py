import time
from dataclasses import dataclass
from typing import List, Tuple

import cv2
import mediapipe as mp

# Tuned thresholds to reduce false positives in real-time.
HAND_RAISE_Y_MARGIN = 0.08
HAND_RAISE_MIN_FRAMES = 6
HAND_LOWER_MIN_FRAMES = 4
COOLDOWN_SECONDS = 1.0
DEBUG_LOGS = True
DEBUG_LOG_INTERVAL_SECONDS = 1.0
BBOX_PADDING_PX = 16


@dataclass
class GestureState:
    raised_frames: int = 0
    lowered_frames: int = 0
    is_hand_raised: bool = False
    last_raise_event_time: float = 0.0
    last_debug_log_time: float = 0.0


def _clamp_bbox(x_min: int, y_min: int, x_max: int, y_max: int, width: int, height: int) -> Tuple[int, int, int, int]:
    """Clamp bounding box coordinates to image bounds."""
    x_min = max(0, min(x_min, width - 1))
    y_min = max(0, min(y_min, height - 1))
    x_max = max(0, min(x_max, width - 1))
    y_max = max(0, min(y_max, height - 1))
    return x_min, y_min, x_max, y_max


def _expand_bbox(
    x_min: int, y_min: int, x_max: int, y_max: int, width: int, height: int, padding: int = BBOX_PADDING_PX
) -> Tuple[int, int, int, int]:
    """Add padding and enforce minimum bbox size for visibility."""
    x_min -= padding
    y_min -= padding
    x_max += padding
    y_max += padding
    x_min, y_min, x_max, y_max = _clamp_bbox(x_min, y_min, x_max, y_max, width, height)

    # Ensure visible rectangle even when landmarks are tightly clustered.
    if x_max <= x_min:
        x_max = min(width - 1, x_min + 2)
    if y_max <= y_min:
        y_max = min(height - 1, y_min + 2)
    return x_min, y_min, x_max, y_max


def detect_hands(frame, hands, mp_draw, mp_hands):
    """Detect hands, draw landmarks, and return metadata for each hand."""
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    rgb.flags.writeable = False
    results = hands.process(rgb)
    rgb.flags.writeable = True
    detected_hands: List[dict] = []

    if results.multi_hand_landmarks:
        for idx, hand_landmarks in enumerate(results.multi_hand_landmarks):
            mp_draw.draw_landmarks(frame, hand_landmarks, mp_hands.HAND_CONNECTIONS)

            h, w = frame.shape[:2]
            xs = [lm.x for lm in hand_landmarks.landmark]
            ys = [lm.y for lm in hand_landmarks.landmark]
            x_min = int(min(xs) * w)
            x_max = int(max(xs) * w)
            y_min = int(min(ys) * h)
            y_max = int(max(ys) * h)
            x_min, y_min, x_max, y_max = _expand_bbox(x_min, y_min, x_max, y_max, w, h)

            confidence = 0.0
            if results.multi_handedness and idx < len(results.multi_handedness):
                confidence = results.multi_handedness[idx].classification[0].score

            detected_hands.append(
                {
                    "landmarks": hand_landmarks.landmark,
                    "bbox": (x_min, y_min, x_max, y_max),
                    "confidence": confidence,
                }
            )

    return frame, detected_hands


def classify_gesture(raised_now: bool, state: GestureState, now: float, wrist_y: float = -1.0, index_tip_y: float = -1.0) -> str:
    """Return gesture label using debounced + cooldown logic."""
    if raised_now:
        state.raised_frames += 1
        state.lowered_frames = 0
        if (
            not state.is_hand_raised
            and state.raised_frames >= HAND_RAISE_MIN_FRAMES
            and now - state.last_raise_event_time >= COOLDOWN_SECONDS
        ):
            state.is_hand_raised = True
            state.last_raise_event_time = now
            print("[CV] Hand Raised confirmed.")
    else:
        state.lowered_frames += 1
        state.raised_frames = 0
        if state.is_hand_raised and state.lowered_frames >= HAND_LOWER_MIN_FRAMES:
            state.is_hand_raised = False
            print("[CV] Hand lowered.")

    if DEBUG_LOGS and (now - state.last_debug_log_time) >= DEBUG_LOG_INTERVAL_SECONDS:
        print(
            f"[CV] Gesture debug | wrist.y={wrist_y:.3f}, index_tip.y={index_tip_y:.3f}, "
            f"raised_now={raised_now}, raised_frames={state.raised_frames}, lowered_frames={state.lowered_frames}"
        )
        state.last_debug_log_time = now

    return "Hand Raised" if state.is_hand_raised else "Hand Not Raised"


def draw_overlay(frame, bbox: Tuple[int, int, int, int], label: str, confidence: float, fps: float):
    """Draw bbox, label, confidence and FPS."""
    x_min, y_min, x_max, y_max = bbox
    color = (0, 255, 0) if label == "Hand Raised" else (0, 0, 255)
    cv2.rectangle(frame, (x_min, y_min), (x_max, y_max), color, 3)
    cv2.putText(
        frame,
        f"{label} | conf: {confidence:.2f}",
        (x_min, max(20, y_min - 10)),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        color,
        2,
    )
    cv2.putText(
        frame,
        f"FPS: {fps:.1f}",
        (10, 30),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.8,
        (255, 255, 255),
        2,
    )


def main():
    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        print("Error: Could not open webcam.")
        return

    mp_hands = mp.solutions.hands
    mp_draw = mp.solutions.drawing_utils
    state = GestureState()

    print("Starting hand inference. Press 'q' to quit.")
    print("Rule: index tip (8) above wrist (0) => Hand Raised.")

    with mp_hands.Hands(
        model_complexity=0,
        max_num_hands=2,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.7,
    ) as hands:
        prev_time = time.time()
        while True:
            ret, frame = cap.read()
            if not ret:
                print("Error: Frame capture failed.")
                break

            frame = cv2.flip(frame, 1)
            now = time.time()
            dt = max(now - prev_time, 1e-6)
            fps = 1.0 / dt
            prev_time = now

            frame, detected_hands = detect_hands(frame, hands, mp_draw, mp_hands)
            if DEBUG_LOGS and (now - state.last_debug_log_time) >= DEBUG_LOG_INTERVAL_SECONDS:
                print(f"[CV] Hands detected: {len(detected_hands)}")
            if detected_hands:
                # Trigger "Hand Raised" if any detected hand satisfies the raise condition.
                raised_found = any(
                    hand["landmarks"][8].y < (hand["landmarks"][0].y - HAND_RAISE_Y_MARGIN)
                    for hand in detected_hands
                )
                primary_wrist_y = detected_hands[0]["landmarks"][0].y
                primary_index_tip_y = detected_hands[0]["landmarks"][8].y
                label_global = classify_gesture(
                    raised_found, state, now, wrist_y=primary_wrist_y, index_tip_y=primary_index_tip_y
                )

                for hand in detected_hands:
                    hand_label = "Hand Raised" if label_global == "Hand Raised" else "Hand Not Raised"
                    draw_overlay(frame, hand["bbox"], hand_label, hand["confidence"], fps)
                    if DEBUG_LOGS and (now - state.last_debug_log_time) >= DEBUG_LOG_INTERVAL_SECONDS:
                        x_min, y_min, x_max, y_max = hand["bbox"]
                        print(
                            f"[CV] Draw rectangle: ({x_min},{y_min}) -> ({x_max},{y_max}), "
                            f"label={hand_label}, conf={hand['confidence']:.2f}"
                        )
            else:
                state.lowered_frames += 1
                state.raised_frames = 0
                if state.is_hand_raised and state.lowered_frames >= HAND_LOWER_MIN_FRAMES:
                    state.is_hand_raised = False
                    print("[CV] Hand lost -> Hand Not Raised.")
                cv2.putText(
                    frame,
                    f"Hand Not Raised | FPS: {fps:.1f}",
                    (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.8,
                    (0, 0, 255),
                    2,
                )

            cv2.imshow("Hand Gesture Inference", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()