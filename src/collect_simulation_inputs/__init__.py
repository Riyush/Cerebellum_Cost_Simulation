"""Collect request schemas, workload profiles, and traffic settings."""

import streamlit as st

from .request_schema import schema_input, schema_from_input
from .traffic_profile import traffic_profile_input
from .workflow_profile import workflow_profile_input


def enable_validation():
    st.session_state.validate_inputs = True


def render_input_form():
    sources = {}
    feedback = {}
    for kind in ("request", "output"):
        with st.container(key=f"{kind}_card"):
            sources[kind] = schema_input(kind)
            feedback[kind] = st.empty()
    with st.form("simulation_details", border=False, enter_to_submit=False):
        with st.container(key="workflow_card"):
            workflow = workflow_profile_input()
        with st.container(key="traffic_card"):
            traffic = traffic_profile_input()
        st.caption("Preview test sends the request schema and workflow profile to OpenAI to generate one sample input.")
        submitted = st.form_submit_button("Preview test", type="primary", on_click=enable_validation)

    if not st.session_state.get("validate_inputs"):
        return

    invalid = [key for key, value in workflow.items() if not value]
    if traffic["idle_before_first_request_seconds"] is None:
        invalid.append("idle_before_first_request_seconds")
    for phase in ("steady", "spike"):
        invalid.extend(f"{phase}_{key}" for key, value in traffic[phase].items() if value is None)

    schemas = {}
    for kind, source in sources.items():
        try:
            schema = schema_from_input(source)
            if kind == "output" and isinstance(source, list):
                schema["additionalProperties"] = False
            schemas[f"{kind}_schema"] = schema
        except ValueError as error:
            invalid.append(f"{kind}_editor" if isinstance(source, list) else f"{kind}_upload")
            feedback[kind].error(str(error))

    if invalid:
        # Only internal widget keys are interpolated into selectors.
        rules = []
        for key in invalid:
            widget = f".st-key-{key}"
            rules.append(f"""
                {widget} :is([data-baseweb="input"], [data-baseweb="textarea"],
                    [data-testid="stTextInputRootElement"], [data-testid="stTextAreaRootElement"],
                    [data-testid="stNumberInputContainer"], [data-testid="stFileUploaderDropzone"]) {{
                    outline: 2px solid #c62e40;
                    outline-offset: -1px;
                }}
                {widget} [data-testid="stWidgetLabel"] p::after {{
                    content: " · Required";
                    color: #b52134;
                }}
            """)
        st.html("<style>" + "".join(rules) + "</style>")
        st.error("Check the highlighted fields, then preview again.")
    elif submitted:
        st.session_state.test_configuration = {
            **schemas, "workflow_profile": workflow, "traffic_profile": traffic,
        }
        st.session_state.edit_values = {
            **workflow, **{f"{kind}_mode": st.session_state[f"{kind}_mode"] for kind in sources},
            "idle_before_first_request_seconds": traffic["idle_before_first_request_seconds"],
            **{f"{phase}_{key}": value for phase in ("steady", "spike") for key, value in traffic[phase].items()},
        }
        for kind, source in sources.items():
            if isinstance(source, list):
                st.session_state[f"{kind}_rows"] = source
            else:
                st.session_state[f"{kind}_reviewed_upload"] = source
        st.session_state.page = "preview"
        st.rerun()
