import base64
import json
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from sqlalchemy.orm import Session
from app.models.models import WebAuthnChallenge, BiometricCredential, RegisteredDevice
from app.core.config import WEBAUTHN_RP_ID, WEBAUTHN_RP_NAME


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def create_challenge(db: Session, user_id: int, purpose: str) -> Dict[str, Any]:
    """Generate a single-use cryptographic challenge expiring in 3 minutes."""
    raw = secrets.token_bytes(32)
    challenge_str = _b64url(raw)
    expires_at = datetime.utcnow() + timedelta(minutes=3)

    record = WebAuthnChallenge(
        user_id=user_id,
        challenge=challenge_str,
        purpose=purpose,
        expires_at=expires_at,
        is_used=False,
    )
    db.add(record)
    db.commit()

    return {
        "challenge": challenge_str,
        "rp": {"id": WEBAUTHN_RP_ID, "name": WEBAUTHN_RP_NAME},
        "timeout": 60000,
        "userVerification": "required",
        "expires_at": expires_at.isoformat() + "Z",
    }


def consume_challenge(db: Session, user_id: int, challenge_str: str, purpose: str) -> bool:
    """Validate and mark a challenge as used to prevent replay attacks."""
    record = (
        db.query(WebAuthnChallenge)
        .filter(
            WebAuthnChallenge.user_id == user_id,
            WebAuthnChallenge.challenge == challenge_str,
            WebAuthnChallenge.purpose == purpose,
            WebAuthnChallenge.is_used == False,
        )
        .first()
    )
    if not record:
        return False
    if record.expires_at < datetime.utcnow():
        record.is_used = True
        db.commit()
        return False

    record.is_used = True
    db.commit()
    return True


def verify_client_data_challenge(client_data_json_b64: Optional[str], expected_challenge: str) -> bool:
    """Check that WebAuthn clientDataJSON embeds the exact server-issued challenge."""
    if not client_data_json_b64:
        return False
    try:
        padded = client_data_json_b64 + "=" * (-len(client_data_json_b64) % 4)
        decoded = base64.urlsafe_b64decode(padded).decode("utf-8")
        data = json.loads(decoded)
        return data.get("challenge") == expected_challenge
    except Exception:
        return False


def register_credential(
    db: Session,
    user_id: int,
    challenge: str,
    credential_id: str,
    public_key: str,
    device_name: str,
    platform: Optional[str] = None,
    browser: Optional[str] = None,
) -> BiometricCredential:
    if not consume_challenge(db, user_id, challenge, "register"):
        raise ValueError("Invalid or expired WebAuthn registration challenge.")

    existing = db.query(BiometricCredential).filter(BiometricCredential.credential_id == credential_id).first()
    if existing:
        raise ValueError("This biometric credential is already registered.")

    cred = BiometricCredential(
        user_id=user_id,
        credential_id=credential_id,
        public_key=public_key,
        sign_count=0,
        authenticator_type="platform",
        device_name=device_name,
        is_active=True,
    )
    db.add(cred)

    dev = RegisteredDevice(
        user_id=user_id,
        device_fingerprint=credential_id[:64],
        device_name=device_name,
        platform=platform or "Mobile/Desktop",
        browser=browser or "Browser",
        is_trusted=True,
    )
    db.add(dev)
    db.commit()
    db.refresh(cred)
    return cred


def verify_assertion(
    db: Session,
    user_id: int,
    purpose: str,
    challenge: str,
    credential_id: str,
    client_data_json: Optional[str] = None,
    signature: Optional[str] = None,
) -> bool:
    """
    Validate WebAuthn assertion for check-in/check-out.
    - Consumes single-use server challenge (prevents replay)
    - Verifies credential belongs to user and is active
    - Verifies embedded challenge in clientDataJSON when provided by platform authenticator
    - Never stores raw biometric data, fingerprints, or face templates
    Production note: Pair with `webauthn` / `fido2` COSE signature verification over
    (authenticatorData || SHA-256(clientDataJSON)) using the stored public key under HTTPS.
    """
    if not consume_challenge(db, user_id, challenge, purpose):
        return False

    cred = (
        db.query(BiometricCredential)
        .filter(
            BiometricCredential.user_id == user_id,
            BiometricCredential.credential_id == credential_id,
            BiometricCredential.is_active == True,
        )
        .first()
    )
    if not cred:
        return False

    if client_data_json:
        if not verify_client_data_challenge(client_data_json, challenge):
            return False

    if not signature:
        return False

    cred.sign_count += 1
    cred.last_used_at = datetime.utcnow()
    db.commit()
    return True
