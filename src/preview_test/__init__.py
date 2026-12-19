"""Review the test configuration and planned traffic before a run."""

import streamlit as st

from src.simulate_test.runner import MODEL, run_test, schedule_for
from src.simulate_test.sample_data import SampleGenerationError
from .sample import render_sample, server_api_key
from .progress import show_progress


def edit_inputs():
    st.session_state.update(st.session_state.edit_values)
    st.session_state.page = "inputs"


def render_test_preview(config):
    st.button("← Edit inputs", on_click=edit_inputs)
    st.header("Test Preview")
    st.write(config["workflow_profile"]["task"])
    traffic = config["traffic_profile"]
    schedule = schedule_for(traffic)
    requests = sum(row["Requests"] for row in schedule)
    seconds = sum(row["Duration (s)"] for row in schedule)
    st.write(f"The test schedules **{requests:,} inference requests** to Cerebellum over "
             f"**{seconds:,} seconds**, including the idle period. Results include response "
             "times, errors, JSON schema checks and reported token usage.")
    with st.container(key="preview_schedule"):
        st.table([
            {**row, "Requests/second": str(int(row["Requests/second"])),
             "Requests": str(int(row["Requests"]))}
            for row in schedule
        ])
    st.caption(f"OpenAI generates the batch before the clock starts. The first steady request follows the idle interval. Final responses may finish after the spike. Model: {MODEL}.")
    render_sample(config["request_schema"], config["workflow_profile"])
    with st.expander("Review Workflow Profile"):
        st.json(config["workflow_profile"])
    with st.expander("Expected JSON Output"):
        st.json(config["output_schema"])
    st.caption("Starting a live test incurs OpenAI generation and Cerebellum inference charges.")
    if st.button("Initiate test", type="primary"):
        st.session_state.page = "running"
        st.rerun()


def return_to_preview():
    st.session_state.page = "preview"


def render_run(config):
    st.header("Live Test")
    status = st.empty()
    # Avoid launching another paid run if the browser triggers a rerun.
    st.session_state.page = "interrupted"
    def update(phase, completed, total):
        show_progress(status, phase, completed, total)

    try:
        results = run_test(config, server_api_key(), server_api_key("CEREBELLUM_API_KEY"), update)
    except (ValueError, SampleGenerationError) as error:
        status.error(str(error))
        st.button("Return to preview", on_click=return_to_preview)
        return
    st.session_state.results = results
    st.session_state.page = "results"
    st.rerun()
