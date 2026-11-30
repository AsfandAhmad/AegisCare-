"""Login page: hospital illustration panel on the left, sign-in form on the right."""

import sqlite3

import streamlit as st

from .. import config
from ..auth import authenticate, lockout_remaining
from . import art
from .session import login_user
from .theme import notice

_ART_PANEL = f"""
<div class="hms-login-art">
  <div class="hms-login-brand">{art.img(art.logo("#fff", "#111"), alt="AegisCare logo")}
    <div>{art.wordmark("xl")}<p>{config.PRODUCT_TAGLINE}</p></div></div>
  {art.img(art.login_city(), 'city', 'Hospital building illustration')}
  <ul>
    <li><b>Confidentiality</b><br>Encrypted &amp; masked records</li>
    <li><b>Integrity</b><br>Hash-chained audit trail</li>
    <li><b>Availability</b><br>Backups &amp; health checks</li>
    <li><b>GDPR</b><br>Consent &amp; retention limits</li>
  </ul>
</div>
"""


def render_login() -> None:
    left, right = st.columns([1.25, 1], gap="large", vertical_alignment="center")
    with left, st.container(key="login_art"):
        st.html(_ART_PANEL)

    with right, st.container(key="login_form"):
        st.html(
            f'<div class="hms-login-head">{art.img(art.logo())}<h2>Staff sign in</h2>'
            f"<p>Welcome to {config.PRODUCT_NAME}. Authorized hospital staff only; "
            "every access is recorded.</p></div>"
        )

        if st.session_state.pop("timeout_notice", False):
            notice("warning", "Your session expired due to inactivity. Please sign in again.")

        with st.form("login_form", clear_on_submit=False, border=False):
            username = st.text_input("Username", placeholder="e.g. admin")
            password = st.text_input("Password", type="password", placeholder="••••••••")
            submitted = st.form_submit_button("Sign in", type="primary", width="stretch")

        if not submitted:
            return

        if not username.strip() or not password:
            notice("danger", "Please enter both username and password.")
            return

        try:
            remaining = lockout_remaining(username)
            if remaining > 0:
                notice("danger", f"Too many failed attempts. Try again in {remaining} seconds.")
                return

            user = authenticate(username, password)
        except sqlite3.Error:
            notice("danger", "Authentication service is temporarily unavailable. Please retry.")
            return

        if user is None:
            notice("danger", "Invalid username or password.")
            return

        login_user(user)
        st.rerun()
