"""
Mock implementácia Dobot interface pre testovanie bez hardvéru.
Simuluje správanie robota vrátane časovania a bezpečnostných kontrol.
"""

import time
import logging
from typing import Dict, Any, Tuple

from .base_interface import DobotInterface
from config.settings import dobot_config


logger = logging.getLogger(__name__)


class DobotMock(DobotInterface):
    """
    Simulátor Dobot ramena pre vývoj a testovanie.
    Nekomunikuje s reálnym hardvérom, ale simuluje jeho správanie.
    """

    def __init__(self, config=None):
        super().__init__(config or dobot_config)
        self._suction_enabled = False
        self._movement_delay = 1.0  # Simulované oneskorenie pohybu v sekundách

    def connect(self) -> Tuple[int, str]:
        """Simuluje pripojenie."""
        logger.info("[MOCK] Simulované pripojenie k Dobotu")
        self.is_connected = True
        self._connected = True
        return (0, "[MOCK] Pripojené (simulácia)")

    def disconnect(self) -> None:
        """Simuluje odpojenie."""
        logger.info("[MOCK] Simulované odpojenie od Dobota")
        self.is_connected = False
        self._connected = False

    def get_position(self) -> Dict[str, float]:
        """Vráti simulovanú pozíciu."""
        return self._current_position.copy()

    def move_to(self, x: float, y: float, z: float,
                wait: bool = True) -> bool:
        """
        Simuluje pohyb robota.
        Vypíše informácie do konzoly namiesto reálneho pohybu.
        """
        logger.info(f"[MOCK POHYB] Z: {self._current_position}")
        logger.info(f"[MOCK POHYB] Na: x={x:.1f}, y={y:.1f}, z={z:.1f}")

        # Simulácia času pohybu
        if wait:
            distance = (
                (x - self._current_position["x"])**2 +
                (y - self._current_position["y"])**2 +
                (z - self._current_position["z"])**2
            ) ** 0.5
            delay = min(distance / 100, self._movement_delay)  # Max 1s
            time.sleep(delay)

        self._current_position = {"x": x, "y": y, "z": z}
        logger.info(f"[MOCK POHYB] Dokončené. Nová pozícia: {self._current_position}")
        return True

    def set_suction_cup(self, enable: bool) -> bool:
        """Simuluje ovládanie suction cup."""
        self._suction_enabled = enable
        status = "zapnutý" if enable else "vypnutý"
        logger.info(f"[MOCK] Suction cup {status}")
        return True

    def calibrate(self) -> bool:
        """Simuluje kalibráciu."""
        logger.info("[MOCK] Spúšťam kalibráciu (simulácia)...")
        time.sleep(1.5)
        self._current_position = self._home_position.copy()
        logger.info("[MOCK] Kalibrácia dokončená")
        return True