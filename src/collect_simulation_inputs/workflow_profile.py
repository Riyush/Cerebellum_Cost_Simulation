import streamlit as st


def workflow_profile_input():
    st.subheader(
        "Workflow Profile",
        help=(
            "Describe the task and the variations you want represented in the test data."
            
        ),
    )
    st.caption("Describe what your model does and what a batch of requests looks like in practice. "
            "Details like long messages, vague wording, typos, and missing information help the simulator "
            "generate examples that resemble the requests your model actually receives. The more detail the better.")
    return {
        "task": st.text_input("What should the model do?", key="task", placeholder="Classify support tickets by issue type").strip(),
        "expected_outputs": st.text_area(
            "What should the model return for each request?",
            key="expected_outputs",
            placeholder="One label per ticket: billing, account access, or technical. For an extraction task, list the fields the answer should contain.",
        ).strip(),
        "length_mix": st.text_area(
            "How long are the inputs, and how often does each length occur?",
            key="length_mix",
            placeholder="About 70% are one or two sentences, 25% are a paragraph, and 5% are long email threads.",
        ).strip(),
        "messy_inputs": st.text_area(
            "What messy inputs should the test include, and how often?",
            key="messy_inputs",
            placeholder="About 1 in 10 tickets has a vague title or a typo. A few include pasted replies. 1 in 10 have an incredibly frustrated tone. Enter “none” if inputs are always clean.",
        ).strip(),
    }
