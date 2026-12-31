from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.core.database import get_db
from app.core.security import (
    verify_password, hash_password, create_access_token, log_audit
)
from app.models.models import User, BiometricCredential, RegisteredDevice, Employee
from app.schemas.schemas import (
    LoginRequest, ChangePasswordRequest, SetFallbackPinRequest,
    WebAuthnChallengeRequest, WebAuthnRegisterVerifyRequest, SelfProfileUpdate
)
from app.services import webauthn_svc
from app.api.deps import get_current_user

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


def _serialize_user(user: User):
    emp = user.employee
    return {
        "id": user.id,
        "email": user.email,
        "full_name": user.full_name,
        "role": user.role,
        "branch_id": user.branch_id,
        "has_fallback_pin": bool(user.fallback_pin_hash),
        "biometric_count": len([c for c in user.biometric_credentials if c.is_active]),
        "employee": {
            "id": emp.id,
            "emp_code": emp.emp_code,
            "phone": emp.phone,
            "department": emp.department.name if emp.department else None,
            "designation": emp.designation.name if emp.designation else None,
            "branch_id": emp.branch_id,
            "branch_name": emp.branch.name if emp.branch else None,
            "photo_url": emp.photo_url,
            "joining_date": str(emp.joining_date),
            "status": emp.status,
            "monthly_salary": emp.monthly_salary,
            "address": emp.address,
            "emergency_contact": emp.emergency_contact,
            "location_consent_given": emp.location_consent_given,
        } if emp else None,
    }


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid email or password.")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="Your account is deactivated. Contact HR.")

    user.last_login_at = datetime.utcnow()
    db.commit()

    token = create_access_token({"sub": str(user.id), "role": user.role, "email": user.email})
    log_audit(db, user.id, "LOGIN", "User", user.id, f"User logged in ({user.role})", request.client.host if request.client else None)

    return {"access_token": token, "token_type": "bearer", "user": _serialize_user(user)}


@router.get("/me")
def get_me(current_user: User = Depends(get_current_user)):
    return _serialize_user(current_user)


@router.put("/me/profile")
def update_my_profile(
    payload: SelfProfileUpdate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    emp = current_user.employee
    if not emp:
        raise HTTPException(status_code=404, detail="No employee profile linked to this account.")
    if payload.phone is not None:
        emp.phone = payload.phone.strip()
    if payload.address is not None:
        emp.address = payload.address.strip()
    if payload.emergency_contact is not None:
        emp.emergency_contact = payload.emergency_contact.strip()
    if payload.location_consent_given is not None:
        emp.location_consent_given = payload.location_consent_given
        if payload.location_consent_given:
            emp.location_consent_at = datetime.utcnow()
    db.commit()
    return {"message": "Profile updated successfully.", "user": _serialize_user(current_user)}


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(payload.current_password, current_user.hashed_password):
        raise HTTPException(status_code=400, detail="Current password is incorrect.")
    current_user.hashed_password = hash_password(payload.new_password)
    db.commit()
    log_audit(db, current_user.id, "PASSWORD_CHANGED", "User", current_user.id)
    return {"message": "Password changed successfully."}


@router.post("/fallback-pin")
def set_fallback_pin(
    payload: SetFallbackPinRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Set a secure PIN for attendance on devices that do not support WebAuthn biometrics."""
    current_user.fallback_pin_hash = hash_password(payload.pin)
    db.commit()
    log_audit(db, current_user.id, "FALLBACK_PIN_SET", "User", current_user.id, "Fallback attendance PIN configured.")
    return {"message": "Fallback attendance PIN saved securely."}


@router.post("/webauthn/challenge")
def get_webauthn_challenge(
    payload: WebAuthnChallengeRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    options = webauthn_svc.create_challenge(db, current_user.id, payload.purpose)
    options["user"] = {
        "id": str(current_user.id),
        "name": current_user.email,
        "displayName": current_user.full_name,
    }
    creds = (
        db.query(BiometricCredential)
        .filter(BiometricCredential.user_id == current_user.id, BiometricCredential.is_active == True)
        .all()
    )
    options["allowCredentials"] = [
        {"id": c.credential_id, "type": "public-key", "transports": ["internal"]}
        for c in creds
    ]
    return options


@router.post("/webauthn/register")
def register_biometric_device(
    payload: WebAuthnRegisterVerifyRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        cred = webauthn_svc.register_credential(
            db,
            user_id=current_user.id,
            challenge=payload.challenge,
            credential_id=payload.credential_id,
            public_key=payload.public_key,
            device_name=payload.device_name,
            platform=payload.platform,
            browser=payload.browser,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    log_audit(db, current_user.id, "BIOMETRIC_DEVICE_REGISTERED", "BiometricCredential", cred.id, f"Device: {cred.device_name}")
    return {
        "message": "Biometric device registered securely. Only public key metadata is stored.",
        "credential": {
            "id": cred.id,
            "credential_id": cred.credential_id[:24] + "...",
            "device_name": cred.device_name,
            "created_at": cred.created_at.isoformat(),
        },
    }


@router.get("/devices")
def list_my_devices(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    creds = (
        db.query(BiometricCredential)
        .filter(BiometricCredential.user_id == current_user.id)
        .order_by(BiometricCredential.created_at.desc())
        .all()
    )
    return [
        {
            "id": c.id,
            "device_name": c.device_name,
            "authenticator_type": c.authenticator_type,
            "is_active": c.is_active,
            "sign_count": c.sign_count,
            "created_at": c.created_at.isoformat() if c.created_at else None,
            "last_used_at": c.last_used_at.isoformat() if c.last_used_at else None,
        }
        for c in creds
    ]


@router.delete("/devices/{cred_id}")
def revoke_device(
    cred_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    cred = (
        db.query(BiometricCredential)
        .filter(BiometricCredential.id == cred_id, BiometricCredential.user_id == current_user.id)
        .first()
    )
    if not cred:
        raise HTTPException(status_code=404, detail="Device not found.")
    cred.is_active = False
    db.commit()
    log_audit(db, current_user.id, "BIOMETRIC_DEVICE_REVOKED", "BiometricCredential", cred.id)
    return {"message": "Device revoked."}
