from math import ceil
from statistics import median

import streamlit as st

from src.simulate_test.runner import MODEL
from .dashboard import render_dashboard


def duration(ms):
    if ms < 1000:
        return f"{ms:,.1f} ms"
    return f"{ms / 1000:,.2f} s"


def render_results(rows, traffic):
    st.title("Inference Cost Forecast")
    success = sum(row["status"] == 200 for row in rows)
    times = sorted(row["latency_ms"] for row in rows if row["status"] == 200)
    speed = (f" · {duration(median(times))} median · "
             f"95% of successes within {duration(times[ceil(success * .95) - 1])}") if times else ""
    st.caption(f"Live test · {MODEL} · {success:,} of {len(rows):,} requests succeeded{speed}")
    render_dashboard(rows, traffic)
    with st.container(key="measurements"):
        render_measurements(rows, success)


def render_measurements(rows, success):
    st.header("Test Results")
    st.caption("Measured on the original traffic pattern. Forecast changes do not affect these results.")
    valid = sum(row["valid"] for row in rows)
    passed, failed, schema = st.columns(3)
    passed.metric("HTTP 200 Responses", success)
    failed.metric("Request Failures", len(rows) - success)
    schema.metric("Schema Matches", f"{valid} / {len(rows)}")
    limited = sum(row["status"] == 429 for row in rows)
    if limited:
        st.warning(f"Cerebellum returned HTTP 429 for {limited} of {len(rows)} requests. "
                   "These requests were rate-limited and excluded from latency percentiles.")
    st.caption("Schema checks verify JSON structure and constraints. Classification accuracy requires labeled examples.")
    st.subheader("End-to-End Latency")
    if rows[0]["status"] == 200:
        st.write(f"First request after idle took {duration(rows[0]['latency_ms'])}")
    else:
        st.write(f"First request failed: {rows[0]['error']}")
    summary = []
    for phase in ("Steady", "Spike"):
        group = [row for row in rows if row["phase"] == phase]
        times = sorted(row["latency_ms"] for row in group if row["status"] == 200)
        summary.append({
            "Phase": phase, "Sent": len(group), "Failed": len(group) - len(times),
            "Schema Matches": sum(row["valid"] for row in group),
            "Median": duration(median(times)) if times else "—",
            "95th Percentile": duration(times[ceil(len(times) * .95) - 1]) if times else "—",
            "Max Dispatch Delay": duration(max(row["dispatch_lag_ms"] for row in group)) if group else "—",
        })
    st.table(summary)
    st.caption("Latency covers HTTP 200 responses, including the first steady request. Dispatch delay measures how late the runner started each call.")
    st.subheader("Cerebellum Token Usage")
    for column, field, title in zip(st.columns(2), ("input_tokens", "output_tokens"), ("Input", "Output")):
        reported = [row[field] for row in rows if row[field] is not None]
        column.metric(f"{title} Tokens", f"{sum(reported):,}" if reported else "Unavailable")
        column.caption(f"Reported for {len(reported)} of {len(rows)} requests")
    with st.expander("Individual Responses"):
        st.dataframe(rows, hide_index=True)
