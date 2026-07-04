"""
Implementácia reálneho Dobot Magician interface.
Používa oficiálnu Dobot DLL.
"""

import time
import logging
import sys
import os
from typing import Dict, Any, Tuple, Optional

current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(os.path.dirname(current_dir))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

try:
    import DobotDllType as dType
    DOBOT_DLL_AVAILABLE = True
except ImportError:
    DOBOT_DLL_AVAILABLE = False
    logging.warning("DobotDllType nie je dostupný. Reálny Dobot nebude fungovať.")

from .base_interface import DobotInterface
from config.settings import dobot_config


logger = logging.getLogger(__name__)


class DobotReal(DobotInterface):
    """Reálny Dobot Magician controller."""

    def __init__(self, config=None):
        super().__init__(config or dobot_config)
        self.api = None
        self._connected = False

    def connect(self) -> Tuple[int, str]:
        """Pripojí sa k reálnemu Dobotu."""
        if not DOBOT_DLL_AVAILABLE:
            return (-1, "Dobot DLL nie je nainštalované")

        try:
            self.api = dType.load()
            state = dType.ConnectDobot(
                self.api,
                self.config.port,
                self.config.baudrate
            )

            if state[0] == 0:
                self._connected = True
                self.is_connected = True
                dType.SetQueuedCmdClear(self.api)
                logger.info("Dobot pripojený úspešne")
                return (0, "Pripojené úspešne")
            else:
                logger.error(f"Nepodarilo sa pripojiť k Dobotu: {state}")
                return (state[0], f"Chyba pripojenia: {state}")

        except Exception as e:
            logger.error(f"Výnimka pri pripájaní: {e}")
            return (-1, f"Výnimka: {str(e)}")

    def disconnect(self) -> None:
        """Odpojí sa od Dobota."""
        if self.api and self._connected:
            try:
                dType.DisconnectDobot(self.api)
                logger.info("Dobot odpojený")
            except Exception as e:
                logger.error(f"Chyba pri odpájaní: {e}")
        self._connected = False
        self.is_connected = False

    def get_position(self) -> Dict[str, float]:
        """Získa aktuálnu pozíciu z robota."""
        if not self._connected or not self.api:
            return self._current_position.copy()

        try:
            pose = dType.GetPose(self.api)
            self._current_position = {
                "x": float(pose[0]),
                "y": float(pose[1]),
                "z": float(pose[2])
            }
            return self._current_position.copy()
        except Exception as e:
            logger.error(f"Chyba pri získavaní pozície: {e}")
            return self._current_position.copy()

    def move_to(self, x: float, y: float, z: float,
                wait: bool = True) -> bool:
        """Pohyb na absolútnu pozíciu."""
        if not self._connected or not self.api:
            logger.warning("Pokus o pohyb bez pripojenia")
            return False

        try:
            idx = dType.SetPTPCmd(self.api, 1, x, y, z, 0, 1)[0]
            dType.SetQueuedCmdStartExec(self.api)

            if wait:
                while idx > dType.GetQueuedCmdCurrentIndex(self.api)[0]:
                    dType.dSleep(100)
                dType.SetQueuedCmdStopExec(self.api)

            self._current_position = {"x": x, "y": y, "z": z}
            logger.debug(f"Pohyb na: x={x}, y={y}, z={z}")
            return True

        except Exception as e:
            logger.error(f"Chyba pri pohybe: {e}")
            return False

    def set_suction_cup(self, enable: bool) -> bool:
        """Ovláda suction cup."""
        if not self._connected or not self.api:
            return False

        try:
            # enableCtrl=1, suck=enable, isQueued=1
            dType.SetEndEffectorSuctionCup(self.api, 1, 1 if enable else 0, 1)
            dType.SetQueuedCmdStartExec(self.api)
            logger.debug(f"Suction cup: {'zapnutý' if enable else 'vypnutý'}")
            return True
        except Exception as e:
            logger.error(f"Chyba pri ovládaní suction cup: {e}")
            return False

    def calibrate(self) -> bool:
        """Spustí kalibráciu."""
        if not self._connected or not self.api:
            return False

        try:
            # Home command
            dType.SetHOMECmd(self.api, 1)
            dType.SetQueuedCmdStartExec(self.api)
            time.sleep(2)
            logger.info("Kalibrácia spustená")
            return True
        except Exception as e:
            logger.error(f"Chyba pri kalibrácii: {e}")
            return False

    def get_alarms_state(self) -> bool:
        """Vráti True ak je aktívny nejaký alarm."""
        if not self._connected or not self.api:
            return False
        try:
            raw, length = dType.GetAlarmsState(self.api)
            return length > 0 and any(b != 0 for b in raw[:length])
        except Exception as e:
            logger.error(f"Chyba pri čítaní alarmov: {e}")
            return False

    def clear_alarms(self) -> bool:
        """Vymaže všetky alarmy, obnoví frontu a presunie rameno do domovskej polohy."""
        if not self._connected or not self.api:
            return False
        try:
            dType.ClearAllAlarmsState(self.api)
            # Po alarme je fronta zastavená – vyčisti ju a reštartuj
            dType.SetQueuedCmdClear(self.api)
            dType.SetQueuedCmdStartExec(self.api)
            logger.info("Alarmy vymazané, fronta príkazov obnovená")
            home = self.get_home_position()
            self.move_to(home["x"], home["y"], home["z"])
            logger.info(f"Rameno presunuté do domovskej polohy: {home}")
            return True
        except Exception as e:
            logger.error(f"Chyba pri mazaní alarmov: {e}")
            return False