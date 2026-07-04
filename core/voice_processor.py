"""
Voice Processor - spracovanie hlasového vstupu (ASR).
"""

import os
import time
import logging
import warnings
from typing import Optional
import numpy as np

# Potlačenie warningov
warnings.filterwarnings("ignore", category=DeprecationWarning)
from transformers.utils import logging as hf_logging
hf_logging.set_verbosity_error()

try:
    import sounddevice as sd
    SOUNDDEVICE_AVAILABLE = True
except ImportError:
    SOUNDDEVICE_AVAILABLE = False
    logging.warning("sounddevice nie je nainštalovaný - voice input nebude fungovať")

try:
    from transformers import pipeline
    TRANSFORMERS_AVAILABLE = True
except ImportError:
    TRANSFORMERS_AVAILABLE = False

from config.settings import voice_config


logger = logging.getLogger(__name__)


class VoiceProcessor:
    """
    Spracovanie hlasového vstupu (ASR).
    """

    def __init__(self):
        self.config = voice_config
        self.asr_model = None
        self._asr_loaded = False

    def load_asr_model(self) -> bool:
        """
        Načíta ASR model (Whisper).

        Returns:
            bool: True ak úspešné
        """
        if not TRANSFORMERS_AVAILABLE:
            logger.error("Transformers nie sú nainštalované")
            return False

        if self._asr_loaded:
            return True

        try:
            logger.info(f"🔄 Načítavam ASR model: {self.config.asr_model}")
            self.asr_model = pipeline(
                "automatic-speech-recognition",
                model=self.config.asr_model,
                device="cuda:0" if self._check_cuda() else "cpu"
            )

            # Konfigurácia modelu
            if hasattr(self.asr_model, "model") and hasattr(self.asr_model.model, "config"):
                cfg = self.asr_model.model.config
                if hasattr(cfg, "no_speech_threshold"):
                    cfg.no_speech_threshold = 0.0
                if hasattr(cfg, "logprob_threshold"):
                    cfg.logprob_threshold = -1.0

            self._asr_loaded = True
            logger.info("✅ ASR model načítaný")
            return True

        except Exception as e:
            logger.error(f"Chyba pri načítaní ASR: {e}")
            return False
        

    def _check_cuda(self) -> bool:
        """Skontroluje dostupnosť CUDA."""
        try:
            import torch
            return torch.cuda.is_available()
        except:
            return False

    def record_audio(self,
                     silence_threshold: Optional[float] = None,
                     max_silence_sec: Optional[float] = None,
                     max_duration_sec: Optional[float] = None) -> Optional[np.ndarray]:
        """
        Nahráva audio do ticha.

        Returns:
            np.ndarray: Audio dáta alebo None pri chybe
        """
        if not SOUNDDEVICE_AVAILABLE:
            logger.error("sounddevice nie je dostupný")
            return None

        threshold = silence_threshold or self.config.silence_threshold
        max_silence = max_silence_sec or self.config.max_silence_sec
        max_duration = max_duration_sec or self.config.max_duration_sec

        chunk_samples = int(self.config.sample_rate * self.config.chunk_ms / 1000)
        frames = []
        silence_start = None
        speech_started = False

        print(f"\n🎙 Nahrávam... Začni hovoriť (max {max_duration}s)")

        try:
            with sd.InputStream(
                samplerate=self.config.sample_rate,
                channels=1,
                dtype='float32'
            ) as stream:
                start_time = time.time()

                while True:
                    data, _ = stream.read(chunk_samples)
                    frames.append(data.copy())

                    rms = np.sqrt(np.mean(data**2) + 1e-8)

                    # Detekcia začiatku reči
                    if not speech_started and rms >= threshold:
                        speech_started = True
                        silence_start = None

                    # Detekcia ticha po reči
                    if speech_started:
                        if rms < threshold:
                            if silence_start is None:
                                silence_start = time.time()
                            elif time.time() - silence_start >= max_silence:
                                print("🛑 Ticho detekované, zastavujem...")
                                break
                        else:
                            silence_start = None

                    # Timeout
                    if time.time() - start_time >= max_duration:
                        print("⏱ Max čas dosiahnutý")
                        break

            audio = np.concatenate(frames, axis=0)
            print("✅ Nahrávanie dokončené")
            return audio

        except Exception as e:
            logger.error(f"Chyba pri nahrávaní: {e}")
            return None

    def transcribe(self, audio_data: np.ndarray) -> str:
        """
        Prevedie audio na text.

        Args:
            audio_data: NumPy pole s audio dátami

        Returns:
            str: Rozpoznaný text
        """
        if not self._asr_loaded:
            if not self.load_asr_model():
                return ""

        try:
            print("🔄 Prepisujem...")

            # Normalizácia
            if audio_data.ndim > 1:
                audio_data = audio_data[:, 0]
            if audio_data.dtype != np.float32:
                audio_data = audio_data.astype(np.float32)
            max_val = np.max(np.abs(audio_data)) or 1.0
            audio_data = audio_data / max_val

            # ASR
            audio_input = {
                "sampling_rate": self.config.sample_rate,
                "raw": audio_data
            }

            result = self.asr_model(audio_input)
            text = result.get("text", "").strip()

            print(f"📝 Rozpoznané: '{text}'")
            return text

        except Exception as e:
            logger.error(f"Chyba pri prepise: {e}")
            return ""

    def listen_and_transcribe(self) -> str:
        """
        Kompletný voice input: nahrávanie + prepis.

        Returns:
            str: Rozpoznaný text
        """
        audio = self.record_audio()
        if audio is None:
            return ""
        return self.transcribe(audio)