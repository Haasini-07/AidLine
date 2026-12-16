"""
AidLine RBAC / Auth
--------------------
JWT-based authentication with role guards, built for a demo today and a
real identity provider tomorrow.

Demo mode (default): POST /api/auth/demo-login {role, actor_id} issues a
signed JWT for that role with no password, so the hackathon build stays
usable without standing up a full user store. This is explicitly a demo
shortcut, not a production login path.

Production path: swap DEMO_AUTH_ENABLED off and point verify_password /
get_user_by_username at a real user table (see README "Auth upgrade path").
Everything downstream (guards, token shape, role checks) is unchanged.
"""
from __future__ import annotations
import os, time
from typing import Literal, Optional
import jwt
from fastapi import Depends, HTTPException, Header

Role = Literal['CITIZEN', 'RESPONDER', 'CONTROL_OPERATOR', 'ADMIN']
ROLES: set[str] = {'CITIZEN', 'RESPONDER', 'CONTROL_OPERATOR', 'ADMIN'}

APP_SECRET = os.getenv('APP_SECRET', 'dev-insecure-secret-change-me')
JWT_ALG = 'HS256'
TOKEN_TTL_SECONDS = 12 * 3600
DEMO_AUTH_ENABLED = os.getenv('DEMO_AUTH_ENABLED', 'true').lower() != 'false'

if not DEMO_AUTH_ENABLED and (
    APP_SECRET.lower().startswith(('dev-', 'change-me', 'replace-me', 'replace-with')) or len(APP_SECRET) < 32
):
    raise RuntimeError(
        'Production authentication requires APP_SECRET to be a unique random value '
        'of at least 32 characters. Configure it before disabling demo auth.'
    )

if APP_SECRET == 'dev-insecure-secret-change-me' and os.getenv('DATABASE_URL', '').startswith('postgres'):
    # Loud, not silent: a postgres DATABASE_URL signals a non-local deployment.
    import warnings
    warnings.warn('APP_SECRET is unset in a non-sqlite environment. Set a real secret before going live.')


def issue_token(actor_id: str, role: Role, display_name: str = '') -> str:
    if role not in ROLES:
        raise ValueError(f'Unknown role: {role}')
    now = int(time.time())
    payload = {
        'sub': actor_id,
        'role': role,
        'name': display_name or actor_id,
        'iat': now,
        'exp': now + TOKEN_TTL_SECONDS,
    }
    return jwt.encode(payload, APP_SECRET, algorithm=JWT_ALG)


class Principal:
    __slots__ = ('actor_id', 'role', 'name')

    def __init__(self, actor_id: str, role: str, name: str):
        self.actor_id = actor_id
        self.role = role
        self.name = name

    def __repr__(self):
        return f'Principal({self.actor_id}, {self.role})'


def _decode(token: str) -> Principal:
    try:
        data = jwt.decode(token, APP_SECRET, algorithms=[JWT_ALG])
    except jwt.ExpiredSignatureError:
        raise HTTPException(401, 'Session expired. Please sign in again.')
    except jwt.InvalidTokenError:
        raise HTTPException(401, 'Invalid session token.')
    role = data.get('role')
    if role not in ROLES:
        raise HTTPException(401, 'Session token has an invalid role.')
    return Principal(data.get('sub', 'unknown'), role, data.get('name', ''))


def get_principal(authorization: Optional[str] = Header(None)) -> Optional[Principal]:
    """Best-effort: returns None if no/garbled token, never raises.
    Use this on routes that behave differently for anonymous vs authenticated
    callers (e.g. citizen SOS, which stays usable without an account)."""
    if not authorization or not authorization.lower().startswith('bearer '):
        return None
    token = authorization.split(' ', 1)[1].strip()
    if not token:
        return None
    try:
        return _decode(token)
    except HTTPException:
        return None


def require_auth(authorization: Optional[str] = Header(None)) -> Principal:
    if not authorization or not authorization.lower().startswith('bearer '):
        raise HTTPException(401, 'Missing Authorization bearer token.')
    return _decode(authorization.split(' ', 1)[1].strip())


def require_role(*allowed: Role):
    """Dependency factory: require_role('RESPONDER','ADMIN')."""
    def _dep(principal: Principal = Depends(require_auth)) -> Principal:
        if principal.role not in allowed:
            raise HTTPException(403, f'This action requires role {" or ".join(allowed)}, not {principal.role}.')
        return principal
    return _dep


# Convenience guards used across app/main.py
require_responder = require_role('RESPONDER', 'ADMIN')
require_operator = require_role('CONTROL_OPERATOR', 'ADMIN')
require_admin = require_role('ADMIN')
require_operator_or_responder = require_role('CONTROL_OPERATOR', 'RESPONDER', 'ADMIN')
