"""Accounts: email magic-link login, optional TOTP 2FA (Google Authenticator) with recovery codes.

Off for local personal use (AUTH_ENABLED=auto and a localhost PUBLIC_URL): every request then acts as
the single LOCAL_USER profile, exactly as before accounts existed.

Data minimisation (GDPR Art. 5(1)(c)): an account stores only the email address and 2FA material.
No IP addresses, user agents or passwords. Tokens and recovery codes are stored as SHA-256 hashes,
the TOTP secret encrypted with AUTH_SECRET. Unverified emails never become accounts.
"""

import base64
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formatdate, make_msgid

from pydantic import BaseModel

from .config import Settings
from .mailer import TRANSACTIONAL, Sender

LOCAL_USER = "default"  # same id as the pre-accounts preferences document
SESSION_COOKIE = "nima_session"
MFA_COOKIE = "nima_mfa"

LINK_TTL = timedelta(minutes=15)
SESSION_TTL = timedelta(days=30)
MFA_TTL = timedelta(minutes=5)
MFA_MAX_ATTEMPTS = 5
LINKS_PER_HOUR = 5
LINK_COOLDOWN = timedelta(seconds=60)
RECOVERY_CODES = 10
TOTP_ISSUER = "Nima"


class AuthError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


class User(BaseModel):
    id: str
    email: str
    created_at: datetime
    last_login_at: datetime | None = None
    totp_secret: str | None = None  # encrypted
    totp_pending: str | None = None  # encrypted, set during enrolment until the first code is confirmed
    totp_last_step: int = 0  # replay protection: a code's time step can be used once
    recovery_codes: list[str] = []  # sha256 hashes

    @property
    def totp_enabled(self) -> bool:
        return bool(self.totp_secret)

    def public(self) -> dict:
        return {
            "id": self.id,
            "email": self.email,
            "created_at": self.created_at,
            "totp_enabled": self.totp_enabled,
            "recovery_codes_left": len(self.recovery_codes) if self.totp_enabled else 0,
        }


def token_hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def normalize_email(email: str) -> str:
    return email.strip().lower()


def email_allowed(email: str, allowed: list[str]) -> bool:
    """Empty list: anyone. Entries are full addresses or "@domain"."""
    if not allowed:
        return True
    email = normalize_email(email)
    return any(email == a.lower() or (a.startswith("@") and email.endswith(a.lower())) for a in allowed)


def _fernet(secret: str):
    from cryptography.fernet import Fernet

    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(f"nima-totp:{secret}".encode()).digest()))


def _recovery_code() -> str:
    alphabet = "abcdefghjkmnpqrstuvwxyz23456789"  # no 0/o/1/l/i
    raw = "".join(secrets.choice(alphabet) for _ in range(10))
    return f"{raw[:5]}-{raw[5:]}"


def _norm_code(code: str) -> str:
    return code.strip().lower().replace(" ", "").replace("-", "")


def qr_data_uri(data: str) -> str:
    """SVG QR as a data: URI, shown in an <img> (no inline markup from the server)."""
    import segno

    return segno.make(data, error="m").svg_data_uri(scale=5, dark="#05181c", light="#ffffff", border=2)


