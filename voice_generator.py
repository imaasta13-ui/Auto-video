"""Generate Hindi narration audio using edge-tts (hi-IN-MadhurNeural)."""

from __future__ import annotations

import asyncio
import os
import subprocess
from pathlib import Path
from typing import Tuple

import edge_tts

DEFAULT_VOICE = "hi-IN-MadhurNeural"
DEFAULT_RATE = "-8%"
DEFAULT_VOLUME = "+0%"


async def _synthesize_async(
    text: str,
    output_path: Path,
    voice: str,
    rate: str,
    volume: str,
) -> None:
    communicate = edge_tts.Communicate(
        text=text,
        voice=voice,
        rate=rate,
        volume=volume,
    )
    await communicate.save(str(output_path))


def get_audio_duration(audio_path: Path) -> float:
    """Return exact duration of an audio file in seconds using ffprobe."""
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        str(audio_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(result.stdout.strip())


def generate_voice(
    text: str,
    output_path: Path | str,
    voice: str | None = None,
    rate: str | None = None,
    max_retries: int = 3,
) -> Tuple[Path, float]:
    """Generate MP3 speech with edge-tts and return (output_path, duration_sec)."""
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)

    selected_voice = voice or os.getenv("TTS_VOICE", DEFAULT_VOICE)
    selected_rate = rate or os.getenv("TTS_RATE", DEFAULT_RATE)

    last_error: Exception | None = None
    for attempt in range(1, max_retries + 1):
        try:
            print(f"[Voice] edge-tts se audio ban raha hai ({selected_voice}, try {attempt}/{max_retries})...")
            asyncio.run(
                _synthesize_async(
                    text=text,
                    output_path=out,
                    voice=selected_voice,
                    rate=selected_rate,
                    volume=DEFAULT_VOLUME,
                )
            )
            if not out.exists() or out.stat().st_size == 0:
                raise RuntimeError("Generated audio file khali hai.")
            duration = get_audio_duration(out)
            print(f"[Voice] Audio ready: {out} ({duration:.1f} seconds)")
            return out, duration
        except Exception as exc:
            last_error = exc
            print(f"[Voice] Warning: try {attempt} fail hua: {exc}")
            if attempt < max_retries:
                import time
                time.sleep(2 * attempt)

    raise RuntimeError(f"edge-tts voice generation fail hua: {last_error}") from last_error
