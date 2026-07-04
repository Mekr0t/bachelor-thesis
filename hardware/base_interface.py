"""
Abstraktný interface pre Dobot hardvér.
Umožňuje jednoduché prepínanie medzi reálnym robotom a simulátorom.
"""

from abc import ABC, abstractmethod
from typing import Dict, Any, Tuple, Optional


class DobotInterface(ABC):
    """Abstraktná trieda pre Dobot interface."""

    def __init__(self, config=None):
        self.config = config
        self.is_connected = False
        self._current_position = {"x": 225.0, "y": 0.0, "z": 60.0}
        self._home_position = {"x": 225.0, "y": 0.0, "z": 60.0}

    @abstractmethod
    def connect(self) -> Tuple[int, str]:
        """
        Pripojí sa k robotovi.

        Returns:
            Tuple[int, str]: (status_code, message)
            status_code: 0 = úspech, iné = chyba
        """
        pass

    @abstractmethod
    def disconnect(self) -> None:
        """Odpojí sa od robota."""
        pass

    @abstractmethod
    def get_position(self) -> Dict[str, float]:
        """
        Získa aktuálnu pozíciu ramena.

        Returns:
            Dict[str, float]: {"x": float, "y": float, "z": float}
        """
        pass

    @abstractmethod
    def move_to(self, x: float, y: float, z: float,
                wait: bool = True) -> bool:
        """
        Pohyb na absolútnu pozíciu.

        Args:
            x, y, z: Cieľové súradnice v mm
            wait: Čakať na dokončenie pohybu?

        Returns:
            bool: True ak úspešné
        """
        pass

    @abstractmethod
    def set_suction_cup(self, enable: bool) -> bool:
        """
        Zapne/vypne suction cup.

        Args:
            enable: True = zapnúť, False = vypnúť

        Returns:
            bool: True ak úspešné
        """
        pass

    @abstractmethod
    def calibrate(self) -> bool:
        """
        Spustí kalibráciu (homing).

        Returns:
            bool: True ak úspešné
        """
        pass

    def get_home_position(self) -> Dict[str, float]:
        """Vráti domovskú pozíciu."""
        return self._home_position.copy()

    def set_home_position(self, x: float, y: float, z: float) -> None:
        """Nastaví novú domovskú pozíciu."""
        self._home_position = {"x": x, "y": y, "z": z}

    def get_alarms_state(self) -> bool:
        """Vráti True ak je aktívny nejaký alarm."""
        return False

    def clear_alarms(self) -> bool:
        """Vymaže všetky alarmy. Vráti True ak úspešné."""
        return True