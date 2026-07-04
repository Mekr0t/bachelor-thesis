"""
Config module - konfigurácia aplikácie.
"""

from .settings import llm_config, dobot_config, voice_config, app_config
from .prompts import SystemPrompts, ToolDefinitions

__all__ = [
    'llm_config', 'dobot_config', 'voice_config', 'app_config',
    'SystemPrompts', 'ToolDefinitions'
]