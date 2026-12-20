from __future__ import annotations

from fastapi import Depends, Header, HTTPException, status

from ..security.rbac import Role, has_permission


def get_current_role(x_user_role: str = Header(default="viewer")) -> Role:
    try:
        return Role(x_user_role.lower())
    except ValueError:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Unknown role: {x_user_role!r}. Valid roles: {[r.value for r in Role]}",
        )


def require_role(minimum: Role, action: str):
    """
    Dependency factory.

    `minimum` is the lowest Role whose permission set includes `action`.
    The request is rejected with 403 if the caller's role cannot perform
    `action` — rather than doing a hierarchy comparison, we delegate to
    `has_permission` so the permission table remains the single source of truth.
    """
    def dependency(role: Role = Depends(get_current_role)) -> Role:
        if not has_permission(role, action):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role {role.value!r} is not permitted to perform {action!r}.",
            )
        return role

    return dependency
