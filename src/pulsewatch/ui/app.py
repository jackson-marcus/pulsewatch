"""Streamlit control room: replay control, alert feed, NAB browser.

Streamlit can't hold a WebSocket, so this polls REST every 2s; the
true-realtime view is the /live page served by the API itself.
"""

from __future__ import annotations

import os

import httpx
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

API_URL = os.environ.get("PULSEWATCH_API_URL", "http://localhost:8030")

st.set_page_config(page_title="pulsewatch", page_icon="🫀", layout="wide")
st.title("🫀 pulsewatch")
st.caption("Online anomaly detection over metric streams — control room")


def _get(path: str, **params):
    try:
        r = httpx.get(f"{API_URL}{path}", params=params, timeout=10)
        return r.json() if r.status_code == 200 else None
    except httpx.HTTPError:
        return None


health = _get("/health")
if health is None:
    st.error(f"API not reachable at {API_URL}. Start it with `make api` or `docker compose up`.")
    st.stop()

col1, col2, col3 = st.columns([2, 1, 1])
with col1:
    st.markdown(
        f"**Live page (true realtime):** [{API_URL}/live]({API_URL}/live) — "
        "WebSocket chart with alert markers"
    )
with col2:
    st.metric("WS clients", health["ws_clients"])
with col3:
    running = health["replay"]["running"]
    st.metric("Replay", "running" if running else "idle")

tab_replay, tab_alerts, tab_nab = st.tabs(["Replay control", "Alert feed", "NAB browser"])

with tab_replay:
    series_meta = _get("/series") or []
    options = ["synthetic demo"] + [s["series"] for s in series_meta]
    chosen = st.selectbox("Stream source", options)
    speedup = st.slider("Speedup", 10, 2000, 120, step=10)
    c1, c2 = st.columns(2)
    if c1.button("▶ Start replay", type="primary"):
        payload = {"speedup": speedup}
        if chosen != "synthetic demo":
            payload["series"] = chosen
        r = httpx.post(f"{API_URL}/replay/start", json=payload, timeout=30)
        st.success(r.json()) if r.status_code == 200 else st.error(r.text)
    if c2.button("⏹ Stop"):
        httpx.post(f"{API_URL}/replay/stop", timeout=10)
        st.info("Stopped.")
    if running:
        state = health["replay"]
        st.progress(min(state["position"] / max(state["total"], 1), 1.0))
        st.caption(f"{state['series']}: {state['position']}/{state['total']} points")


@st.fragment(run_every=2)
def alert_feed():
    alerts = _get("/alerts", limit=50) or []
    if not alerts:
        st.info("No alerts yet — start a replay.")
        return
    df = pd.DataFrame(alerts)
    df["time"] = pd.to_datetime(df["ts"], unit="s").dt.strftime("%H:%M:%S")
    counts = df["severity"].value_counts()
    c1, c2 = st.columns(2)
    c1.metric("⚠️ warn", int(counts.get("warn", 0)))
    c2.metric("🚨 critical", int(counts.get("critical", 0)))
    st.dataframe(
        df[["time", "severity", "series", "detector", "score", "value", "count", "detail"]],
        use_container_width=True,
        hide_index=True,
    )


with tab_alerts:
    alert_feed()

with tab_nab:
    series_meta = _get("/series") or []
    if not series_meta:
        st.info("No NAB data downloaded. Run `python -m pulsewatch.data.download`.")
    else:
        chosen = st.selectbox("Series", [s["series"] for s in series_meta], key="nab_series")
        meta = next(s for s in series_meta if s["series"] == chosen)
        st.caption(f"{meta['n_anomaly_windows']} labeled anomaly window(s)")
        hist = _get(f"/history/{chosen}", tail=1500)
        if hist:
            fig = go.Figure(go.Scatter(x=hist["timestamps"], y=hist["values"], mode="lines"))
            fig.update_layout(height=380, margin={"l": 20, "r": 20, "t": 20, "b": 20})
            st.plotly_chart(fig, use_container_width=True)
