"""Voice-note transcription (WhatsApp sends voice notes as OGG/Opus)."""
import io

from django.conf import settings

from .llm import LLMError

# Hint to the speech model: construction vocabulary in English, Swahili and Sheng.
TRANSCRIPTION_PROMPT = (
    "Construction site daily report from Kenya, may mix English, Swahili and Sheng. "
    "Words like: cement, simiti, mchanga, ballast, kokoto, mawe, nondo, rebar, slab, "
    "msingi, foundation, fundi, kibarua, mjengo, mixer, lorry, bags, tonnes."
)


def transcribe(audio_bytes: bytes, filename: str = "voice.ogg") -> str:
    if not settings.OPENAI_API_KEY:
        raise LLMError("OPENAI_API_KEY is not set, so voice notes can't be transcribed.")
    from openai import OpenAI

    client = OpenAI(api_key=settings.OPENAI_API_KEY)
    buf = io.BytesIO(audio_bytes)
    buf.name = filename  # the SDK uses the name to detect the format
    try:
        result = client.audio.transcriptions.create(
            model=settings.TRANSCRIPTION_MODEL, file=buf, prompt=TRANSCRIPTION_PROMPT
        )
    except Exception as exc:
        raise LLMError(f"Transcription failed: {exc}") from exc
    return (result.text or "").strip()