class Auth:
    def __init__(self, store, cfg: Settings, send: Sender | None, now=None):
        self.store, self.cfg, self.send = store, cfg, send
        self._now = now or (lambda: datetime.now(timezone.utc))

    # ---- magic link ----

    def request_link(self, email: str) -> None:
        """Email a one-time login link. Silent on rate limits and disallowed addresses (no enumeration)."""
        if self.send is None:
            raise AuthError(503, "email login needs SMTP (set SMTP_HOST and SMTP_FROM)")
        email = normalize_email(email)
        if not email_allowed(email, self.cfg.auth_allowed_emails):
            return
        now = self._now()
        recent = self.store.login_tokens_since(email, now - timedelta(hours=1))
        if len(recent) >= LINKS_PER_HOUR or any(t > now - LINK_COOLDOWN for t in recent):
            return
        token = secrets.token_urlsafe(32)
        self.store.save_login_token(token_hash(token), email, now, now + LINK_TTL)
        self.send(self._link_message(email, token))

    def _link_message(self, email: str, token: str) -> EmailMessage:
        # Fragment, not query: the token never reaches server logs or Referer headers
        url = f"{self.cfg.public_url.rstrip('/')}/login/verify#token={token}"
        mins = int(LINK_TTL.total_seconds() // 60)
        msg = EmailMessage()
        msg["Subject"] = "Nima · Σύνδεση"
        msg["From"] = self.cfg.smtp_from or self.cfg.smtp_user
        msg["To"] = email
        msg["Date"] = formatdate(localtime=True)
        msg["Message-ID"] = make_msgid(domain="nima.local")
        msg[TRANSACTIONAL] = "auth"
        msg.set_content(
            f"Για να συνδεθείς στο Nima, άνοιξε αυτόν τον σύνδεσμο:\n\n{url}\n\n"
            f"Ισχύει για {mins} λεπτά και μία φορά. Αν δεν το ζήτησες εσύ, αγνόησε αυτό το email.\n"
        )
        msg.add_alternative(
            "<div style='font-family:system-ui,sans-serif;max-width:520px'>"
            "<h2 style='color:#05181c;border-bottom:2px solid #d9462a'>Σύνδεση στο Nima</h2>"
            f"<p><a href='{url}' style='display:inline-block;background:#d9462a;color:#ffffff;padding:10px 18px;"
            "border-radius:8px;font-weight:700;text-decoration:none'>Σύνδεση</a></p>"
            f"<p style='color:#555'>Ισχύει για {mins} λεπτά και μία φορά. "
            "Αν δεν το ζήτησες εσύ, αγνόησε αυτό το email.</p></div>",
            subtype="html",
        )
        return msg

    def verify_link(self, token: str) -> tuple[str, bool]:
        """Consume a link token. Returns (session token, mfa_required); with MFA the session is pending."""
        now = self._now()
        doc = self.store.pop_login_token(token_hash(token))
        if not doc or doc["expires_at"] < now:
            raise AuthError(400, "ο σύνδεσμος έληξε ή χρησιμοποιήθηκε ήδη")
        user = self.store.get_user_by_email(doc["email"])
        if user is None:
            user = User(id=uuid.uuid4().hex, email=doc["email"], created_at=now)
        if user.totp_enabled:
            self.store.save_user(user)
            return self._new_session(user, mfa_pending=True), True
        user.last_login_at = now
        self.store.save_user(user)
        return self._new_session(user), False

    def verify_mfa(self, pending: str, code: str) -> str:
        now = self._now()
        h = token_hash(pending)
        s = self.store.get_session(h)
        if not s or not s.get("mfa_pending") or s["expires_at"] < now:
            raise AuthError(401, "η σύνδεση έληξε, ζήτησε νέο σύνδεσμο")
        user = self.store.get_user(s["user_id"])
        if user is None:
            raise AuthError(401, "η σύνδεση έληξε, ζήτησε νέο σύνδεσμο")
        if not self.check_code(user, code):
            attempts = s.get("attempts", 0) + 1
            if attempts >= MFA_MAX_ATTEMPTS:
                self.store.delete_session(h)
                raise AuthError(401, "πολλές λάθος προσπάθειες, ζήτησε νέο σύνδεσμο")
            self.store.update_session(h, {"attempts": attempts})
            raise AuthError(400, "λάθος κωδικός")
        self.store.delete_session(h)
        user.last_login_at = now
        self.store.save_user(user)
        return self._new_session(user)

    def _new_session(self, user: User, mfa_pending: bool = False) -> str:
        token = secrets.token_urlsafe(32)
        now = self._now()
        self.store.save_session({
            "_id": token_hash(token), "user_id": user.id, "created_at": now,
            "expires_at": now + (MFA_TTL if mfa_pending else SESSION_TTL), "mfa_pending": mfa_pending, "attempts": 0,
        })
        return token

    def user_for_session(self, token: str | None) -> User | None:
        if not token:
            return None
        s = self.store.get_session(token_hash(token))
        if not s or s.get("mfa_pending") or s["expires_at"] < self._now():
            return None
        return self.store.get_user(s["user_id"])

    def logout(self, token: str | None) -> None:
        if token:
            self.store.delete_session(token_hash(token))

    # ---- TOTP ----

    def _enc(self, secret: str) -> str:
        return _fernet(self._key()).encrypt(secret.encode()).decode()

    def _dec(self, blob: str) -> str:
        return _fernet(self._key()).decrypt(blob.encode()).decode()

    def _key(self) -> str:
        if not self.cfg.auth_secret:
            raise AuthError(503, "2FA needs AUTH_SECRET")
        return self.cfg.auth_secret

    def totp_setup(self, user: User) -> dict:
        import pyotp

        if user.totp_enabled:
            raise AuthError(409, "η επαλήθευση σε δύο βήματα είναι ήδη ενεργή")
        secret = pyotp.random_base32()
        user.totp_pending = self._enc(secret)
        self.store.save_user(user)
        uri = pyotp.TOTP(secret).provisioning_uri(name=user.email, issuer_name=TOTP_ISSUER)
        return {"secret": secret, "otpauth_uri": uri, "qr_data_uri": qr_data_uri(uri)}

    def _match_totp(self, secret: str, code: str, last_step: int) -> int | None:
        import pyotp

        if not (code.isdigit() and len(code) == 6):
            return None
        totp = pyotp.TOTP(secret)
        step = totp.timecode(self._now())
        for s in (step - 1, step, step + 1):  # ±30 s clock drift
            if s > last_step and hmac.compare_digest(totp.generate_otp(s), code):
                return s
        return None

    def totp_enable(self, user: User, code: str) -> list[str]:
        if user.totp_enabled:
            raise AuthError(409, "η επαλήθευση σε δύο βήματα είναι ήδη ενεργή")
        if not user.totp_pending:
            raise AuthError(409, "ξεκίνα πρώτα τη ρύθμιση")
        step = self._match_totp(self._dec(user.totp_pending), _norm_code(code), 0)
        if step is None:
            raise AuthError(400, "λάθος κωδικός")
        user.totp_secret, user.totp_pending, user.totp_last_step = user.totp_pending, None, step
        codes = self._new_codes(user)
        self.store.save_user(user)
        return codes

    def _new_codes(self, user: User) -> list[str]:
        codes = [_recovery_code() for _ in range(RECOVERY_CODES)]
        user.recovery_codes = [token_hash(_norm_code(c)) for c in codes]
        return codes

    def check_code(self, user: User, code: str) -> bool:
        """A current TOTP code (each one usable once) or an unused recovery code (consumed)."""
        if not user.totp_enabled:
            return False
        code = _norm_code(code)
        step = self._match_totp(self._dec(user.totp_secret), code, user.totp_last_step)
        if step is not None:
            user.totp_last_step = step
            self.store.save_user(user)
            return True
        h = token_hash(code)
        if any(hmac.compare_digest(h, c) for c in user.recovery_codes):
            user.recovery_codes = [c for c in user.recovery_codes if c != h]
            self.store.save_user(user)
            return True
        return False

    def _require_code(self, user: User, code: str) -> None:
        if user.totp_enabled and not self.check_code(user, code):
            raise AuthError(400, "λάθος κωδικός")

    def totp_disable(self, user: User, code: str) -> None:
        if not user.totp_enabled:
            raise AuthError(409, "η επαλήθευση σε δύο βήματα δεν είναι ενεργή")
        self._require_code(user, code)
        user.totp_secret, user.totp_pending, user.totp_last_step, user.recovery_codes = None, None, 0, []
        self.store.save_user(user)

    def regenerate_codes(self, user: User, code: str) -> list[str]:
        if not user.totp_enabled:
            raise AuthError(409, "η επαλήθευση σε δύο βήματα δεν είναι ενεργή")
        self._require_code(user, code)
        codes = self._new_codes(user)
        self.store.save_user(user)
        return codes

    # ---- GDPR ----

    def delete_account(self, user: User, code: str = "") -> None:
        """Right to erasure (Art. 17): account, sessions, preferences, follows, push subscriptions."""
        self._require_code(user, code)
        self.store.delete_user_data(user.id)
        self.store.delete_user(user.id)


def user_export(store, user: User) -> dict:
    """Right of access / portability (Art. 15, 20). Secrets and hashes are left out."""
    return {
        "account": user.public(),
        "last_login_at": user.last_login_at,
        "preferences": store.get_preferences(user.id).model_dump(),
        "follows": [f.public() for f in store.list_follows(user.id)],
        "push_subscriptions": [{"endpoint": s.endpoint} for s in store.list_push(user.id)],
    }
