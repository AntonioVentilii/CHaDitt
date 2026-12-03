from openai import OpenAI

# How long one OpenAI call may take, and how often it is tried again. The SDK's defaults (600 s, 2 retries) would let
# a stuck call hold one of gunicorn's threads (Procfile) for half an hour; a chat answer comes in well under a minute.
OPENAI_TIMEOUT_SECONDS = 60
OPENAI_MAX_RETRIES = 1
# A transcription gets longer, sized for the longest voice note accepted (limits.VOICE_NOTE_MAX_MINUTES), and no retry
# of its own: each try is billed for the whole audio, and Meta's redelivery of the message is already the retry.
TRANSCRIPTION_TIMEOUT_SECONDS = 180
TRANSCRIPTION_MAX_RETRIES = 0

# The one OpenAI client every call shares: it reads OPENAI_API_KEY from the environment and keeps its connections.
client = OpenAI(timeout=OPENAI_TIMEOUT_SECONDS, max_retries=OPENAI_MAX_RETRIES)
