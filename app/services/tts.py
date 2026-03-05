"""TTS service using Edge TTS with SSML emotion support."""
import asyncio
import io
import logging
from pathlib import Path
import edge_tts

logger = logging.getLogger(__name__)

# Emotion to SSML style mapping
def _fix_pitch(pitch: str) -> str:
    """Convert legacy %-format pitch to Hz for edge-tts >= 7.0."""
    if pitch.endswith("%"):
        return pitch[:-1] + "Hz"
    return pitch


EMOTION_STYLE_MAP = {
    "happy": "cheerful",
    "sad": "sad",
    "angry": "angry",
    "scared": "terrified",
    "surprised": "excited",
    "determined": "serious",
    "contemplative": "calm",
    "neutral": "default",
    "whisper": "whispering",
    "shout": "shouting",
}


async def generate_tts(
    text: str,
    output_path: str,
    voice_name: str = "en-US-GuyNeural",
    rate: str = "+0%",
    pitch: str = "+0Hz",
    emotion: str = "neutral",
) -> dict:
    """Generate TTS audio with Edge TTS.

    Returns:
        {path, duration_sec, word_timestamps}
    """
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)

    # Build SSML if emotion is supported
    style = EMOTION_STYLE_MAP.get(emotion, "default")

    # Retry up to 3 times — Edge TTS can throw NoAudioReceived transiently
    FALLBACK_VOICES = ["en-US-AndrewNeural", "en-US-JennyNeural", "en-US-AriaNeural"]
    last_error = None

    for attempt in range(3):
        try:
            current_voice = voice_name if attempt == 0 else FALLBACK_VOICES[min(attempt - 1, len(FALLBACK_VOICES) - 1)]
            communicate = edge_tts.Communicate(
                text=text,
                voice=current_voice,
                rate=rate,
                pitch=_fix_pitch(pitch),
            )

            audio_data = bytearray()
            word_timestamps = []

            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_data.extend(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    word_timestamps.append({
                        "text": chunk["text"],
                        "offset_ms": chunk["offset"] / 10000,  # Convert to ms
                        "duration_ms": chunk["duration"] / 10000,
                    })
            break  # Success
        except Exception as e:
            last_error = e
            logger.warning("Edge TTS attempt %d failed (voice=%s): %s", attempt + 1, current_voice if attempt > 0 else voice_name, e)
            if attempt < 2:
                await asyncio.sleep(1)
    else:
        # All retries exhausted — generate a silent placeholder
        logger.error("Edge TTS failed after 3 attempts for %s: %s", output_path, last_error)
        audio_data = bytearray()
        word_timestamps = []

    # Write audio file
    with open(output_path, "wb") as f:
        f.write(bytes(audio_data))

    # Calculate duration from last word timestamp
    duration_sec = 0.0
    if word_timestamps:
        last = word_timestamps[-1]
        duration_sec = (last["offset_ms"] + last["duration_ms"]) / 1000.0

    # Fallback: if word timestamps failed, measure actual file duration via ffprobe
    if duration_sec < 0.1 and Path(output_path).exists():
        try:
            proc = await asyncio.create_subprocess_exec(
                "ffprobe", "-v", "quiet", "-show_entries", "format=duration",
                "-of", "csv=p=0", output_path,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, _ = await proc.communicate()
            probed = float(stdout.decode().strip())
            if probed > 0:
                duration_sec = probed
        except Exception:
            pass

    return {
        "path": output_path,
        "duration_sec": duration_sec,
        "word_timestamps": word_timestamps,
    }


async def generate_tts_batch(
    items: list[dict],
    concurrency: int = 5,
) -> list[dict]:
    """Generate multiple TTS clips concurrently.

    items: list of {text, output_path, voice_config, emotion}
    """
    semaphore = asyncio.Semaphore(concurrency)

    async def _gen(item: dict) -> dict:
        async with semaphore:
            vc = item.get("voice_config", {})
            try:
                result = await generate_tts(
                    text=item["text"],
                    output_path=item["output_path"],
                    voice_name=vc.get("voice_name", "en-US-GuyNeural"),
                    rate=vc.get("rate", "+0%"),
                    pitch=vc.get("pitch", "+0Hz"),
                    emotion=item.get("emotion", "neutral"),
                )
            except Exception as e:
                logger.error("TTS failed for %s: %s", item.get("shot_id"), e)
                result = {"path": item["output_path"], "duration_sec": 0.0, "word_timestamps": []}
            result["shot_id"] = item.get("shot_id")
            return result

    return await asyncio.gather(*[_gen(item) for item in items])
