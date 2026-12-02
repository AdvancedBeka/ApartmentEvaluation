"""Технический модуль: резкость, экспозиция и шум.

Пороги предварительные, как и зафиксировано в НИРМ 03: их нужно
калибровать на размеченной выборке. Шкала на выходе та же, 1–5.
T = 0,50·Tрезк + 0,30·Tэксп + 0,20·Tшум.
"""

import io
import math

import cv2
import numpy as np
from PIL import Image, ImageOps

LONG_SIDE = 1024
ENHANCE_LONG_SIDE = 1600


def _clip(value: float) -> float:
    return max(1.0, min(5.0, value))


def _map_log(variance: float, low: float, high: float) -> float:
    if variance <= 1:
        return 1.0
    position = (math.log10(variance) - low) / (high - low)
    return _clip(1 + 4 * position)


def prepare(image_rgb: np.ndarray) -> np.ndarray:
    height, width = image_rgb.shape[:2]
    long_side = max(height, width)
    if long_side <= LONG_SIDE:
        return image_rgb
    scale = LONG_SIDE / long_side
    return cv2.resize(
        image_rgb,
        (int(width * scale), int(height * scale)),
        interpolation=cv2.INTER_AREA,
    )


def analyze_technical(image_rgb: np.ndarray) -> dict:
    frame = prepare(image_rgb)
    gray = cv2.cvtColor(frame, cv2.COLOR_RGB2GRAY)
    sharpness = float(cv2.Laplacian(gray, cv2.CV_64F).var())
    dark_share = float(np.mean(gray < 20))
    bright_share = float(np.mean(gray > 235))
    exposure_bad = dark_share + bright_share
    smoothed = cv2.GaussianBlur(gray, (5, 5), 0)
    noise = float(np.std(gray.astype(np.float32) - smoothed.astype(np.float32)))

    sharpness_score = _map_log(sharpness, low=1.3, high=3.0)
    exposure_score = _clip(5 - 4 * (exposure_bad / 0.45))
    noise_score = _clip(5 - 4 * max(0.0, noise - 2.0) / 12.0)
    technical = 0.50 * sharpness_score + 0.30 * exposure_score + 0.20 * noise_score

    return {
        "sharpness_var": round(sharpness, 1),
        "dark_share": round(dark_share, 3),
        "bright_share": round(bright_share, 3),
        "noise": round(noise, 2),
        "T_sharp": round(sharpness_score, 2),
        "T_exposure": round(exposure_score, 2),
        "T_noise": round(noise_score, 2),
        "T": round(technical, 2),
    }


def _soft_white_balance(rgb: np.ndarray) -> np.ndarray:
    img = rgb.astype(np.float32)
    means = img.mean(axis=(0, 1))
    avg = float(means.mean())
    if avg < 1.0:
        return rgb
    gains = np.clip(avg / np.maximum(means, 1.0), 0.90, 1.12)
    # Mix gently with neutral so warm interiors stay natural
    gains = 1.0 + (gains - 1.0) * 0.65
    balanced = np.clip(img * gains, 0, 255)
    return balanced.astype(np.uint8)


def _adaptive_gamma(l_channel: np.ndarray) -> np.ndarray:
    mean_l = float(l_channel.mean())
    if mean_l < 155.0:
        gamma = max(0.76, 0.92 - max(0.0, 145.0 - mean_l) / 360.0)
    elif mean_l > 188.0:
        gamma = min(1.08, 1.0 + (mean_l - 188.0) / 400.0)
    else:
        gamma = 0.96
    lut = np.array([min(255, int(round(((i / 255.0) ** gamma) * 255.0))) for i in range(256)], dtype=np.uint8)
    return cv2.LUT(l_channel, lut)


def enhance_photo(raw_bytes: bytes) -> bytes:
    """Мягкая коррекция света, контраста и резкости для фото интерьера."""
    image = ImageOps.exif_transpose(Image.open(io.BytesIO(raw_bytes))).convert("RGB")
    width, height = image.size
    long_side = max(width, height)
    if long_side > ENHANCE_LONG_SIDE:
        scale = ENHANCE_LONG_SIDE / long_side
        image = image.resize((int(width * scale), int(height * scale)), Image.Resampling.LANCZOS)

    rgb = np.array(image, dtype=np.uint8)
    rgb = _soft_white_balance(rgb)

    lab = cv2.cvtColor(rgb, cv2.COLOR_RGB2LAB)
    l_ch, a_ch, b_ch = cv2.split(lab)
    l_lifted = _adaptive_gamma(l_ch)
    clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
    l_clahe = clahe.apply(l_lifted)
    l_out = cv2.addWeighted(l_clahe, 0.45, l_lifted, 0.55, 0)
    enhanced = cv2.cvtColor(cv2.merge((l_out, a_ch, b_ch)), cv2.COLOR_LAB2RGB)

    # Gentle saturation lift for fresher interiors
    hsv = cv2.cvtColor(enhanced, cv2.COLOR_RGB2HSV).astype(np.float32)
    hsv[:, :, 1] = np.clip(hsv[:, :, 1] * 1.08, 0, 255)
    enhanced = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)

    # Subtle unsharp mask for clean furniture and wall edges
    blurred = cv2.GaussianBlur(enhanced, (0, 0), 1.2)
    sharpened = cv2.addWeighted(enhanced, 1.26, blurred, -0.26, 0)

    out = io.BytesIO()
    Image.fromarray(sharpened).save(out, format="JPEG", quality=90, optimize=True)
    return out.getvalue()

