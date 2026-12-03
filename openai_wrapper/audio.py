from openai_wrapper.client import TRANSCRIPTION_MAX_RETRIES, TRANSCRIPTION_TIMEOUT_SECONDS, client
from openai_wrapper.models import TRANSCRIPTION_MODEL
from openai_wrapper.prompts import speech_to_text_instructions


def speech_to_text(audio_file_path: str) -> str:
    with open(audio_file_path, 'rb') as audio_file:
        transcriber = client.with_options(timeout=TRANSCRIPTION_TIMEOUT_SECONDS, max_retries=TRANSCRIPTION_MAX_RETRIES)
        transcript = transcriber.audio.transcriptions.create(
            model=TRANSCRIPTION_MODEL,
            file=audio_file,
            prompt=speech_to_text_instructions,
        )
    return transcript.text
