import os
import sys
import time
from collections import deque

import cv2
import mediapipe as mp
import numpy as np

from color_processing import (
    COLOR_SAMPLE_COUNT,
    COLOR_SAMPLE_HEIGHT,
    COLOR_SAMPLE_WIDTH,
    COLOR_SETTLE_SECONDS,
    dominant_color_bgr,
    stable_color,
)
from hand_gestures import (
    COLOR_SELECT_HOLD_SECONDS,
    GESTURE_HISTORY_SIZE,
    drawing_gesture,
    finger_extension_states,
    stable_gesture_from_history,
    two_fingers_gesture,
)


CAMERA_INDEX = int(os.environ.get("PAINT_CAMERA_INDEX", "0"))
CAMERA_INDEX_EXPLICIT = "PAINT_CAMERA_INDEX" in os.environ
# Kích thước khung hình và giới hạn dò camera.
CAMERA_WIDTH = 640
CAMERA_HEIGHT = 480
CAMERA_SCAN_LIMIT = 6
CAMERA_WARMUP_ATTEMPTS = 15
CAMERA_REQUIRED_CONSECUTIVE_FRAMES = 3
PANEL_WIDTH = 640
PANEL_HEIGHT = 480
PEN_THICKNESS = 10


def redraw_canvas(canvas, strokes):
    # Vẽ lại bảng từ danh sách nét để hỗ trợ hoàn tác và xóa bảng.
    canvas[:] = 255
    for color, points in strokes:
        if len(points) == 1:
            cv2.circle(canvas, points[0], PEN_THICKNESS // 2, color, -1, cv2.LINE_AA)
        else:
            cv2.polylines(
                canvas,
                [np.array(points, dtype=np.int32)],
                False,
                color,
                PEN_THICKNESS,
                cv2.LINE_AA,
            )


def draw_label(image, text, origin, color=(35, 35, 35), scale=0.65):
    # Vẽ một dòng chữ lên ảnh giao diện bằng OpenCV.
    cv2.putText(
        image,
        text,
        origin,
        cv2.FONT_HERSHEY_SIMPLEX,
        scale,
        color,
        2,
        cv2.LINE_AA,
    )


def open_camera():
    # Tìm camera đọc được nhiều khung hình liên tiếp và trả về khung đầu tiên.
    backend = cv2.CAP_AVFOUNDATION if sys.platform == "darwin" else cv2.CAP_ANY
    indices = [CAMERA_INDEX] if CAMERA_INDEX_EXPLICIT else range(CAMERA_SCAN_LIMIT)

    for index in indices:
        camera = cv2.VideoCapture(index, backend)
        if not camera.isOpened():
            camera.release()
            continue

        camera.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_WIDTH)
        camera.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_HEIGHT)
        consecutive_frames = 0
        last_frame = None
        for _ in range(CAMERA_WARMUP_ATTEMPTS):
            ok, frame = camera.read()
            if ok and frame is not None:
                consecutive_frames += 1
                last_frame = frame
                if consecutive_frames == CAMERA_REQUIRED_CONSECUTIVE_FRAMES:
                    return camera, index, last_frame
            else:
                consecutive_frames = 0
                last_frame = None
                time.sleep(0.1)
        camera.release()

    indices_text = str(CAMERA_INDEX) if CAMERA_INDEX_EXPLICIT else f"0-{CAMERA_SCAN_LIMIT - 1}"
    raise RuntimeError(
        f"Không nhận được hình ảnh từ camera index {indices_text}. "
        "Hãy cấp quyền Camera cho Terminal/VS Code trong System Settings > "
        "Privacy & Security > Camera, hoặc thử PAINT_CAMERA_INDEX=1 python app.py "
        "(có thể thử index 2 nếu cần)."
    )


