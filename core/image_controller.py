"""
core/image_controller.py
Odfotí pracovnú plochu a pošle snímok do VL modelu na popis.
"""

import os
import base64
import logging
import time
from typing import Dict, Any

logger = logging.getLogger(__name__)

from config.settings import app_config

CONTROLLER_DIR = os.path.dirname(os.path.abspath(__file__))
CAPTURE_PATH = os.path.join(CONTROLLER_DIR, "capture.png")
CROPPED_PATH = os.path.join(CONTROLLER_DIR, "capture_cropped.png")

VISION_SYSTEM_PROMPT = (
    "Si asistent na rozpoznávanie objektov. "
    "Na obrázku vidíš pracovnú plochu robotického ramena. "
    "Ignoruj: kalibračný papier (papier so 4 zelenými štvorcami), pracovný stôl, pozadie a robotické rameno. "
    "Popis stručne a jasne po slovensky len hlavný objekt v strede obrázku. "
    "Ak v strede nie je žiadny výrazný objekt, povedz to."
)


class ImageController:
    """Odfotí plochu a vráti popis obsahu cez VL model."""

    def __init__(self, dobot_real):
        self.dobot = dobot_real

    def _movj(self, dType, api, x, y, z, r, label=""):
        logger.info(f"  MOVJ [{label}] → x={x}, y={y}, z={z}, r={r}")
        idx = dType.SetPTPCmd(api, dType.PTPMode.PTPMOVJXYZMode, x, y, z, r)[0]
        while idx > dType.GetQueuedCmdCurrentIndex(api)[0]:
            dType.dSleep(100)

    def _move_to_photo_position(self):
        import DobotDllType as dType
        api = self.dobot.api
        dType.SetPTPCommonParams(api, velocityRatio=25, accelerationRatio=25, isQueued=0)
        dType.SetQueuedCmdStartExec(api)
        self._movj(dType, api,  250,    0, 50, -100, label="foto_1")
        self._movj(dType, api,  150, -200, 50, -100, label="foto_2")
        self._movj(dType, api,  -50, -250, 50, -100, label="foto_3")
        time.sleep(0.5)

    def _return_from_photo_position(self):
        import DobotDllType as dType
        api = self.dobot.api
        self._movj(dType, api, 150, -200, 50, -100, label="return_2")
        self._movj(dType, api, 250,    0, 50, -100, label="return_1")

    def _capture(self) -> bool:
        import cv2
        camera_idx = app_config.camera_index
        logger.info(f"Pokúšam sa otvoriť kameru idx={camera_idx}")
        cap = cv2.VideoCapture(camera_idx, cv2.CAP_DSHOW)
        if not cap.isOpened():
            cap = cv2.VideoCapture(camera_idx)
        if not cap.isOpened():
            logger.error(f"Kamera {camera_idx} sa nedá otvoriť.")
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
            logger.error("Snímok sa nepodarilo načítať")
            return False

        cv2.imwrite(CAPTURE_PATH, frame)
        cropped = frame[:, 100:1300]
        cv2.imwrite(CROPPED_PATH, cropped)
        logger.info(f"Snímok uložený: {CROPPED_PATH}  velkost: {frame.shape}")
        return True

    def _describe_image(self, image_path: str) -> str:
        from openai import OpenAI
        from config.settings import llm_config

        with open(image_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("utf-8")

        client = OpenAI(base_url=llm_config.base_url, api_key=llm_config.api_key)
        response = client.chat.completions.create(
            model=llm_config.model_name,
            messages=[
                {"role": "system", "content": VISION_SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {"url": f"data:image/png;base64,{b64}"}
                        },
                        {"type": "text", "text": "Čo vidíš na obrázku?"}
                    ]
                }
            ],
            temperature=0.3,
            max_tokens=256,
        )
        return response.choices[0].message.content or ""

    def run(self) -> Dict[str, Any]:
        """Presunie rameno, odfotí plochu, vráti sa a vráti popis od VL modelu."""
        if not self.dobot.is_connected or self.dobot.api is None:
            return {"success": False, "message": "Robot nie je pripojený."}

        logger.info("ImageController: presúvam rameno mimo záberu...")
        self._move_to_photo_position()

        logger.info("ImageController: fotím...")
        if not self._capture():
            return {
                "success": False,
                "message": f"Fotenie zlyhalo. Skontroluj camera_index={app_config.camera_index} a logy."
            }

        logger.info("ImageController: vraciam rameno...")
        self._return_from_photo_position()

        logger.info("ImageController: posielam do VL modelu...")
        try:
            description = self._describe_image(CROPPED_PATH)
        except Exception as e:
            logger.exception("Chyba pri opise obrázku")
            return {"success": False, "message": f"Chyba VL modelu: {e}"}

        return {"success": True, "message": description}
