"""Real-time activity analytics (admin only)."""

from datetime import datetime, timedelta, timezone

import altair as alt
import pandas as pd
import streamlit as st

from .. import config
from ..audit import fetch_logs
from ..rbac import Permission
from . import art
from .session import log_view_once, require_permission
from .theme import caption, notice, page_header, section, stat_cards, table


def _load(days: int) -> pd.DataFrame:
    start = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat(timespec="seconds")
    df = fetch_logs(start=start)
    if df.empty:
        return df
    ts = pd.to_datetime(df["timestamp"], utc=True).dt.tz_convert(None)
    df["day"] = ts.dt.date.astype(str)
    df["hour"] = ts.dt.floor("h")
    return df


def _style(chart: alt.Chart, height: int = 260) -> alt.Chart:
    return (
        chart.properties(height=height, background="#ffffff")
        .configure_view(stroke="#111111", strokeWidth=1.5)
        .configure_axis(labelColor="#111111", titleColor="#111111", domainColor="#111111",
                        tickColor="#111111", gridColor="#ececec", labelFontSize=11)
        .configure_legend(labelColor="#111111", titleColor="#111111", orient="bottom")
    )


def _charts(days: int) -> None:
    df = _load(days)
    if df.empty:
        notice("info", "No activity in the selected period.")
        return

    today = datetime.now(timezone.utc).date().isoformat()
    today_df = df[df["day"] == today]
    stat_cards([
        ("Actions today", len(today_df), "activity"),
        ("Logins today", int((today_df["action"] == "login").sum()), "login"),
        ("Failed logins today", int((today_df["action"] == "login_failed").sum()), "alert"),
        ("Active users today", today_df["user_id"].nunique(), "users"),
    ])

    left, right = st.columns(2, gap="large")
    with left:
        section("User actions per day")
        per_day = df.groupby("day").size().reset_index(name="actions")
        per_day["day"] = pd.to_datetime(per_day["day"])
        st.altair_chart(_style(
            alt.Chart(per_day).mark_bar(color="#111111", width={"band": 0.75},
                                        cornerRadiusTopLeft=3, cornerRadiusTopRight=3)
            .encode(x=alt.X("yearmonthdate(day):T", title=None,
                            axis=alt.Axis(format="%d %b", labelAngle=-45)),
                    y=alt.Y("actions:Q", title="Actions"),
                    tooltip=[alt.Tooltip("yearmonthdate(day):T", title="Day"), "actions:Q"])
        ), width="stretch")
    with right:
        section("Actions by type")
        by_type = df.groupby("action").size().reset_index(name="count")
        st.altair_chart(_style(
            alt.Chart(by_type).mark_bar(color="#111111", cornerRadiusEnd=3)
            .encode(y=alt.Y("action:N", sort="-x", title=None),
                    x=alt.X("count:Q", title="Count"), tooltip=["action", "count"])
        ), width="stretch")

    left, right = st.columns(2, gap="large")
    with left:
        section("Login attempts", "solid = success, dashed = failed")
        logins = df[df["action"].isin(["login", "login_failed"])]
        if logins.empty:
            caption("No login attempts in this period.")
        else:
            trend = logins.groupby(["day", "action"]).size().reset_index(name="count")
            st.altair_chart(_style(
                alt.Chart(trend).mark_line(point={"filled": True, "color": "#111111"},
                                           color="#111111", strokeWidth=2.2)
                .encode(x=alt.X("day:T", title=None, axis=alt.Axis(format="%d %b")),
                        y=alt.Y("count:Q", title="Attempts"),
                        strokeDash=alt.StrokeDash("action:N", title=None,
                                                  scale=alt.Scale(domain=["login", "login_failed"],
                                                                  range=[[1, 0], [6, 4]])),
                        tooltip=["day:T", "action", "count"])
            ), width="stretch")
    with right:
        section("Actions by role")
        by_role = (df.assign(role=df["role"].fillna("unknown"))
                   .groupby("role").size().reset_index(name="count"))
        st.altair_chart(_style(
            alt.Chart(by_role).mark_bar(color="#111111", cornerRadiusEnd=3)
            .encode(y=alt.Y("role:N", sort="-x", title=None),
                    x=alt.X("count:Q", title="Actions"), tooltip=["role", "count"]),
            height=180,
        ), width="stretch")

    section("Most active users")
    top = (
        df.assign(username=df["username"].fillna("(unknown)"))
        .groupby(["username"]).size().sort_values(ascending=False).head(10)
        .reset_index(name="actions")
    )
    table(top)
    caption(f"Updated {datetime.now().astimezone().strftime('%H:%M:%S')}")


def render_analytics() -> None:
    require_permission(Permission.VIEW_ANALYTICS)
    log_view_once("analytics", "Viewed activity analytics")
    page_header(
        "Admin only · Live monitoring", "Activity Analytics",
        "Real-time view of what staff are doing in the system, built from the audit log.",
        art.monitor_chart(),
    )

    c1, c2 = st.columns([2, 1], vertical_alignment="bottom")
    days = c1.select_slider("Period (days)", options=[1, 7, 14, 30, 90], value=14)
    live = c2.toggle(f"Live refresh ({config.ANALYTICS_REFRESH_SECONDS}s)", value=True)

    run_every = config.ANALYTICS_REFRESH_SECONDS if live else None
    st.fragment(run_every=run_every)(_charts)(days)
