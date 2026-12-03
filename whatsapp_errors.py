import requests

# How much of Meta's answer an error keeps.
META_ERROR_BODY_MAX_CHARS = 500


class MetaError(Exception):
    """Meta refused a WhatsApp call; the message keeps its answer."""


# What a call to WhatsApp raises: Meta's refusal, or no answer at all.
WHATSAPP_ERRORS = (MetaError, requests.RequestException)


def raise_with_meta_error(_wa, response, _data):
    """Error handler for WhatsAppAPI that keeps Meta's answer instead of only the status code."""
    raise MetaError(f"Meta answered {response.status_code}: {response.text[:META_ERROR_BODY_MAX_CHARS]}")
