"""Login page."""

import sqlite3

import streamlit as st

from .. import config
from ..auth import authenticate, lockout_remaining
from .session import login_user


def render_login() -> None:
    _, center, _ = st.columns([1, 1.2, 1])
    with center:
        st.title("🏥 " + config.APP_TITLE)
        st.caption("Authorized hospital staff only. All access is logged.")

        if st.session_state.pop("timeout_notice", False):
            st.warning("Your session expired due to inactivity. Please log in again.")

        with st.form("login_form", clear_on_submit=False):
            username = st.text_input("Username")
            password = st.text_input("Password", type="password")
            submitted = st.form_submit_button("Log in", type="primary", width="stretch")

        if not submitted:
            return

        if not username.strip() or not password:
            st.error("Please enter both username and password.")
            return

        try:
            remaining = lockout_remaining(username)
            if remaining > 0:
                st.error(
                    f"Too many failed attempts. Try again in {remaining} seconds."
                )
                return

            user = authenticate(username, password)
        except sqlite3.Error:
            st.error("Authentication service is temporarily unavailable. Please retry.")
            return

        if user is None:
            st.error("Invalid username or password.")
            return

        login_user(user)
        st.rerun()
