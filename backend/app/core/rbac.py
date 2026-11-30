"""
Role-Based Access Control (RBAC) hierarchy definitions.
Shared with app.api.deps.require_role so there is a single source of truth.
"""

from enum import StrEnum


class Role(StrEnum):
    """User roles in ascending privilege order."""

    VIEWER = "viewer"
    ANALYST = "analyst"
    MANAGER = "manager"
    ADMIN = "admin"


# Numeric hierarchy for comparison
ROLE_HIERARCHY: dict[str, int] = {
    Role.VIEWER: 1,
    Role.ANALYST: 2,
    Role.MANAGER: 3,
    Role.ADMIN: 4,
}
