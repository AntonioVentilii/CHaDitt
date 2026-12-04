import requests

# How much of Meta's answer an error keeps.
META_ERROR_BODY_MAX_CHARS = 500


# What Graph answers for a media id it no longer has: expired (after 30 days) or unknown.
MEDIA_GONE_STATUSES = (400, 404)


class MetaError(Exception):
    """Meta refused a WhatsApp call; the message keeps its answer, `status` its HTTP status."""

    def __init__(self, message: str, status: int | None = None):
        super().__init__(message)
        self.status = status


class MediaGone(Exception):
    """WhatsApp no longer has a voice note: asking again will not bring it back."""


# What a call to WhatsApp raises: Meta's refusal, or no answer at all.
WHATSAPP_ERRORS = (MetaError, requests.RequestException)


def raise_with_meta_error(_wa: object, response: requests.Response, _data: dict):
    """Error handler for WhatsAppAPI that keeps Meta's answer instead of only the status code."""
    raise MetaError(f"Meta answered {response.status_code}: {response.text[:META_ERROR_BODY_MAX_CHARS]}",
                    response.status_code)