def main():
    # Chạy vòng lặp webcam, nhận cử chỉ, lấy màu và vẽ lên bảng.
    camera, active_camera_index, first_frame = open_camera()
    print(f"Đang sử dụng camera index {active_camera_index}.")

    hands_api = mp.solutions.hands
    drawing_utils = mp.solutions.drawing_utils
    hand_tracker = hands_api.Hands(
        static_image_mode=False,
        max_num_hands=1,
        min_detection_confidence=0.7,
        min_tracking_confidence=0.65,
    )

    # Tạo bảng vẽ và các biến lưu trạng thái qua từng khung hình.
    canvas = np.full((PANEL_HEIGHT, PANEL_WIDTH, 3), 255, dtype=np.uint8)
    pen_color = (35, 35, 35)
    strokes = []
    active_stroke = None
    mode = "draw"
    samples = deque(maxlen=COLOR_SAMPLE_COUNT)
    settle_until = 0.0
    gesture_started = None
    gesture_history = deque(maxlen=GESTURE_HISTORY_SIZE)
    two_finger_armed = True
    previous_point = None

    try:
        while True:
            # Lấy khung hình mới; nếu mất tín hiệu thì mở lại camera và thử kết nối.
            if first_frame is not None:
                frame = first_frame
                first_frame = None
                ok = True
            else:
                ok, frame = camera.read()
            if not ok or frame is None:
                camera.release()
                camera, active_camera_index, frame = open_camera()
                first_frame = None
                print(f"Đã kết nối lại camera index {active_camera_index}.")

            frame = cv2.flip(frame, 1)
            frame = cv2.resize(frame, (CAMERA_WIDTH, CAMERA_HEIGHT))
            camera_panel = frame.copy()
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            result = hand_tracker.process(rgb_frame)
            hand_landmarks = None

            # Lấy các điểm mốc bàn tay và vẽ khung xương lên hình camera.
            if result.multi_hand_landmarks:
                hand_landmarks = result.multi_hand_landmarks[0]
                drawing_utils.draw_landmarks(
                    camera_panel,
                    hand_landmarks,
                    hands_api.HAND_CONNECTIONS,
                )

            now = time.monotonic()
            # Phân loại cử chỉ từng khung hình rồi lọc nhiễu qua lịch sử gần nhất.
            current_gesture = "missing"
            finger_states = None
            if hand_landmarks is not None:
                finger_states = finger_extension_states(
                    hand_landmarks,
                    CAMERA_WIDTH,
                    CAMERA_HEIGHT,
                )
                if two_fingers_gesture(finger_states):
                    current_gesture = "select"
                elif drawing_gesture(finger_states):
                    current_gesture = "draw"
                else:
                    current_gesture = "neutral"
            gesture_history.append(current_gesture)
            stable_gesture = stable_gesture_from_history(gesture_history)

            if stable_gesture in ("draw", "neutral", "missing"):
                two_finger_armed = True
                gesture_started = None
            elif stable_gesture == "select" and mode == "draw" and two_finger_armed:
                if gesture_started is None:
                    gesture_started = now
                elif now - gesture_started >= COLOR_SELECT_HOLD_SECONDS:
                    mode = "select"
                    samples.clear()
                    settle_until = now + COLOR_SETTLE_SECONDS
                    previous_point = None
                    two_finger_armed = False
            elif stable_gesture is None:
                gesture_started = None

            # Tạo vùng lấy mẫu nhỏ ở tâm ảnh; chỉ lấy màu sau khi vật đã ổn định.
            center_x = CAMERA_WIDTH // 2
            center_y = CAMERA_HEIGHT // 2
            box_width = COLOR_SAMPLE_WIDTH
            box_height = COLOR_SAMPLE_HEIGHT
            x1 = center_x - box_width // 2
            y1 = center_y - box_height // 2
            x2 = center_x + box_width // 2
            y2 = center_y + box_height // 2
            color_status = ""

            if mode == "select":
                cv2.rectangle(camera_panel, (x1, y1), (x2, y2), (0, 220, 255), 3)
                if now < settle_until:
                    color_status = "Hay dua vat can vao khung mau"
                else:
                    region = frame[y1:y2, x1:x2]
                    sample_bgr = dominant_color_bgr(region)
                    sample_hsv = cv2.cvtColor(
                        np.uint8([[sample_bgr]]), cv2.COLOR_BGR2HSV
                    )[0, 0]
                    samples.append(tuple(int(value) for value in sample_hsv))
                    color_status = f"Dang nhan dien mau: {len(samples)}/{COLOR_SAMPLE_COUNT}"

                    # Chốt màu sau khi đủ số mẫu ổn định rồi quay lại chế độ vẽ.
                    if len(samples) == COLOR_SAMPLE_COUNT:
                        pen_color = stable_color(samples)
                        mode = "draw"
                        gesture_started = None
                        previous_point = None
                        active_stroke = None

            # Chỉ vẽ khi cử chỉ ngón trỏ đã được xác nhận ổn định.
            if mode == "draw" and hand_landmarks is not None:
                index_tip = hand_landmarks.landmark[8]
                point = (
                    min(PANEL_WIDTH - 1, max(0, int(index_tip.x * PANEL_WIDTH))),
                    min(PANEL_HEIGHT - 1, max(0, int(index_tip.y * PANEL_HEIGHT))),
                )
                if stable_gesture == "draw":
                    if previous_point is None:
                        points = [point]
                        active_stroke = (pen_color, points)
                        strokes.append(active_stroke)
                        cv2.circle(
                            canvas,
                            point,
                            PEN_THICKNESS // 2,
                            pen_color,
                            -1,
                            cv2.LINE_AA,
                        )
                    elif point != previous_point:
                        active_stroke[1].append(point)
                        cv2.line(
                            canvas,
                            previous_point,
                            point,
                            pen_color,
                            PEN_THICKNESS,
                            cv2.LINE_AA,
                        )
                    previous_point = point
                else:
                    previous_point = None
                    active_stroke = None
                cv2.circle(
                    camera_panel,
                    point,
                    8,
                    pen_color,
                    -1,
                )
            else:
                previous_point = None
                active_stroke = None

            # Ghép hình camera, bảng vẽ, thanh trạng thái và các phím tắt.
            camera_header = np.full((52, PANEL_WIDTH, 3), 245, dtype=np.uint8)
            board_header = np.full((52, PANEL_WIDTH, 3), 245, dtype=np.uint8)
            draw_label(camera_header, "CAMERA", (18, 34))
            draw_label(board_header, "BANG VE", (18, 34))
            cv2.rectangle(board_header, (PANEL_WIDTH - 68, 11), (PANEL_WIDTH - 24, 40), pen_color, -1)

            finger_state_text = ""
            if finger_states is not None:
                finger_state_text = " ".join(
                    f"{name}{'+' if is_extended else '-'}"
                    for name, is_extended in zip(
                        ("T", "G", "A", "U"),
                        finger_states,
                    )
                )

            if mode == "select":
                status = color_status or "Giu hai ngon tay de chon mau"
            elif stable_gesture == "select":
                status = f"Da nhan dien chon mau [{finger_state_text}]"
            elif stable_gesture == "draw":
                status = f"Da nhan dien ve [{finger_state_text}]"
            elif hand_landmarks is None:
                status = "Chua thay tay | dua ban tay ro vao khung camera"
            else:
                status = (
                    f"Da thay tay [{finger_state_text}] | "
                    "chi tro de ve; tro+giua de chon mau"
                )
            footer = np.full((52, PANEL_WIDTH * 2, 3), 245, dtype=np.uint8)
            draw_label(footer, status, (18, 33), scale=0.56)
            draw_label(footer, "Z: hoan tac   C: xoa bang   Q / ESC: thoat", (800, 33), scale=0.52)

            window = np.vstack(
                [
                    np.hstack([camera_header, board_header]),
                    np.hstack([camera_panel, canvas]),
                    footer,
                ]
            )
            cv2.imshow("Ve bang tay - OpenCV", window)

            key = cv2.waitKey(1) & 0xFF
            # Xử lý thoát, hoàn tác nét gần nhất và xóa toàn bộ bảng vẽ.
            if key in (ord("q"), 27):
                break
            if key == ord("z"):
                if strokes:
                    strokes.pop()
                    redraw_canvas(canvas, strokes)
                previous_point = None
                active_stroke = None
            if key == ord("c"):
                strokes.clear()
                redraw_canvas(canvas, strokes)
                previous_point = None
                active_stroke = None
    finally:
        camera.release()
        hand_tracker.close()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
