import os

# The app reads these at import; the tests never reach WhatsApp or OpenAI, so dummies are enough.
for name in ('GRAPH_API_TOKEN', 'MOBILE_ID', 'OPENAI_API_KEY'):
    os.environ.setdefault(name, 'dummy')
