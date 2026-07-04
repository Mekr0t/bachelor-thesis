"""
detect_tiles.py
───────────────
Detekuje písmenkové dlaždice v capture_cropped.png a vráti ich
pixel-súradnice + klasifikovaný znak.

Použitie:
    from detect_tiles import detect_tiles

    tiles = detect_tiles("capture_cropped.png")
    # → [{'x': 678.3, 'y': 412.1, 'r': 12.5, 'class': 'A'}, ...]
"""

import cv2
import numpy as np
import pytesseract
import json
from collections import Counter
from pathlib import Path


# ── Konfigurácia ──────────────────────────────────────────────────────────────
MARKER_MIN_SCORE = 5
OCR_OUT_SIZE     = 120
CORNER_TO_ROT    = {'BL': 0, 'TL': 90, 'TR': 180, 'BR': 270}
TESSERACT_CFG    = ('--oem 3 --psm 10 '
                    '-c tessedit_char_whitelist=ABCDEFGHIJKLMNOPQRSTUVWXYZ')


# ── Interné pomocné funkcie ───────────────────────────────────────────────────

def _get_base_rot(rect):
    w2, h2 = rect[1]
    angle  = rect[2]
    return angle + 90 if w2 < h2 else angle


def _marker_score(patch_hsv):
    hs = patch_hsv[:, :, 0].flatten()
    ss = patch_hsv[:, :, 1].flatten()
    return int(np.sum(((hs < 85) | (hs > 115)) & (ss > 28)))


def _find_marker_corner(rect, hsv, H, W):
    cx2, cy2 = rect[0]
    w2,  h2  = rect[1]
    base_rot = _get_base_rot(rect)

    M = cv2.getRotationMatrix2D((cx2, cy2), base_rot, 1.0)
    rot_hsv = cv2.warpAffine(hsv, M, (W, H),
                             flags=cv2.INTER_NEAREST,
                             borderMode=cv2.BORDER_REPLICATE)
    side = int(max(w2, h2) / 2)
    y1 = max(0, int(cy2)-side);  y2 = min(H, int(cy2)+side)
    x1 = max(0, int(cx2)-side);  x2 = min(W, int(cx2)+side)
    crop_hsv = rot_hsv[y1:y2, x1:x2]
    ch, cw   = crop_hsv.shape[:2]
    m = max(4, int(min(ch, cw) * 0.25))

    slices = {
        'TL': (slice(0, m),     slice(0, m)),
        'TR': (slice(0, m),     slice(cw-m, cw)),
        'BL': (slice(ch-m, ch), slice(0, m)),
        'BR': (slice(ch-m, ch), slice(cw-m, cw)),
    }
    scores = {cn: _marker_score(crop_hsv[sy, sx])
              for cn, (sy, sx) in slices.items()}
    best = max(scores, key=scores.get)
    return best, scores[best]


def _extract_crop(rect, total_rot, img, H, W, out=OCR_OUT_SIZE):
    cx2, cy2 = rect[0]
    w2,  h2  = rect[1]
    M = cv2.getRotationMatrix2D((cx2, cy2), total_rot, 1.0)
    rotated = cv2.warpAffine(img, M, (W, H),
                             flags=cv2.INTER_CUBIC,
                             borderMode=cv2.BORDER_REPLICATE)
    side = int(max(w2, h2) / 2) + 10
    y1 = max(0, int(cy2)-side);  y2 = min(H, int(cy2)+side)
    x1 = max(0, int(cx2)-side);  x2 = min(W, int(cx2)+side)
    crop = rotated[y1:y2, x1:x2]
    if crop.size == 0:
        return None
    return cv2.resize(crop, (out, out), interpolation=cv2.INTER_CUBIC)


