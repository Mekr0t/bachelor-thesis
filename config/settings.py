
"""
Konfigurácia projektu Dobot LLM Controller.
"""

from dataclasses import dataclass, field


@dataclass
class LLMConfig:
    """Konfigurácia LM Studio / LLM."""
    base_url: str = "http://localhost:1234/v1"
    api_key: str = "lm-studio"
    model_name: str = "qwen3-vl-8b-instruct"
    temperature: float = 0.7
    max_tokens: int = 1024
    timeout: int = 30


@dataclass
class DobotConfig:
    """Konfigurácia Dobot hardvéru."""
    port: str = ""
    baudrate: int = 115200

    # Bezpečnostné limity (mm)
    x_limits: tuple = (-320, 320)
    y_limits: tuple = (-320, 320)
    z_limits: tuple = (-100, 320)
    max_move_per_step: float = 200.0

    # Domovská pozícia
    home_position: dict = field(default_factory=lambda: {"x": 225, "y": 0, "z": 60})


@dataclass
class VoiceConfig:
    """Konfigurácia hlasového ovládania."""
    # ASR Model
    asr_model: str = "mikr/whisper-small-sk-cv11"
    sample_rate: int = 16000

    # Nahrávanie
    silence_threshold: float = 0.01
    max_silence_sec: float = 1.5
    max_duration_sec: float = 20.0
    chunk_ms: int = 200



@dataclass
class AppConfig:
    """Hlavná aplikačná konfigurácia."""
    debug: bool = False
    use_mock: bool = False  # True = simulátor bez hardvéru
    enable_voice: bool = True
    log_level: str = "INFO"
    camera_index: int = 1


# Globálne inštancie pre jednoduchý import
llm_config = LLMConfig()
dobot_config = DobotConfig()
voice_config = VoiceConfig()
app_config = AppConfig()