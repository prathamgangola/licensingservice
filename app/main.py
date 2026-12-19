import os
import secrets
from datetime import UTC, datetime
from pathlib import Path

from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from . import crypto
from .db import Database
from .service import LicenseService


class IssueRequest(BaseModel):
    tenant: str = Field(min_length=1)
    installation_id: str = Field(min_length=1)
    max_users: int = Field(gt=0)
    valid_days: int = Field(gt=0)


class RenewRequest(BaseModel):
    installation_id: str = Field(min_length=1)
    valid_days: int = Field(gt=0)
    max_users: int | None = Field(default=None, gt=0)


class RedeemRequest(BaseModel):
    token: str
    installation_id: str = Field(min_length=1)
    users_in_use: int = Field(ge=0)


def create_app(db_path=None, key_path=None, admin_key=None, now=None) -> FastAPI:
    db_path = db_path or os.getenv("LICENSE_DB", "licenses.db")
    key_path = Path(key_path or os.getenv("LICENSE_KEY_FILE", "keys/license_private.pem"))
    admin_key = admin_key or os.getenv("LICENSE_ADMIN_KEY")
    if not admin_key:
        raise RuntimeError("Set LICENSE_ADMIN_KEY (admin endpoints are never open by default).")

    private_key = crypto.load_or_create_private_key(key_path)
    service = LicenseService(Database(db_path), private_key, now or (lambda: datetime.now(UTC)))

    app = FastAPI(title="Licensing service", version="0.1.0")
    app.state.service = service

    # Only needed when the dashboard is served from a different origin than the API.
    origins = [o.strip() for o in os.getenv("LICENSE_CORS_ORIGINS", "").split(",") if o.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"], allow_headers=["*"])

    def require_admin(x_admin_key: str = Header(default="")):
        if not secrets.compare_digest(x_admin_key, admin_key):
            raise HTTPException(401, "admin key required")

    @app.get("/health")
    def health():
        return {"status": "ok"}

    @app.get("/public-key")
    def public_key():
        """Distribute this with the product so licenses can also be verified offline."""
        return {"algorithm": "Ed25519", "pem": crypto.public_key_pem(private_key)}

    @app.post("/redeem")
    def redeem(req: RedeemRequest):
        verdict = service.redeem(req.token, req.installation_id, req.users_in_use)
        body = {"valid": verdict.accepted, "reason": verdict.reason, "expires_at": verdict.expires_at, "max_users": verdict.max_users}
        if not verdict.accepted:
            raise HTTPException(403, body)
        return body

    @app.get("/admin/licenses", dependencies=[Depends(require_admin)])
    def list_licenses():
        return service.list_licenses()

    @app.post("/admin/licenses", dependencies=[Depends(require_admin)], status_code=201)
    def issue(req: IssueRequest):
        return service.issue(req.tenant, req.installation_id, req.max_users, req.valid_days)

    @app.post("/admin/licenses/renew", dependencies=[Depends(require_admin)], status_code=201)
    def renew(req: RenewRequest):
        try:
            return service.renew(req.installation_id, req.valid_days, req.max_users)
        except KeyError:
            raise HTTPException(404, "unknown installation_id")

    @app.post("/admin/licenses/{license_id}/revoke", dependencies=[Depends(require_admin)])
    def revoke(license_id: int):
        if not service.revoke(license_id):
            raise HTTPException(404, "unknown license")
        return {"revoked": True}

    @app.get("/admin/licenses/{license_id}/redemptions", dependencies=[Depends(require_admin)])
    def redemptions(license_id: int):
        return service.redemptions(license_id)

    return app
