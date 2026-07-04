"""
calibration.py
──────────────
Automatická detekcia zelených kalibračných markerov + lineárny prepočet pixel→robot.

Použitie:
    from calibration import calibrate, pixel_to_robot

    calibrate("capture_cropped.png")
    rx, ry, rz = pixel_to_robot(px, py)
"""

import cv2
import numpy as np

# ── Robot súradnice markerov (mm) ─────────────────────────────────────────────
TL_ROB = (164,  79)
TR_ROB = (300,  81)
BL_ROB = (161, -90)
BR_ROB = (298, -88)

Z_ON_PAPER  = -65.0
Z_OFF_PAPER = -75.0

# ── Oblasť hľadania markerov (stredný papier, ignoruj robota) ─────────────────
SEARCH_X_MIN = 470
SEARCH_Y_MIN = 290
SEARCH_Y_MAX = 760

# Interné koeficienty
_rx_scale  = None
_rx_offset = None
_ry_scale  = None
_ry_offset = None


def _detect_green_squares(img: np.ndarray) -> list[tuple[int, int]]:
    """Detekuje 4 zelené kalibrační markery, vráti [(cx,cy),...] ako [TL,TR,BL,BR]."""
    roi = img[SEARCH_Y_MIN:SEARCH_Y_MAX, SEARCH_X_MIN:]
    hsv = cv2.cvtColor(roi, cv2.COLOR_BGR2HSV)

    mask = cv2.inRange(hsv, np.array([40, 40, 40]), np.array([90, 255, 255]))
    k    = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  k, iterations=2)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k, iterations=2)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    blobs = []
    for cnt in contours:
        area = cv2.contourArea(cnt)
        if area < 100 or area > 80000:
            continue
        x, y, bw, bh = cv2.boundingRect(cnt)
        if not (0.3 < bw / bh < 3.0):
            continue
        cx = x + SEARCH_X_MIN + bw // 2
        cy = y + SEARCH_Y_MIN + bh // 2
        blobs.append((int(area), cx, cy))

    blobs.sort(key=lambda b: -b[0])
    blobs = blobs[:4]

    if len(blobs) != 4:
        raise ValueError(f"Detekcia markerov zlyhala: nájdených {len(blobs)}/4.")

    # Zoradi TL, TR, BL, BR  (podľa Y potom X)
    pts = sorted([(cx, cy) for _, cx, cy in blobs], key=lambda p: (p[1], p[0]))
    top    = sorted(pts[:2], key=lambda p: p[0])   # menší X = TL
    bottom = sorted(pts[2:], key=lambda p: p[0])   # menší X = BL
    return top + bottom   # TL, TR, BL, BR


def calibrate(image_path: str, debug: bool = True):
    """Načíta obrázok, detekuje markery a nastaví lineárny prepočet."""
    global _rx_scale, _rx_offset, _ry_scale, _ry_offset

    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Súbor nenájdený: {image_path}")

    TL_px, TR_px, BL_px, BR_px = _detect_green_squares(img)

    # robot_x závisí od pixel_x  (TL→TR)
    _rx_scale  = (TR_ROB[0] - TL_ROB[0]) / (TR_px[0] - TL_px[0])
    _rx_offset = TL_ROB[0] - _rx_scale * TL_px[0]

    # robot_y závisí od pixel_y  (TL→BL, inverzný smer)
    _ry_scale  = (BL_ROB[1] - TL_ROB[1]) / (BL_px[1] - TL_px[1])
    _ry_offset = TL_ROB[1] - _ry_scale * TL_px[1]

    print(f"Kalibrácia OK:")
    print(f"  robot_x = {_rx_scale:.5f} * pixel_x + {_rx_offset:.3f}")
    print(f"  robot_y = {_ry_scale:.5f} * pixel_y + {_ry_offset:.3f}")
    print(f"  TL={TL_px} TR={TR_px} BL={BL_px} BR={BR_px}")

    if debug:
        vis = img.copy()
        cv2.rectangle(vis,
                      (SEARCH_X_MIN, SEARCH_Y_MIN),
                      (img.shape[1], SEARCH_Y_MAX),
                      (255, 200, 0), 2)
        for label, (px, py) in zip(["TL","TR","BL","BR"],
                                    [TL_px, TR_px, BL_px, BR_px]):
            cv2.circle(vis, (px, py), 12, (0, 0, 255), -1)
            cv2.putText(vis, label, (px + 14, py - 8),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.0, (0, 0, 255), 2)
        dbg = image_path.replace(".png", "_calib_debug.jpg")
        cv2.imwrite(dbg, vis)
        print(f"  Debug: {dbg}")


def pixel_to_robot(px: float, py: float) -> tuple[float, float, float]:
    """Prevedie pixel (px, py) na robot súradnice (rx, ry, rz)."""
    if _rx_scale is None:
        raise RuntimeError("Najprv zavolaj calibrate().")

    rx = round(_rx_scale * px + _rx_offset, 2)
    ry = round(_ry_scale * py + _ry_offset, 2)
    rz = Z_ON_PAPER if (155 <= rx <= 310 and -110 <= ry <= 105) else Z_OFF_PAPER

    return rx, ry, rz


if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "capture_cropped.png"
    calibrate(path)