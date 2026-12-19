import streamlit as st


def traffic_profile_input():
    st.subheader("Traffic Profile")
    idle = st.number_input("Idle time before first request (seconds)", key="idle_before_first_request_seconds", min_value=0, value=None, placeholder="300")
    profile = {"idle_before_first_request_seconds": idle}
    for phase in ("steady", "spike"):
        rate, duration = st.columns(2)
        profile[phase] = {
            "requests_per_second": rate.number_input(
                f"{phase.title()} requests per second", min_value=1, step=1, value=None,
                key=f"{phase}_requests_per_second",
                placeholder="2" if phase == "steady" else "10",
            ),
            "duration_seconds": duration.number_input(
                f"{phase.title()} duration (seconds)", min_value=1, value=None,
                key=f"{phase}_duration_seconds",
                placeholder="180" if phase == "steady" else "20",
            ),
        }
    return profile
