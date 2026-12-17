"""Web Push notifications (VAPID). Payload is small JSON that the service worker turns into a notification."""

import base64
import json
import logging
from collections.abc import Callable

from .config import Settings
from .models import PushSubscription

log = logging.getLogger(__name__)

# Sends one payload to one subscription; returns the HTTP status from the push service.
PushSender = Callable[[PushSubscription, str], int]


class PushNotConfigured(RuntimeError):
    pass


def generate_vapid_keys() -> tuple[str, str]:
    """(public applicationServerKey, private key) as base64url strings for .env."""
    from cryptography.hazmat.primitives import serialization
    from py_vapid import Vapid

    v = Vapid()
    v.generate_keys()
    pub = v.public_key.public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    priv = v.private_key.private_bytes(
        serialization.Encoding.DER, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
    )
    b64 = lambda b: base64.urlsafe_b64encode(b).rstrip(b"=").decode()  # noqa: E731
    return b64(pub), b64(priv)


def webpush_sender(cfg: Settings) -> PushSender:
    if not cfg.push_configured:
        raise PushNotConfigured("Web Push is not configured (run: python -m app.cli vapid-keys)")
    from pywebpush import WebPushException, webpush

    def send(sub: PushSubscription, payload: str) -> int:
        try:
            r = webpush(
                sub.model_dump(exclude={"expirationTime"}),
                data=payload,
                vapid_private_key=cfg.vapid_private_key,
                vapid_claims={"sub": cfg.vapid_subject},
                ttl=6 * 3600,
                timeout=10,
            )
            return getattr(r, "status_code", 201)
        except WebPushException as exc:
            return exc.response.status_code if exc.response is not None else 0

    return send


def payload(title: str, body: str, url: str = "/", tag: str | None = None) -> str:
    return json.dumps({"title": title, "body": body[:240], "url": url, "tag": tag}, ensure_ascii=False)


def broadcast(repo, send: PushSender | None, data: str, user_id: str | None = None) -> dict:
    """Send to one user's subscriptions (or all, user_id=None); drop the ones the push service reports gone."""
    if send is None:
        return {"sent": 0, "removed": 0}
    sent = removed = 0
    for sub in repo.list_push(user_id):
        status = send(sub, data)
        if status in (404, 410):
            repo.delete_push(sub.id)
            removed += 1
        elif 200 <= status < 300:
            sent += 1
        else:
            log.warning("push failed with %s for %s", status, sub.endpoint[:60])
    return {"sent": sent, "removed": removed}


def maybe_sender(cfg: Settings) -> PushSender | None:
    try:
        return webpush_sender(cfg)
    except PushNotConfigured:
        return None
