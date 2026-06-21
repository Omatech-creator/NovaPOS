"""
Authentication & session management.

Holds the currently logged-in user, checks role permissions, records audit logs
and supports an idle session timeout.
"""
from __future__ import annotations

import time
from datetime import datetime

from config.settings import PERMISSIONS
from database.db import session_scope
from models import AuditLog, User
from utils.security import hash_password, verify_password


class Session:
    """In-memory session for the active user."""

    user_id: int | None = None
    username: str | None = None
    full_name: str | None = None
    role: str | None = None
    last_activity: float = 0.0

    @classmethod
    def login(cls, user: User) -> None:
        cls.user_id = user.id
        cls.username = user.username
        cls.full_name = user.full_name
        cls.role = user.role
        cls.touch()

    @classmethod
    def logout(cls) -> None:
        cls.user_id = cls.username = cls.full_name = cls.role = None

    @classmethod
    def touch(cls) -> None:
        cls.last_activity = time.time()

    @classmethod
    def is_idle(cls, timeout_min: int) -> bool:
        if not cls.user_id:
            return False
        return (time.time() - cls.last_activity) > timeout_min * 60

    @classmethod
    def can(cls, perm: str) -> bool:
        """True if the active role has *perm* (a module key or an action key).

        Admin holds the ``"*"`` wildcard and is granted everything.
        """
        if not cls.role:
            return False
        grants = PERMISSIONS.get(cls.role, set())
        return "*" in grants or perm in grants

    @classmethod
    def at_least(cls, role: str) -> bool:
        """True if the active role ranks at or above *role* (Cashier<Manager<Admin)."""
        from config.settings import ROLE_RANK
        return ROLE_RANK.get(cls.role, 0) >= ROLE_RANK.get(role, 99)


class AuthController:
    @staticmethod
    def authenticate(username: str, password: str) -> tuple[bool, str]:
        """Return (success, message). On success the Session is populated."""
        if not username or not password:
            return False, "Enter username and password."
        with session_scope() as s:
            user = s.query(User).filter_by(username=username.strip()).first()
            if not user or not user.active:
                return False, "Invalid credentials or inactive account."
            if not verify_password(password, user.password_hash):
                return False, "Invalid credentials."
            user.last_login = datetime.utcnow()
            Session.login(user)
            s.add(AuditLog(user_id=user.id, username=user.username,
                           action="login", details="User logged in"))
        return True, "Welcome!"

    @staticmethod
    def log(action: str, details: str = "") -> None:
        try:
            with session_scope() as s:
                s.add(AuditLog(user_id=Session.user_id, username=Session.username,
                               action=action, details=details))
        except Exception:
            pass

    # ----- user management ------------------------------------------------- #
    @staticmethod
    def list_users() -> list[dict]:
        with session_scope() as s:
            return [
                {"id": u.id, "username": u.username, "full_name": u.full_name,
                 "role": u.role, "email": u.email, "active": u.active,
                 "last_login": u.last_login.strftime("%Y-%m-%d %H:%M")
                 if u.last_login else "-"}
                for u in s.query(User).order_by(User.username).all()
            ]

    @staticmethod
    def create_user(username, full_name, password, role, email="") -> tuple[bool, str]:
        with session_scope() as s:
            if s.query(User).filter_by(username=username).first():
                return False, "Username already exists."
            s.add(User(username=username, full_name=full_name,
                       password_hash=hash_password(password), role=role,
                       email=email))
        AuthController.log("create_user", f"Created {username} ({role})")
        return True, "User created."

    @staticmethod
    def reset_password(user_id: int, new_password: str) -> tuple[bool, str]:
        with session_scope() as s:
            u = s.get(User, user_id)
            if not u:
                return False, "User not found."
            u.password_hash = hash_password(new_password)
        AuthController.log("reset_password", f"Reset password for user {user_id}")
        return True, "Password updated."

    @staticmethod
    def set_active(user_id: int, active: bool) -> None:
        with session_scope() as s:
            u = s.get(User, user_id)
            if u:
                u.active = active

    @staticmethod
    def audit_logs(limit: int = 200) -> list[dict]:
        with session_scope() as s:
            rows = (s.query(AuditLog)
                    .order_by(AuditLog.created_at.desc()).limit(limit).all())
            return [{"time": r.created_at.strftime("%Y-%m-%d %H:%M"),
                     "user": r.username or "-", "action": r.action,
                     "details": r.details or ""} for r in rows]
