from __future__ import annotations

from enum import Enum

_VIEWER_ACTIONS = {"view"}
_REVIEWER_ACTIONS = {"approve", "reject", "view"}
_ADMIN_ACTIONS = {"approve", "reject", "view", "configure"}

_PERMISSIONS: dict[str, set[str]] = {}


class Role(str, Enum):
    ADMIN = "admin"
    REVIEWER = "reviewer"
    VIEWER = "viewer"


_PERMISSIONS = {
    Role.ADMIN: _ADMIN_ACTIONS,
    Role.REVIEWER: _REVIEWER_ACTIONS,
    Role.VIEWER: _VIEWER_ACTIONS,
}


def has_permission(role: Role, action: str) -> bool:
    return action in _PERMISSIONS.get(role, set())
