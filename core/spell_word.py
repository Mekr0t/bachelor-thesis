"""
spell_word.py
─────────────
Vyskladá slovo pomocou Dobot ramena z detekovaných dlaždíc.

Rotačná logika:
  target_r = tile_r - 90          (korekcia osi kamery voči robotovi)
  Ak |target_r| <= R_SAFE (130):  otočí priamo, položí
  Inak (napr. tile_r=270 → target_r=180):
    krok 1 – otočí o ±130, položí, pustí
    krok 2 – zdvihne 10 mm, efektor na r=0, zdvihne písmenko, dorotuje o zvyšok, položí

r-- = otáčanie efektora po hodinových ručičkách (CW).

Použitie:
    from spell_word import spell_word
    spell_word(api, tiles, "AHOJ")
"""

import time
from core.calibration import pixel_to_robot, Z_ON_PAPER, Z_OFF_PAPER

# ── Cieľové pozície pre kladené písmená ──────────────────────────────────────
PLACE_X       = 300
PLACE_Y_START =  90
PLACE_Y_STEP  =  30

# ── Z výšky ───────────────────────────────────────────────────────────────────
Z_TRAVEL      =  50.0
Z_PLACE       = -63.0
SUCTION_DELAY =   1.0
RETURN_DELAY  =   5.0

# ── Rotačný bezpečný limit ────────────────────────────────────────────────────
R_SAFE = 130   # fyzický limit je ±150, používame 130 s rezervou


# ── Pohybové pomocné funkcie ──────────────────────────────────────────────────

def _movj(api, dType, x, y, z, r, label=""):
    print(f"  MOVJ [{label}] → x={x:.1f} y={y:.1f} z={z:.1f} r={r:.1f}")
    idx = dType.SetPTPCmd(api, dType.PTPMode.PTPMOVJXYZMode, x, y, z, r)[0]
    while idx > dType.GetQueuedCmdCurrentIndex(api)[0]:
        dType.dSleep(100)


def _suction(api, dType, on: bool):
    val = 1 if on else 0
    dType.SetEndEffectorSuctionCup(api, val, val, isQueued=0)


def _pick(api, dType, rx, ry, rz):
    """Zdvihne písmeno z (rx, ry, rz) pri r=0."""
    _movj(api, dType, rx, ry, Z_TRAVEL, 0.0, label="nad pick")
    _movj(api, dType, rx, ry, rz,       0.0, label="pick down")
    _suction(api, dType, on=True)
    time.sleep(SUCTION_DELAY)
    _movj(api, dType, rx, ry, Z_TRAVEL, 0.0, label="pick up")


def _place_with_rotation(api, dType, rx, ry, rz, target_r: float):
    """
    Ide nad (rx, ry) pri r=0, otočí na target_r a položí.

    Ak |target_r| > R_SAFE:
      krok 1 – otočí o sign(target_r)*R_SAFE, položí, pustí
      krok 2 – zdvihne 10 mm, resetuje r=0, zdvihne písmenko,
                dorotuje o zvyšok (target_r - partial), položí
    """
    _movj(api, dType, rx, ry, Z_TRAVEL, 0.0, label="nad place")

    if abs(target_r) <= R_SAFE:
        # Priama rotácia a kladenie
        _movj(api, dType, rx, ry, Z_TRAVEL, target_r,   label="rotate")
        _movj(api, dType, rx, ry, rz,       target_r,   label="place down")
        _suction(api, dType, on=False)
        time.sleep(0.3)
        _movj(api, dType, rx, ry, Z_TRAVEL, target_r,   label="place up")
    else:
        partial_r   = R_SAFE if target_r > 0 else -R_SAFE
        remaining_r = target_r - partial_r   # vždy v ±50, teda v limite

        # Krok 1: otočí o ±R_SAFE, položí
        _movj(api, dType, rx, ry, Z_TRAVEL,   partial_r,   label="rotate partial")
        _movj(api, dType, rx, ry, rz,         partial_r,   label="krok1: place down")
        _suction(api, dType, on=False)
        # Zdvihni o 10 mm, resetuj efektor na r=0 (písmeno leží na stole)
        _movj(api, dType, rx, ry, rz + 10.0,  partial_r,   label="zdvihni 10mm")
        _movj(api, dType, rx, ry, rz + 10.0,  0.0,         label="reset r=0")
        # Krok 2: zdvihni písmeno, dorotuj, polož
        _movj(api, dType, rx, ry, rz,         0.0,         label="krok2: pick down")
        _suction(api, dType, on=True)
        time.sleep(SUCTION_DELAY)
        _movj(api, dType, rx, ry, rz + 10.0,   0.0,         label="krok2: pick up")
        _movj(api, dType, rx, ry, rz + 10.0,   remaining_r, label="dorotuj")
        _movj(api, dType, rx, ry, rz,         remaining_r, label="krok2: place down")
        _suction(api, dType, on=False)
        time.sleep(0.3)
        _movj(api, dType, rx, ry, Z_TRAVEL,   remaining_r, label="place up")


