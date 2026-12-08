import cv2
import numpy as np


COLOR_SAMPLE_COUNT = 45
COLOR_SETTLE_SECONDS = 1.25
COLOR_SAMPLE_WIDTH = 50
COLOR_SAMPLE_HEIGHT = 50


def dominant_color_bgr(region):
    # Tìm màu chủ đạo trong vùng ảnh và trả về theo thứ tự kênh BGR.
    hsv = cv2.cvtColor(region, cv2.COLOR_BGR2HSV)
    saturated = hsv[:, :, 1] >= 45
    bright_enough = hsv[:, :, 2] >= 40
    colored_pixels = hsv[saturated & bright_enough]

    if colored_pixels.size == 0:
        return tuple(int(channel) for channel in np.median(region, axis=(0, 1)))

    hue_counts = np.bincount(colored_pixels[:, 0], minlength=180)
    dominant_hue = int(np.argmax(hue_counts))
    hue_distance = np.minimum(
        (colored_pixels[:, 0].astype(np.int16) - dominant_hue) % 180,
        (dominant_hue - colored_pixels[:, 0].astype(np.int16)) % 180,
    )
    dominant_pixels = colored_pixels[hue_distance <= 5]
    sample_hsv = np.array(
        [
            [
                dominant_hue,
                int(np.median(dominant_pixels[:, 1])),
                int(np.median(dominant_pixels[:, 2])),
            ]
        ],
        dtype=np.uint8,
    )
    return tuple(
        int(channel)
        for channel in cv2.cvtColor(sample_hsv.reshape(1, 1, 3), cv2.COLOR_HSV2BGR)[0, 0]
    )


def stable_color(samples):
    # Gộp mẫu HSV qua nhiều khung hình để giảm nhiễu trước khi chọn màu bút.
    hues = np.array([sample[0] for sample in samples], dtype=np.uint8)
    hue_counts = np.bincount(hues, minlength=180)
    dominant_hue = int(np.argmax(hue_counts))
    hue_distance = np.minimum(
        (hues.astype(np.int16) - dominant_hue) % 180,
        (dominant_hue - hues.astype(np.int16)) % 180,
    )
    matching = np.array(samples, dtype=np.uint8)[hue_distance <= 8]
    median_hsv = np.array(
        [
            [
                dominant_hue,
                int(np.median(matching[:, 1])),
                int(np.median(matching[:, 2])),
            ]
        ],
        dtype=np.uint8,
    )
    return tuple(
        int(channel)
        for channel in cv2.cvtColor(median_hsv.reshape(1, 1, 3), cv2.COLOR_HSV2BGR)[0, 0]
    )
