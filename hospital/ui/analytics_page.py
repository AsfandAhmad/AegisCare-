"""Real-time activity analytics (admin only)."""

from datetime import datetime, timedelta, timezone

import pandas as pd
import streamlit as st

from .. import config
from ..audit import fetch_logs
from ..rbac import Permission
from .session import log_view_once, require_permission


def _load(days: int) -> pd.DataFrame:
    start = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    df = fetch_logs(start=start)
    if df.empty:
        return df
    ts = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(None)
    df["day"] = ts.dt.date.astype(str)
    df["hour"] = ts.dt.floor("h")
    return df


def _charts(days: int) -> None:
    df = _load(days)
    if df.empty:
        st.info("No activity in the selected period.")
        return

    today = datetime.now(timezone.utc).date().isoformat()
    today_df = df[df["day"] == today]
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Actions today", len(today_df))
    c2.metric("Logins today", int((today_df["action"] == "login").sum()))
    c3.metric("Failed logins today", int((today_df["action"] == "login_failed").sum()))
    c4.metric("Active users today", today_df["user_id"].nunique())

    left, right = st.columns(2)
    with left:
        st.subheader("User actions per day")
        per_day = df.groupby(["day", "action"]).size().reset_index(name="count")
        st.bar_chart(per_day, x="day", y="count", color="action", stack=True)
    with right:
        st.subheader("Actions by role")
        by_role = (
            df.assign(role=df["role"].fillna("unknown"))
            .groupby(["role", "action"]).size().reset_index(name="count")
        )
        st.bar_chart(by_role, x="role", y="count", color="action", stack=True, horizontal=True)

    left, right = st.columns(2)
    with left:
        st.subheader("Login attempts")
        logins = df[df["action"].isin(["login", "login_failed"])]
        if logins.empty:
            st.caption("No login attempts in this period.")
        else:
            trend = logins.groupby(["day", "action"]).size().reset_index(name="count")
            st.line_chart(trend, x="day", y="count", color="action")
    with right:
        st.subheader("Most active users")
        top = (
            df.assign(username=df["username"].fillna("(unknown)"))
            .groupby("username").size().sort_values(ascending=False).head(10)
            .reset_index(name="actions")
        )
        st.dataframe(top, hide_index=True, width="stretch")

    st.caption(f"Updated {datetime.now().astimezone().strftime('%H:%M:%S')}")


def render_analytics() -> None:
    require_permission(Permission.VIEW_ANALYTICS)
    log_view_once("analytics", "Viewed activity analytics")
    st.title("Activity Analytics")

    c1, c2 = st.columns([2, 1])
    days = c1.select_slider("Period (days)", options=[1, 7, 14, 30, 90], value=14)
    live = c2.toggle(f"Live refresh ({config.ANALYTICS_REFRESH_SECONDS}s)", value=True)

    run_every = config.ANALYTICS_REFRESH_SECONDS if live else None
    st.fragment(run_every=run_every)(_charts)(days)
