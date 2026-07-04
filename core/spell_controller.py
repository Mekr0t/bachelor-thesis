"""
core/spell_controller.py
────────────────────────
Orchestruje celý pipeline: capture → calibrate → detect → spell_word.
Používa DobotReal.api priamo pre nízkoúrovňové pohyby.
"""

import os
import sys
import logging
import time
from typing import Dict, Any

logger = logging.getLogger(__name__)

# calibration.py, detect_tiles.py, spell_word.py sú v rovnakom priečinku (core/)
SPELL_DIR = os.path.dirname(os.path.abspath(__file__))

if SPELL_DIR not in sys.path:
    sys.path.insert(0, SPELL_DIR)

# Konfigurácia kamery a ciest
CAMERA_IDX   = 1
CAPTURE_PATH = os.path.join(SPELL_DIR, "capture.png")
CROPPED_PATH = os.path.join(SPELL_DIR, "capture_cropped.png")

# Pozícia pre fotenie
PHOTO_POSITION = {"x": 250, "y": 0, "z": 50, "r": -100}


class SpellController:
    """
    Vyskladá slovo pomocou kamery, kalibrácie a Dobot ramena.
    Vyžaduje DobotReal inštanciu (nie mock).
    """

    def __init__(self, dobot_real):
        """
        Args:
            dobot_real: inštancia DobotReal – potrebujeme dobot_real.api
        """
        self.dobot = dobot_real

    def _check_available(self) -> tuple[bool, str]:
        """Skontroluje či je robot pripojený a DLL dostupné."""
        if not self.dobot.is_connected or self.dobot.api is None:
            return False, "Robot nie je pripojený."
        try:
            import DobotDllType  # noqa
            import calibration    # noqa
            import detect_tiles   # noqa
            import spell_word     # noqa
        except ImportError as e:
            return False, f"Chýbajúci modul: {e}"
        return True, "OK"

    def _movj(self, dType, api, x, y, z, r, label=""):
        """Pomocná funkcia pre pohyb – čaká na dokončenie."""
        logger.info(f"  MOVJ [{label}] → x={x}, y={y}, z={z}, r={r}")
        idx = dType.SetPTPCmd(api, dType.PTPMode.PTPMOVJXYZMode, x, y, z, r)[0]
        while idx > dType.GetQueuedCmdCurrentIndex(api)[0]:
            dType.dSleep(100)

    def _move_to_photo_position(self) -> bool:
        """Presunie rameno na pozíciu pre fotenie."""
        import DobotDllType as dType
        api = self.dobot.api

        dType.SetPTPCommonParams(api, velocityRatio=25, accelerationRatio=25, isQueued=0)
        dType.SetQueuedCmdStartExec(api)

        self._movj(dType, api, 250,    0, 50, -100, label="foto_1")
        self._movj(dType, api, 150, -200, 50, -100, label="foto_2")
        self._movj(dType, api,  -50, -250, 50, -100, label="foto_3")

        time.sleep(0.5)
        return True

    def _return_from_photo_position(self) -> None:
        """Vráti rameno z pozície fotenia."""
        import DobotDllType as dType
        api = self.dobot.api

        self._movj(dType, api, 150, -200, 50, -100, label="return_2")
        self._movj(dType, api, 250,    0, 50, -100, label="return_1")

    def _capture(self) -> bool:
        """Odfotí a oreže snímok."""
        import cv2

        logger.info(f"Pokúšam sa otvoriť kameru idx={CAMERA_IDX}")
        cap = cv2.VideoCapture(CAMERA_IDX, cv2.CAP_DSHOW)
        if not cap.isOpened():
            # Skús aj bez CAP_DSHOW
            cap = cv2.VideoCapture(CAMERA_IDX)
        if not cap.isOpened():
            logger.error(f"Kamera {CAMERA_IDX} sa nedá otvoriť. Skús zmeniť CAMERA_IDX.")
            return False

        cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1920)
        cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 1080)
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*'MJPG'))
        cap.set(cv2.CAP_PROP_AUTOFOCUS, 0)
        cap.set(cv2.CAP_PROP_FOCUS, 10)

        for _ in range(30):
            cap.read()
        ret, frame = cap.read()
        cap.release()

        if not ret:
            logger.error("Kamera otvorená ale snímok sa nepodarilo načítať")
            return False

        cv2.imwrite(CAPTURE_PATH, frame)
        cropped = frame[:, 100:1300]
        cv2.imwrite(CROPPED_PATH, cropped)
        logger.info(f"Snímok uložený: {CROPPED_PATH}  velkost: {frame.shape}")
        return True

    def run(self, word: str) -> Dict[str, Any]:
        """
        Hlavná metóda – vykoná celý pipeline.

        Args:
            word: Slovo ktoré sa má vyskladať

        Returns:
            Dict s výsledkom: {"success": bool, "message": str, ...}
        """
        word = word.upper().strip()
        logger.info(f"SpellController: štartujem pre slovo '{word}'")

        # 1. Kontrola
        ok, msg = self._check_available()
        if not ok:
            logger.error(f"_check_available zlyhalo: {msg}")
            return {"success": False, "message": msg}

        import calibration as _cal
        from detect_tiles import detect_tiles
        from spell_word import spell_word
        import spell_word as _sw

        # Nastav spell_word aby používal rovnaký calibration modul
        _sw.pixel_to_robot = _cal.pixel_to_robot

        # 2. Presun na pozíciu pre fotenie
        logger.info("Presúvam na pozíciu pre fotenie...")
        self._move_to_photo_position()

        # 3. Capture
        logger.info("Fotím...")
        if not self._capture():
            return {"success": False, "message": f"Fotenie zlyhalo. Skontroluj CAMERA_IDX={CAMERA_IDX} a logy."}

        # Vráť rameno z pozície fotenia
        self._return_from_photo_position()

        # 4. Kalibrácia markerov
        logger.info("Kalibrácia...")
        try:
            _cal.calibrate(CROPPED_PATH)
        except Exception as e:
            logger.exception("Kalibrácia zlyhala")
            return {"success": False, "message": f"Kalibrácia zlyhala: {e}"}

        # 5. Detekcia dlaždíc
        logger.info("Detekujem dlaždice...")
        try:
            tiles = detect_tiles(CROPPED_PATH)
        except Exception as e:
            logger.exception("Detekcia zlyhala")
            return {"success": False, "message": f"Detekcia zlyhala: {e}"}

        if not tiles:
            return {"success": False, "message": "Žiadne dlaždice nenájdené."}

        # 6. Kontrola dostupnosti písmen
        available = {t["class"] for t in tiles}
        missing = [ch for ch in word if ch not in available]
        if missing:
            return {
                "success": False,
                "message": f"Chýbajúce dlaždice: {', '.join(set(missing))}",
                "available": sorted(available),
            }

        # 7. Skladanie slova
        logger.info(f"Skladám slovo '{word}'...")
        try:
            spell_word(self.dobot.api, tiles, word)
        except ValueError as e:
            return {"success": False, "message": str(e)}
        except Exception as e:
            logger.exception("Chyba pri skladaní slova")
            return {"success": False, "message": f"Chyba: {e}"}

        return {
            "success": True,
            "message": f"Slovo '{word}' úspešne vyskladané.",
            "word": word,
            "tiles_detected": len(tiles),
        }
