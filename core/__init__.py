"""
Core module - jadro aplikácie.
"""

from .llm_client import LMStudioClient
from .command_parser import CommandParser
from .voice_processor import VoiceProcessor
from core.spell_controller import SpellController
__all__ = ['LMStudioClient', 'CommandParser', 'VoiceProcessor', 'SpellController']