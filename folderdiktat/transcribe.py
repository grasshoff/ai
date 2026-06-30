import os
from pathlib import Path

from openai import OpenAI


def save_recording(audio_bytes: bytes, store, topic_slug: str) -> Path:
    return store.save_recording_bytes(audio_bytes, topic_slug)


def transcribe_audio(audio_path: Path | str) -> str:
    api_key = os.getenv("OPENAI_API_KEY")
    if not api_key:
        raise RuntimeError(
            "OPENAI_API_KEY ist nicht gesetzt. "
            "Für Audio-Transkription bitte den API-Key konfigurieren "
            "oder den Text direkt eingeben."
        )

    client = OpenAI(api_key=api_key)
    audio_path = Path(audio_path)
    with open(audio_path, "rb") as audio_file:
        transcript = client.audio.transcriptions.create(
            model="whisper-1",
            file=audio_file,
        )
    return transcript.text.strip()
