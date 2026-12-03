"""A voice note from WhatsApp to text, in stages: download, measure, convert, transcribe."""
import contextlib
import os

from whatsapp_wrapper.audio_utilities import convert_audio_to_mp3

from limits import audio_seconds, check_voice_note_length
from openai_wrapper.audio import speech_to_text
from stages import CONVERT, DOWNLOAD, MEASURE, TRANSCRIBE, stage
from whatsapp_messages import WhatsApp


def transcribe_voice_note(whatsapp: WhatsApp, media_id: str) -> str:
    """Downloads a voice note through `whatsapp` and transcribes it; a failure raises a StageError naming the stage,
    a voice note over VOICE_NOTE_MAX_MINUTES raises VoiceNoteTooLong before it costs a transcription. The audio
    files are deleted once read: a voice note is not kept on the dyno."""
    with stage(DOWNLOAD):
        media_file = whatsapp.download_media(media_id)
    files = [media_file]
    try:
        with stage(MEASURE):
            seconds = audio_seconds(media_file)
        check_voice_note_length(seconds)
        with stage(CONVERT):
            media_file_mp3 = convert_audio_to_mp3(media_file)
            files.append(media_file_mp3)
        with stage(TRANSCRIBE):
            return speech_to_text(media_file_mp3).strip()
    finally:
        for path in files:
            with contextlib.suppress(OSError):
                os.remove(path)
