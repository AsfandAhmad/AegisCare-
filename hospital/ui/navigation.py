"""Role-aware page registry. A page only appears if the user's role allows it."""

from dataclasses import dataclass
from typing import Callable

import streamlit as st

from .. import config
from ..rbac import Permission, has_permission
from . import art
from .theme import esc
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
    nav_label: str
    url_path: str
    # The page is shown if the role holds ANY of these. Empty = every user.
    permissions: tuple[Permission, ...] = ()

    def allowed_for(self, role: str) -> bool:
        return not self.permissions or any(has_permission(role, p) for p in self.permissions)


PAGES: tuple[PageSpec, ...] = (
    PageSpec(render_home, "Dashboard", "Dashboard", "home"),
    PageSpec(
        render_patients, "Patient Records", "Patients", "patients",
        (Permission.VIEW_RAW, Permission.VIEW_ANONYMIZED, Permission.VIEW_PATIENT_LIST),
    ),
    PageSpec(
        render_records, "Manage Records", "Records", "records",
        (Permission.ADD_PATIENT, Permission.EDIT_PATIENT),
    ),
    PageSpec(
        render_audit, "Integrity Audit Log", "Audit Log", "audit",
        (Permission.VIEW_AUDIT_LOG,),
    ),
    PageSpec(
        render_export, "Backup & Export", "Backup", "export",
        (Permission.EXPORT_DATA,),
    ),
    PageSpec(
        render_analytics, "Activity Analytics", "Analytics", "analytics",
        (Permission.VIEW_ANALYTICS,),
    ),
    PageSpec(
        render_retention, "Data Retention", "Retention", "retention",
        (Permission.MANAGE_RETENTION,),
    ),
)


def build_navigation(role: str):
    """Register the role's pages with Streamlit and hide its sidebar menu.

    Returns (current_page, [(PageSpec, st.Page), ...]) so the top navbar can
    render links to exactly the pages this role may open.
    """
    allowed = [
        (p, st.Page(p.render, title=p.title, url_path=p.url_path, default=(i == 0)))
        for i, p in enumerate(PAGES)
        if p.allowed_for(role)
    ]
    current = st.navigation([page for _, page in allowed], position="hidden")
    return current, allowed


def render_navbar(user, current, allowed, on_logout: Callable[[], None]) -> None:
    """Two-row header: brand bar (hospital, signed-in user, logout) over a menu strip."""
    with st.container(key="navbar"):
        brand, who, out = st.columns([5, 1.6, 0.9], vertical_alignment="center")
        brand.html(
            f'<div class="hms-brand">{art.img(art.logo(), alt="AegisCare logo")}<div>'
            f"{art.wordmark(tagline=esc(config.PRODUCT_KIND))}</div></div>"
        )
        who.html(
            f'<div class="hms-user"><b>{esc(user.username)}</b><br>'
            f'<span class="hms-role">{esc(user.role)}</span></div>'
        )
        if out.button("Log out", key="nav_logout", width="stretch"):
            on_logout()

        with st.container(key="navmenu"):
            # Width follows label length; a spacer column keeps links left-aligned.
            widths = [len(spec.nav_label) + 4 for spec, _ in allowed]
            cols = st.columns(widths + [max(1, 90 - sum(widths))], gap="small")
            for col, (spec, page) in zip(cols, allowed):
                key = f"navactive_{spec.url_path}" if page.url_path == current.url_path else None
                with col, st.container(key=key):
                    st.page_link(page, label=spec.nav_label)
