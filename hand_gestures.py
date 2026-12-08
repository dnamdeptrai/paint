from math import dist


GESTURE_HISTORY_SIZE = 9
GESTURE_CONFIRMATION_FRAMES = 7
COLOR_SELECT_HOLD_SECONDS = 0.8


def is_finger_extended(hand_landmarks, tip_index, pip_index, mcp_index, frame_width, frame_height):
    # Kiểm tra ngón tay duỗi dựa trên hướng khớp trong ảnh và chiều sâu.

    def point(index):
        # Đổi điểm mốc MediaPipe từ tọa độ chuẩn hóa sang pixel.
        landmark = hand_landmarks.landmark[index]
        return (
            landmark.x * frame_width,
            landmark.y * frame_height,
            landmark.z * frame_width,
        )

    mcp = point(mcp_index)
    pip = point(pip_index)
    tip = point(tip_index)
    palm_width = dist(point(5)[:2], point(17)[:2])

    def projected_extension(start, joint, end):
        # Đo độ duỗi và độ thẳng hàng của ngón theo các khớp.
        axis = tuple(
            joint[dimension] - start[dimension]
            for dimension in range(len(start))
        )
        segment = tuple(
            end[dimension] - joint[dimension]
            for dimension in range(len(start))
        )
        axis_length = dist(start, joint)
        segment_length = dist(joint, end)
        if axis_length == 0 or segment_length == 0:
            return 0.0, 0.0
        projection = sum(
            segment[dimension] * axis[dimension]
            for dimension in range(len(start))
        ) / axis_length
        return projection, projection / segment_length

    image_extension, image_alignment = projected_extension(
        mcp[:2], pip[:2], tip[:2]
    )
    threshold = max(10.0, palm_width * 0.15)
    if image_extension > threshold and image_alignment > 0.65:
        return True

    depth_extension, depth_alignment = projected_extension(mcp, pip, tip)
    return (
        depth_extension > max(24.0, palm_width * 0.24)
        and depth_alignment > 0.93
        and image_extension > -threshold * 0.5
    )


def finger_extension_states(hand_landmarks, frame_width, frame_height):
    # Trả về trạng thái duỗi/gập theo thứ tự: trỏ, giữa, áp út, út.
    return (
        is_finger_extended(hand_landmarks, 8, 6, 5, frame_width, frame_height),
        is_finger_extended(hand_landmarks, 12, 10, 9, frame_width, frame_height),
        is_finger_extended(hand_landmarks, 16, 14, 13, frame_width, frame_height),
        is_finger_extended(hand_landmarks, 20, 18, 17, frame_width, frame_height),
    )


def two_fingers_gesture(finger_states):
    # Nhận cử chỉ chọn màu khi ngón trỏ và giữa duỗi, áp út và út gập.
    index_up, middle_up, ring_up, pinky_up = finger_states
    return index_up and middle_up and not ring_up and not pinky_up


def drawing_gesture(finger_states):
    # Nhận cử chỉ vẽ khi chỉ ngón trỏ duỗi.
    index_up, middle_up, ring_up, pinky_up = finger_states
    return index_up and not middle_up and not ring_up and not pinky_up


def stable_gesture_from_history(gesture_history):
    # Lọc nhiễu bằng cách chờ cử chỉ xuất hiện đủ số khung hình.
    for gesture in ("select", "draw", "neutral", "missing"):
        if gesture_history.count(gesture) >= GESTURE_CONFIRMATION_FRAMES:
            return gesture
    return None
