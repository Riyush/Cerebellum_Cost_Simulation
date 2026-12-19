from pathlib import Path

import streamlit as st

from src.collect_simulation_inputs import render_input_form
from src.preview_test import render_run, render_test_preview, return_to_preview
from src.preview_test.results import render_results

st.set_page_config(page_title="Cerebellum Cost Simulator", layout="wide")
styles = Path(__file__).with_name("dashboard.css").read_text(encoding="utf-8")
st.html(f"<style>{styles}</style>")
page = st.session_state.get("page")
if page != "results":
    st.title("Cerebellum Cost Simulator")
if page == "preview":
    render_test_preview(st.session_state.test_configuration)
elif page == "running":
    render_run(st.session_state.test_configuration)
elif page == "results":
    st.button("← Back to preview", on_click=return_to_preview)
    render_results(st.session_state.results, st.session_state.test_configuration["traffic_profile"])
elif page == "interrupted":
    st.warning("The test was interrupted. Some requests may already have been sent.")
    st.button("Return to preview", on_click=return_to_preview)
else:
    render_input_form()
