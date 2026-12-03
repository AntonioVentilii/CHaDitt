from openai import OpenAI

# The one OpenAI client every call shares: it reads OPENAI_API_KEY from the environment and keeps its connections.
client = OpenAI()
