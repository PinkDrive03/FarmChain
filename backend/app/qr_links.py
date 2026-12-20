"""Render development QR links on the configured public frontend without changing records."""
from urllib.parse import quote, urlparse

from .settings import settings
from .record_labels import display_trace_code


def published_qr_url(canonical_uri: str, batch_code: str) -> str:
    display_code = display_trace_code(batch_code)
    if display_code != batch_code:
        return f"{settings.public_base_url.rstrip('/')}/trace/{quote(display_code, safe='')}"
    local_hosts = {"localhost", "127.0.0.1", "::1"}
    public = urlparse(settings.public_base_url)
    if urlparse(canonical_uri).hostname in local_hosts and public.scheme == "https" and public.hostname not in local_hosts:
        return f"{settings.public_base_url.rstrip('/')}/trace/{quote(batch_code, safe='')}"
    return canonical_uri
