"""
Hardware module - factory pre Dobot interface.
"""

from typing import Optional
import sys
import os

current_dir = os.path.dirname(os.path.abspath(__file__))
root_dir = os.path.dirname(current_dir)
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from config.settings import app_config, dobot_config
from hardware.base_interface import DobotInterface
from hardware.dobot_real import DobotReal
from hardware.dobot_mock import DobotMock


def create_dobot_interface(use_mock: Optional[bool] = None) -> DobotInterface:
    """
    Factory funkcia pre vytvorenie Dobot interface.
    
    Args:
        use_mock: Ak True, vráti simulátor. Ak None, použije hodnotu z configu.
        
    Returns:
        DobotInterface: Inštancia reálneho alebo mock Dobota
    """
    if use_mock is None:
        use_mock = app_config.use_mock
    
    if use_mock:
        print("🔧 Používam SIMULÁTOR (Mock) režim - bez reálneho hardvéru")
        return DobotMock(dobot_config)
    else:
        print("🔌 Používam REÁLNY Dobot režim")
        return DobotReal(dobot_config)


__all__ = ['DobotInterface', 'DobotReal', 'DobotMock', 'create_dobot_interface']