def _tile_to_bw(tile):
    h, w   = tile.shape[:2]
    inner  = tile[int(h*0.12):h-int(h*0.22), int(w*0.18):w-int(w*0.12)]
    if inner.size == 0:
        inner = tile
    big    = cv2.resize(inner, (200, 200), interpolation=cv2.INTER_CUBIC)
    gg     = cv2.cvtColor(big, cv2.COLOR_BGR2GRAY)
    _, bw  = cv2.threshold(gg, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    if bw.mean() < 128:
        bw = cv2.bitwise_not(bw)
    return cv2.copyMakeBorder(bw, 20, 20, 20, 20, cv2.BORDER_CONSTANT, value=255)


def _classify(rect, total_rot, img, H, W):
    votes = []
    for delta in [-5, 0, 5]:
        tile = _extract_crop(rect, total_rot + delta, img, H, W)
        if tile is None:
            continue
        bw = _tile_to_bw(tile)
        t  = pytesseract.image_to_string(bw, config=TESSERACT_CFG).strip()
        t  = ''.join(c for c in t if c.isalpha()).upper()
        if t:
            votes.append(t[0])
    if not votes:
        return '?'
    return Counter(votes).most_common(1)[0][0]


def _find_tiles(img, gray, hsv, H, W):
    """Vráti zoznam minAreaRect pre každú dlaždicu."""
    table_mask = cv2.inRange(hsv, np.array([5, 25, 70]), np.array([28, 220, 210]))
    k_big = np.ones((25, 25), np.uint8)
    table_mask = cv2.morphologyEx(table_mask, cv2.MORPH_CLOSE, k_big, iterations=3)
    table_mask = cv2.morphologyEx(table_mask, cv2.MORPH_OPEN,  k_big, iterations=2)
    paper_mask = cv2.bitwise_not(table_mask)

    dark_paper = cv2.bitwise_and(
        cv2.threshold(gray, 115, 255, cv2.THRESH_BINARY_INV)[1], paper_mask)
    dark_table = cv2.bitwise_and(
        cv2.threshold(gray,  80, 255, cv2.THRESH_BINARY_INV)[1], table_mask)
    combined = cv2.bitwise_or(dark_paper, dark_table)

    k3 = np.ones((3, 3), np.uint8)
    closed = cv2.morphologyEx(combined, cv2.MORPH_CLOSE, k3, iterations=1)

    contours, hierarchy = cv2.findContours(closed, cv2.RETR_CCOMP, cv2.CHAIN_APPROX_SIMPLE)
    hier = hierarchy[0]

    tiles = []
    seen  = set()
    for i, c in enumerate(contours):
        if hier[i][3] != -1 or hier[i][2] == -1:
            continue
        area = cv2.contourArea(c)
        if not (1500 < area < 5000):
            continue
        rect = cv2.minAreaRect(c)
        w2, h2 = rect[1]
        if w2 < 25 or h2 < 25 or max(w2, h2) / min(w2, h2) > 1.6:
            continue
        cx2, cy2 = rect[0]
        key = (round(cx2 / 20), round(cy2 / 20))
        if key in seen:
            continue
        seen.add(key)
        tiles.append(rect)

    unique_tiles = []
    for r in tiles:
        if not any(abs(r[0][0]-u[0][0]) < 25 and abs(r[0][1]-u[0][1]) < 25
                   for u in unique_tiles):
            unique_tiles.append(r)
    unique_tiles.sort(key=lambda r: (r[0][1], r[0][0]))
    return unique_tiles


# ── Hlavná funkcia ────────────────────────────────────────────────────────────

def detect_tiles(image_path: str,
                 save_json: bool = True,
                 save_debug: bool = True) -> list[dict]:
    """
    Detekuje a klasifikuje písmenkové dlaždice v capture_cropped.png.

    Args:
        image_path:  cesta k orezanému snímku (capture_cropped.png)
        save_json:   uloží results.json vedľa vstupného súboru
        save_debug:  uloží debug_ocr.png a debug_overlay.png

    Returns:
        list diktov: [{'x': float, 'y': float, 'r': float, 'class': str}, ...]
        Súradnice x, y sú pixel-stredy dlaždíc v capture_cropped obraze.
    """
    img = cv2.imread(image_path)
    if img is None:
        raise FileNotFoundError(f"Súbor nenájdený: {image_path}")

    H, W   = img.shape[:2]
    gray   = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)
    hsv    = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)
    base   = Path(image_path).with_suffix("")

    unique_tiles = _find_tiles(img, gray, hsv, H, W)
    print(f"Nájdených dlaždíc: {len(unique_tiles)}")

    json_results = []
    debug_items  = []   # (tile_img, total_rot, letter, marker_ok)

    for rect in unique_tiles:
        cx2, cy2  = rect[0]
        corner, score = _find_marker_corner(rect, hsv, H, W)
        base_rot      = _get_base_rot(rect)

        if score >= MARKER_MIN_SCORE:
            total_rot = base_rot + CORNER_TO_ROT[corner]
        else:
            total_rot = base_rot

        letter = _classify(rect, total_rot, img, H, W)
        tile   = _extract_crop(rect, total_rot, img, H, W)
        if tile is None:
            continue

        marker_info = f"marker({corner},{score})" if score >= MARKER_MIN_SCORE \
                      else f"NO_MARKER(score={score})"
        print(f"  ({cx2:.0f},{cy2:.0f})  {marker_info}  r={total_rot:+.1f}°  →  {letter}")

        json_results.append({
            'x':     round(float(cx2), 1),
            'y':     round(float(cy2), 1),
            'r':     round(float(total_rot), 1),
            'class': letter,
        })
        debug_items.append((tile, total_rot, letter, score >= MARKER_MIN_SCORE))

    # ── Uloženie výstupov ─────────────────────────────────────────────────────
    if save_json:
        json_path = str(base) + "_tiles.json"
        with open(json_path, 'w') as f:
            json.dump(json_results, f, indent=2)
        print(f"Uložené: {json_path}")

    if save_debug and debug_items:
        COLS    = 10
        LABEL_H = 30
        n       = len(debug_items)
        rows    = (n + COLS - 1) // COLS
        cell_h  = OCR_OUT_SIZE + LABEL_H
        grid    = np.ones((rows * cell_h, COLS * OCR_OUT_SIZE, 3), dtype=np.uint8) * 200

        for i, (tile, rot, letter, marker_ok) in enumerate(debug_items):
            r, c = divmod(i, COLS)
            y0 = r * cell_h + LABEL_H
            x0 = c * OCR_OUT_SIZE
            grid[y0:y0+OCR_OUT_SIZE, x0:x0+OCR_OUT_SIZE] = tile
            cv2.putText(grid, f"{rot:+.0f}d",
                        (x0+2, r*cell_h+13),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.3, (100,100,100), 1, cv2.LINE_AA)
            color = (0, 140, 0) if letter != '?' else (0, 0, 200)
            cv2.putText(grid, letter,
                        (x0+OCR_OUT_SIZE//2-7, r*cell_h+LABEL_H-3),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.65, color, 2, cv2.LINE_AA)
            border_color = (80, 80, 80) if marker_ok else (0, 0, 180)
            cv2.rectangle(grid,
                          (x0, r*cell_h),
                          (x0+OCR_OUT_SIZE-1, r*cell_h+cell_h-1),
                          border_color, 1)

        ocr_path = str(base) + "_debug_ocr.png"
        cv2.imwrite(ocr_path, grid)

        overlay = img.copy()
        for item in json_results:
            cx2, cy2 = item['x'], item['y']
            letter   = item['class']
            matching = [r for r in unique_tiles
                        if abs(r[0][0]-cx2) < 5 and abs(r[0][1]-cy2) < 5]
            if not matching:
                continue
            box = np.intp(cv2.boxPoints(matching[0]))
            color = (0, 200, 0) if letter != '?' else (0, 0, 200)
            cv2.drawContours(overlay, [box], 0, color, 2)
            tx, ty = int(cx2), int(cy2)
            cv2.putText(overlay, letter, (tx-10, ty+8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0,0,0), 4, cv2.LINE_AA)
            cv2.putText(overlay, letter, (tx-10, ty+8),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2, cv2.LINE_AA)

        overlay_path = str(base) + "_debug_overlay.png"
        cv2.imwrite(overlay_path, overlay)
        print(f"Uložené: {ocr_path}, {overlay_path}")

    classified = sum(1 for r in json_results if r['class'] != '?')
    print(f"Klasifikovaných: {classified}/{len(json_results)}")
    return json_results


# ── Standalone spustenie ──────────────────────────────────────────────────────
if __name__ == "__main__":
    import sys
    path = sys.argv[1] if len(sys.argv) > 1 else "capture_cropped.png"
    tiles = detect_tiles(path)
    print("\nJSON výstup:")
    print(json.dumps(tiles, indent=2))