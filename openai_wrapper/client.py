from openai import OpenAI

# How long one OpenAI call may take, and how often it is tried again. The SDK's defaults (600 s, 2 retries) would let
# a stuck call hold one of gunicorn's threads (Procfile) for half an hour; a voice note of a few minutes transcribes
# in well under a minute.
OPENAI_TIMEOUT_SECONDS = 60
OPENAI_MAX_RETRIES = 1

# The one OpenAI client every call shares: it reads OPENAI_API_KEY from the environment and keeps its connections.
client = OpenAI(timeout=OPENAI_TIMEOUT_SECONDS, max_retries=OPENAI_MAX_RETRIES)
