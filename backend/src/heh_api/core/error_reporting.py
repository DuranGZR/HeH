"""Opt-in, bounded error envelopes; no SDK auto-capture, request bodies or exception messages."""

import re

from sentry_sdk import Client
from sentry_sdk.types import Event, Hint

from heh_api import __version__
from heh_api.core.config import Settings
from heh_api.domain.search_intent import PARSER_VERSION

_ERROR_TYPE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,63}$")
_REQUEST_ID = re.compile(r"^(?:[a-f0-9]{32}|(?:parse|resolve|ready|req|heh)-[a-z0-9-]{1,55})$")


def private_event(event: Event, hint: Hint) -> Event | None:
    del hint
    values = (event.get("exception") or {}).get("values") or []
    error_type = values[0].get("type") if values else None
    if not isinstance(error_type, str) or not _ERROR_TYPE.fullmatch(error_type):
        return None
    tags = event.get("tags") or {}
    mode = tags.get("nlp_mode")
    request_id = (event.get("extra") or {}).get("request_id")
    clean: Event = {
        "level": "error",
        "platform": "python",
        "release": __version__,
        "fingerprint": ["heh-api", error_type, PARSER_VERSION],
        "exception": {"values": [{"type": error_type, "value": "Unhandled server error"}]},
        "tags": {
            "parser_version": PARSER_VERSION,
            "nlp_mode": mode if isinstance(mode, str) and mode in {"rules", "shadow"} else "rules",
        },
    }
    if isinstance(request_id, str) and _REQUEST_ID.fullmatch(request_id):
        clean["extra"] = {"request_id": request_id}
    for key in ("event_id", "timestamp"):
        if key in event:
            clean[key] = event[key]
    return clean


def create_error_reporter(settings: Settings) -> Client | None:
    if settings.sentry_dsn is None:
        return None
    return Client(
        dsn=settings.sentry_dsn.get_secret_value(),
        default_integrations=False,
        integrations=[],
        data_collection={
            "user_info": False,
            "http_bodies": [],
            "stack_frame_variables": False,
            "frame_context_lines": 0,
        },
        max_request_body_size="never",
        max_breadcrumbs=0,
        traces_sample_rate=0.0,
        auto_session_tracking=False,
        send_client_reports=False,
        before_send=private_event,
        shutdown_timeout=0.5,
    )
