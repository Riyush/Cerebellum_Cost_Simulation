import os
from pathlib import Path

import streamlit as st

from src.simulate_test.sample_data import SampleGenerationError, generate_stress_sample


def server_api_key(name="OpenAI_API_KEY"):
    key = os.getenv(name)
    if key:
        return key
    try:
        key = st.secrets.get(name)
    except FileNotFoundError:
        key = None
    if key:
        return key
    env_file = Path(__file__).resolve().parents[2] / ".env"
    if not env_file.is_file():
        return None
    from dotenv import dotenv_values

    settings = dotenv_values(env_file, interpolate=False)
    return settings.get(name)


def render_sample(schema, workflow):
    with st.expander("Sample Stress-Case Request"):
        st.caption("This example illustrates a difficult input. The live test generates a fresh batch using your full workflow profile.")
        cached = st.session_state.get("stress_sample", {})
        same_inputs = cached.get("schema") == schema and cached.get("workflow") == workflow
        if same_inputs and "record" in cached:
            st.json(cached["record"])
            return
        if same_inputs and "error" in cached:
            if not st.button("Retry sample generation"):
                st.error(cached["error"])
                return
        result = {"schema": schema, "workflow": workflow}
        try:
            key = server_api_key()
            if not key:
                raise SampleGenerationError("Sample generation is unavailable. The app owner needs to configure the server API key.")
            with st.spinner("Generating and validating the request…"):
                result["record"] = generate_stress_sample(schema, workflow, key)
        except SampleGenerationError as error:
            result["error"] = str(error)
        st.session_state.stress_sample = result
        st.rerun()
