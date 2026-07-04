"""
Safety utilities - bezpečnostné kontroly a validácie.
"""

import logging
from typing import Tuple, Dict, Any


logger = logging.getLogger(__name__)


class SafetyChecker:
    """
    Kontroluje bezpečnosť pohybov a operácií.
    """

    def __init__(self, limits: Dict[str, Any]):
        self.limits = limits

    def check_position(self, x: float, y: float, z: float) -> Tuple[bool, str]:
        """
        Skontroluje či je pozícia v bezpečných limitoch.

        Returns:
            (is_safe, message)
        """
        x_min, x_max = self.limits.get('x', (-320, 320))
        y_min, y_max = self.limits.get('y', (-320, 320))
        z_min, z_max = self.limits.get('z', (-100, 320))

        if not (x_min <= x <= x_max):
            return False, f"X={x} mimo limitov [{x_min}, {x_max}]"
        if not (y_min <= y <= y_max):
            return False, f"Y={y} mimo limitov [{y_min}, {y_max}]"
        if not (z_min <= z <= z_max):
            return False, f"Z={z} mimo limitov [{z_min}, {z_max}]"

        return True, "OK"

    def check_movement(self, dx: float, dy: float, dz: float,
                       max_move: float) -> Tuple[bool, str]:
        """
        Skontroluje či nie je pohyb príliš veľký.

        Returns:
            (is_safe, message)
        """
        distance = (dx**2 + dy**2 + dz**2) ** 0.5
        if distance > max_move:
            return False, f"Pohyb {distance:.1f}mm príliš veľký (max {max_move}mm)"
        return True, "OK"