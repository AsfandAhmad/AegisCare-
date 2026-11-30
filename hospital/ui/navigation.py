"""Role-aware page registry. A page only appears if the user's role allows it."""

from dataclasses import dataclass
from typing import Callable

import streamlit as st

from ..rbac import Permission, has_permission
from .analytics_page import render_analytics
from .audit_page import render_audit
from .export_page import render_export
from .home import render_home
from .patients_page import render_patients
from .records_page import render_records
from .retention_page import render_retention


@dataclass(frozen=True)
class PageSpec:
    render: Callable[[], None]
    title: str
    icon: str
    url_path: str
    # The page is shown if the role holds ANY of these. Empty = every user.
    permissions: tuple[Permission, ...] = ()

    def allowed_for(self, role: str) -> bool:
        return not self.permissions or any(has_permission(role, p) for p in self.permissions)


PAGES: tuple[PageSpec, ...] = (
    PageSpec(render_home, "Home", ":material/home:", "home"),
    PageSpec(
        render_patients, "Patient Records", ":material/folder_shared:", "patients",
        (Permission.VIEW_RAW, Permission.VIEW_ANONYMIZED, Permission.VIEW_PATIENT_LIST),
    ),
    PageSpec(
        render_records, "Manage Records", ":material/edit_note:", "records",
        (Permission.ADD_PATIENT, Permission.EDIT_PATIENT),
    ),
    PageSpec(
        render_audit, "Integrity Audit Log", ":material/policy:", "audit",
        (Permission.VIEW_AUDIT_LOG,),
    ),
    PageSpec(
        render_export, "Backup & Export", ":material/backup:", "export",
        (Permission.EXPORT_DATA,),
    ),
    PageSpec(
        render_analytics, "Activity Analytics", ":material/monitoring:", "analytics",
        (Permission.VIEW_ANALYTICS,),
    ),
    PageSpec(
        render_retention, "Data Retention", ":material/auto_delete:", "retention",
        (Permission.MANAGE_RETENTION,),
    ),
)


def build_navigation(role: str):
    allowed = [
        st.Page(p.render, title=p.title, icon=p.icon, url_path=p.url_path, default=(i == 0))
        for i, p in enumerate(PAGES)
        if p.allowed_for(role)
    ]
    return st.navigation(allowed)
