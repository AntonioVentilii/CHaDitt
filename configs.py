import os

from dotenv import load_dotenv

# Every environment variable the app reads is read here, once, but OPENAI_API_KEY, which the OpenAI client reads
# itself; `.env.template` lists them all for a local run.
load_dotenv()

TRUE_VALUES = ['true', '1', 't', 'y', 'yes']


def env_flag(name: str) -> bool:
    return os.getenv(name, 'false').lower() in TRUE_VALUES


def required(name: str) -> str:
    """A variable the bot cannot work without: missing, the app refuses to start rather than ignore every message."""
    value = os.getenv(name)
    if not value:
        raise RuntimeError(f'{name} is not set')
    return value


# WhatsApp
GRAPH_API_TOKEN = required('GRAPH_API_TOKEN')
MOBILE_ID = required('MOBILE_ID')
DEBUG_CHAT_IDS = [chat_id.strip() for chat_id in os.getenv('DEBUG_CHAT_IDS', '').split(',') if chat_id.strip()]

# The webhook: Meta's verification token, and the app secret Meta signs every POST with.
WEBHOOK_VERIFY_TOKEN = os.getenv('WEBHOOK_VERIFY_TOKEN')
APP_SECRET = required('APP_SECRET')

# Testing mode: production forwards to LOCAL_DEV_URL (set by scripts/turn_on_testing.sh) the webhooks wholly about
# DEBUG_CHAT_IDS senders (app.only_about_debug_senders), and the developer's machine opens the test route.
# TEST_WEBHOOK_ENABLED is set only there, never on Heroku.
IS_TESTING = env_flag('IS_TESTING')
LOCAL_DEV_URL = os.getenv('LOCAL_DEV_URL', '').strip()
TEST_WEBHOOK_ENABLED = env_flag('TEST_WEBHOOK_ENABLED')
