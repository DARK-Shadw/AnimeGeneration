"""Pocket TTS service — voice synthesis with lazy model loading and caching.

Supports two modes:
1. Voice cloning: uses .safetensors voice states from AnimeVox reference clips
2. Preset voices: uses built-in voices (alba, marius, etc.) when cloning is unavailable

Model is ~100M params, runs on CPU, uses ~2GB RAM.
"""
import asyncio
import logging
from pathlib import Path

logger = logging.getLogger(__name__)


class PocketTTSService:
    """Singleton wrapper around Pocket TTS with lazy model loading."""

    _model = None  # Lazy-loaded singleton
    _voice_state_cache: dict[str, dict] = {}  # key -> voice state dict

    @classmethod
    def get_model(cls):
        """Load the TTS model on first use (~2GB RAM, CPU-only)."""
        if cls._model is None:
            logger.info("Loading Pocket TTS model (first use)...")
            from pocket_tts import TTSModel
            cls._model = TTSModel.load_model()
            logger.info("Pocket TTS model loaded (sample_rate=%d)", cls._model.sample_rate)
        return cls._model

    @classmethod
    def _get_voice_state(cls, voice_ref: str) -> dict:
        """Load a voice state from .safetensors path OR preset name, with caching.

        Args:
            voice_ref: Either a path to .safetensors file, or a preset name
                      like "alba", "marius", etc.
        """
        if voice_ref not in cls._voice_state_cache:
            model = cls.get_model()
            # get_state_for_audio_prompt accepts:
            #   - .safetensors file paths
            #   - preset voice names ("alba", "marius", etc.)
            #   - audio file paths (.wav)
            #   - HuggingFace URLs
            cls._voice_state_cache[voice_ref] = model.get_state_for_audio_prompt(voice_ref)
            logger.debug("Loaded voice state: %s", voice_ref)
        return cls._voice_state_cache[voice_ref]

    @classmethod
    def _generate_sync(cls, text: str, voice_ref: str, output_path: str) -> dict:
        """Synchronous generation (runs in thread pool).

        Args:
            text: Text to synthesize.
            voice_ref: Path to .safetensors, preset name, or audio file path.
            output_path: Where to write the output WAV.

        Returns: {path, duration_sec}
        """
        import scipy.io.wavfile
        import numpy as np

        model = cls.get_model()
        voice_state = cls._get_voice_state(voice_ref)

        # Generate audio — returns 1D torch.Tensor
        audio = model.generate_audio(voice_state, text)

        # Convert to numpy int16 for WAV output
        audio_np = audio.numpy()
        samples_int16 = np.clip(audio_np * 32767, -32768, 32767).astype(np.int16)

        # Write WAV file (24kHz)
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        scipy.io.wavfile.write(output_path, model.sample_rate, samples_int16)

        duration_sec = len(audio_np) / model.sample_rate
        logger.debug("Generated %s: %.1fs", output_path, duration_sec)

        return {
            "path": output_path,
            "duration_sec": duration_sec,
        }

    @classmethod
    async def generate(cls, text: str, voice_ref: str, output_path: str) -> dict:
        """Async wrapper — runs generation in thread pool to avoid blocking event loop.

        Pocket TTS is CPU-bound and single-threaded internally.

        Args:
            text: Text to synthesize.
            voice_ref: Path to .safetensors voice state, preset name ("alba"),
                      or path to reference audio file (.wav).
            output_path: Where to write the output WAV.

        Returns:
            {"path": str, "duration_sec": float}
        """
        return await asyncio.to_thread(
            cls._generate_sync, text, voice_ref, output_path
        )

    @classmethod
    def is_available(cls) -> bool:
        """Check if Pocket TTS can be imported."""
        try:
            import pocket_tts  # noqa: F401
            return True
        except ImportError:
            return False

    @classmethod
    def clear_cache(cls):
        """Clear the voice state cache (frees memory)."""
        cls._voice_state_cache.clear()
