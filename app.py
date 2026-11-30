"""Entry point: streamlit run app.py"""

import logging
import sqlite3
from datetime import datetime, timezone

import streamlit as st

from hospital import config
from hospital.audit import log_action
from hospital.db import init_db
from hospital.gdpr import has_consented
from hospital.ui.consent import render_consent_banner
from hospital.ui.footer import render_footer
from hospital.ui.login import render_login
from hospital.ui.navigation import build_navigation, render_navbar
from hospital.ui.session import current_user, enforce_idle_timeout, logout
from hospital.ui.theme import caption, inject_css, notice

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("hospital.app")

st.set_page_config(page_title=config.APP_TITLE, page_icon="🛡️", layout="wide",
                   initial_sidebar_state="collapsed")
inject_css()


@st.cache_resource
def _initialize() -> datetime:
    """Create/upgrade the database once per server process. Returns the start time.

    A failure is not cached, so the next rerun retries automatically.
    """
    init_db()
    return datetime.now(timezone.utc)


def _service_unavailable(message: str) -> None:
    notice("danger", message)
    caption("Your data is safe. The system will reconnect automatically.")
    if st.button("Retry", type="primary"):
        st.rerun()
    st.stop()


try:
    started_at = _initialize()
except (sqlite3.Error, OSError):
    logger.exception("Database initialization failed")
    _service_unavailable("The patient database is currently unavailable.")

enforce_idle_timeout()

user = current_user()
if user is None:
    render_login()
    render_footer(started_at)
    st.stop()

# GDPR consent gate: nothing else is reachable until the notice is accepted.
try:
    consented = has_consented(user)
except sqlite3.Error:
    logger.exception("Consent lookup failed")
    _service_unavailable("Unable to verify your consent status right now.")
if not consented:
    render_consent_banner(user)
    render_footer(started_at)
    st.stop()

page, allowed_pages = build_navigation(user.role)


def _logout_and_restart() -> None:
    logout()
    st.rerun()


render_navbar(user, page, allowed_pages, _logout_and_restart)

# Error boundary: a failure inside one page never takes down the whole app.
try:
    page.run()
except sqlite3.Error as exc:
    logger.exception("Database error on page %s", page.title)
    log_action("error", user.user_id, user.role,
               f"Database error on '{page.title}': {type(exc).__name__}")
    notice("danger", "A database error occurred. Please retry in a moment.")
    st.button("Retry", type="primary")
except Exception as exc:
    logger.exception("Unexpected error on page %s", page.title)
    log_action("error", user.user_id, user.role,
               f"Unexpected error on '{page.title}': {type(exc).__name__}")
    notice("danger", "Something went wrong on this page. The error has been logged.")

render_footer(started_at)
