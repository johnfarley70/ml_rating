import os
import json
import requests
import streamlit as st
from typing import Any, Dict

st.set_page_config(page_title="Australian Personal Motor — Streamlit UI", page_icon="🚗", layout="centered")

st.title("Australian Personal Motor — Streamlit UI")

# Sidebar: API base
default_api = os.environ.get("APM_API_BASE", "http://localhost:8000")
api_base = st.sidebar.text_input("API Base URL", value=default_api, help="Your FastAPI server base URL (e.g., http://localhost:8000)")

# Health
health_status = "checking…"
try:
    res = requests.get(f"{api_base}/health", timeout=5)
    if res.ok and res.json().get("status") == "ok":
        health_status = "healthy ✅"
    else:
        health_status = f"unavailable ❌ (HTTP {res.status_code})"
except Exception as ex:
    health_status = f"unavailable ❌ ({ex})"

st.sidebar.markdown(f"**API health:** {health_status}")

# Load coverages
try:
    cov_res = requests.get(f"{api_base}/coverages", timeout=5)
    coverages = cov_res.json().get("options", ["Liability", "Fire & Theft", "Comprehensive"]) if cov_res.ok else ["Liability", "Fire & Theft", "Comprehensive"]
except Exception:
    coverages = ["Liability", "Fire & Theft", "Comprehensive"]

with st.form("evaluate_form", clear_on_submit=False):
    coverage = st.selectbox("Coverage", options=coverages, index=0)
    mv_disabled = coverage != "Comprehensive"
    market_value = st.number_input("Market Value (Comprehensive only)", min_value=0.0, step=100.0, value=40000.0, disabled=mv_disabled, help="Required for Comprehensive")
    submitted = st.form_submit_button("Evaluate", use_container_width=True)

result: Dict[str, Any] | None = None
error = None
if submitted:
    try:
        payload = {"coverage": coverage}
        if coverage == "Comprehensive":
            payload["market_value"] = float(market_value)
        r = requests.post(f"{api_base}/evaluate", json=payload, timeout=10)
        if not r.ok:
            try:
                detail = r.json().get("detail")
            except Exception:
                detail = None
            raise RuntimeError(detail or f"HTTP {r.status_code}")
        result = r.json()
    except Exception as ex:
        error = str(ex)

if error:
    st.error(error)

if result:
    st.subheader("Result")
    terms = result.get("available_terms", {})
    if terms:
        # Display as a table
        import pandas as pd
        rows = []
        for name, t in terms.items():
            rows.append({
                "term": name,
                "value": t.get("value"),
                "available": t.get("available"),
                "editable": t.get("editable"),
                "notes": t.get("notes", ""),
            })
        df = pd.DataFrame(rows, columns=["term", "value", "available", "editable", "notes"])
        st.dataframe(df, use_container_width=True)
    if result.get("messages"):
        st.info("\\n".join(f"• {m}" for m in result["messages"]))
    with st.expander("Raw JSON"):
        st.code(json.dumps(result, indent=2), language="json")
    # Download button
    st.download_button("Download JSON", data=json.dumps(result, indent=2), file_name="evaluation.json", mime="application/json")

st.markdown("---")
st.caption("Streamlit client for Australian Personal Motor decision API. Set APM_API_BASE env var to change the default API base.")