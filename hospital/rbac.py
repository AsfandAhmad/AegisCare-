"""Role-based access control: which role may do what."""

from enum import Enum

from .audit import log_action


class Permission(str, Enum):
    VIEW_RAW = "view_raw"                  # decrypted names, contacts, diagnoses
    VIEW_ANONYMIZED = "view_anonymized"    # masked / pseudonymized records
    VIEW_PATIENT_LIST = "view_patient_list"  # non-sensitive columns only
    ADD_PATIENT = "add_patient"
    EDIT_PATIENT = "edit_patient"
    ANONYMIZE = "anonymize"
    VIEW_AUDIT_LOG = "view_audit_log"
    EXPORT_DATA = "export_data"
    VIEW_ANALYTICS = "view_analytics"
    MANAGE_RETENTION = "manage_retention"


ROLE_PERMISSIONS: dict[str, frozenset[Permission]] = {
    "admin": frozenset(Permission),
    "doctor": frozenset({Permission.VIEW_ANONYMIZED}),
    "receptionist": frozenset(
        {Permission.VIEW_PATIENT_LIST, Permission.ADD_PATIENT, Permission.EDIT_PATIENT}
    ),
}


def has_permission(role: str | None, permission: Permission) -> bool:
    return permission in ROLE_PERMISSIONS.get(role or "", frozenset())


class PermissionDenied(PermissionError):
    pass


def authorize(user, permission: Permission) -> None:
    """Server-side guard for data operations. Logs and raises on denial.

    UI hiding alone is not enough: every write path calls this so a role can
    never modify data it is not entitled to, even if the UI is bypassed.
    """
    if user is None or not has_permission(user.role, permission):
        log_action(
            "error",
            getattr(user, "user_id", None),
            getattr(user, "role", None),
            f"Unauthorized attempt: '{permission.value}' denied",
        )
        raise PermissionDenied(f"Role is not permitted to perform '{permission.value}'")


def permissions_for(role: str | None) -> list[str]:
    return sorted(p.value for p in ROLE_PERMISSIONS.get(role or "", frozenset()))