# ── Hlavná funkcia ────────────────────────────────────────────────────────────

def spell_word(api, tiles: list[dict], word: str, dry_run: bool = False):
    """
    Vyskladá slovo pomocou ramena Dobot.

    Args:
        api:      Dobot API objekt (z dType.load())
        tiles:    výstup z detect_tiles() –
                  [{'x': px, 'y': py, 'r': float, 'class': 'A'}, ...]
        word:     slovo ktoré sa má vyskladať, napr. "AHOJ"
        dry_run:  ak True, len vypíše plán bez pohybu ramena
    """
    import DobotDllType as dType

    word = word.upper().strip()
    print(f"\n=== Skladám slovo: '{word}' ===")

    available: dict[str, list[dict]] = {}
    for t in tiles:
        available.setdefault(t['class'], []).append(t)

    # Skontroluj dostupnosť
    needed: dict[str, int] = {}
    for ch in word:
        needed[ch] = needed.get(ch, 0) + 1
    missing = [f"'{ch}' (potrebujem {n}, mám {len(available.get(ch, []))})"
               for ch, n in needed.items() if len(available.get(ch, [])) < n]
    if missing:
        raise ValueError(f"Chýbajúce dlaždice: {', '.join(missing)}")

    # Zostav plán
    plan = []
    used = {ch: list(lst) for ch, lst in available.items()}
    for i, ch in enumerate(word):
        src = used[ch].pop(0)
        src_rx, src_ry, src_rz = pixel_to_robot(src['x'], src['y'])

        # target_r: uhol efektora nutný na správne otočenie písmena
        #   tile_r=0   → target_r=-90  (CV 0° = treba otočiť o -90°)
        #   tile_r=90  → target_r=0    (CV 90° = už správne)
        #   tile_r=270 → target_r=180  (dvojkrokové)
        raw_r    = src.get('r', 0.0) - 90
        target_r = raw_r % 360
        if target_r > 180:
            target_r -= 360            # normalizuj na (-180, 180]

        plan.append({
            'letter':   ch,
            'src_pix':  (src['x'], src['y']),
            'src_rob':  (src_rx, src_ry, src_rz),
            'dst_rob':  (PLACE_X, PLACE_Y_START - i * PLACE_Y_STEP, Z_PLACE),
            'target_r': target_r,
        })

    # Vypíš plán
    print(f"{'#':<3} {'CH':<4} {'src pixel':<16} {'src robot':<26} {'dst robot':<26} target_r")
    for i, p in enumerate(plan):
        sp = f"({p['src_pix'][0]:.0f},{p['src_pix'][1]:.0f})"
        sr = f"({p['src_rob'][0]:.1f},{p['src_rob'][1]:.1f},{p['src_rob'][2]:.1f})"
        dr = f"({p['dst_rob'][0]:.1f},{p['dst_rob'][1]:.1f},{p['dst_rob'][2]:.1f})"
        flag = "  [2-step]" if abs(p['target_r']) > R_SAFE else ""
        print(f"  {i:<3} {p['letter']:<4} {sp:<16} {sr:<26} {dr:<26} {p['target_r']:+.1f}°{flag}")

    if dry_run:
        print("\n[DRY RUN] Rameno sa nepohlo.")
        return plan

    for i, p in enumerate(plan):
        print(f"\n── Písmeno {i+1}/{len(plan)}: '{p['letter']}' target_r={p['target_r']:+.1f}° ──")
        _pick(api, dType, *p['src_rob'])
        _place_with_rotation(api, dType, *p['dst_rob'], p['target_r'])

    print(f"\n✓ Slovo '{word}' vyskladané.")
    print(f"Čakám {RETURN_DELAY:.0f} sekúnd...")
    time.sleep(RETURN_DELAY)

    # Vráť dlaždice na pôvodné miesta (reverzná rotácia)
    print("\nVraciam dlaždice...")
    for i, p in enumerate(plan):
        print(f"\n── Vraciam {i+1}/{len(plan)}: '{p['letter']}' ──")
        _pick(api, dType, *p['dst_rob'])
        _place_with_rotation(api, dType, *p['src_rob'], 0.0)

    print(f"\n✓ Všetky dlaždice vrátené.")
    return plan


if __name__ == "__main__":
    import sys, json
    from core.calibration import calibrate

    img_path = sys.argv[1] if len(sys.argv) > 1 else "capture_cropped.png"
    word     = sys.argv[2] if len(sys.argv) > 2 else "AHOJ"

    calibrate(img_path)
    with open(img_path.replace(".png", "_tiles.json")) as f:
        tiles = json.load(f)

    spell_word(api=None, tiles=tiles, word=word, dry_run=True)
