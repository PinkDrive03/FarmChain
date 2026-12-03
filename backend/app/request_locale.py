from contextvars import ContextVar

# Presentation language only; never changes stored business records.
request_locale = ContextVar("farmchain_request_locale", default="vi")
