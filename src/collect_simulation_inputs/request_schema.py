import json

import streamlit as st
from jsonschema import Draft202012Validator, SchemaError


FIELD_TYPES = ("string", "integer", "number", "boolean", "object", "array", "null")
GRID_ROW_HEIGHT = 35


def shade_unfilled_rows(rows, cell_errors, card):
    # The editor draws cells on a canvas. Tint its transparent scroll surface
    # so the native grid lines, text, selection and add-row control stay visible.
    tint = "rgba(57, 67, 84, 0.06)"
    stops = [f"{tint} 0"]
    for index, row in enumerate(rows):
        if (row.get("name") or "").strip() and row.get("type") in FIELD_TYPES:
            start = (index + 1) * GRID_ROW_HEIGHT
            end = start + GRID_ROW_HEIGHT
            stops.extend([
                f"{tint} {start}px",
                f"transparent {start}px {end}px",
                f"{tint} {end}px",
            ])
    stops.append(f"{tint} 100%")
    layers = []
    for column, position in (("name", "left"), ("type", "right")):
        bands = ["transparent 0"]
        for index, field in cell_errors:
            if field == column:
                start = (index + 1) * GRID_ROW_HEIGHT
                end = start + GRID_ROW_HEIGHT
                bands.extend([f"transparent {start}px", f"rgba(205, 40, 50, .23) {start}px {end}px", f"transparent {end}px"])
        if len(bands) > 1:
            layers.append(f"linear-gradient(to bottom, {', '.join(bands)}) {position} top / 50% 100%")
    layers.append(f"linear-gradient(to bottom, {', '.join(stops)})")
    st.html(f"""<style>
            .st-key-{card} .dvn-scroller {{
                background: {', '.join(layers)};
                background-attachment: local;
                background-repeat: no-repeat;
                mask-image: linear-gradient(to bottom, transparent {GRID_ROW_HEIGHT}px,
                    black {GRID_ROW_HEIGHT}px);
            }}
        </style>""")


def schema_input(kind):
    output = kind == "output"
    title = "Output Schema" if output else "Request Schema"
    help_text = (
        "Define the JSON fields each model response must contain. Upload a JSON Schema to restrict allowed values."
        if output else "Define the fields and types of one synthetic input record for the endpoint."
    )
    st.subheader(title, help=help_text)
    mode = st.radio(f"{title} input method", ["Build manually", "Upload JSON"],
                    key=f"{kind}_mode", horizontal=True, label_visibility="collapsed")
    draft_key = f"{kind}_draft"
    rows_key = f"{kind}_rows"
    blank = [{"name": "", "type": None}]
    if mode == "Upload JSON":
        st.session_state[rows_key] = st.session_state.get(draft_key) or blank
        saved = st.session_state.get(f"{kind}_reviewed_upload")
        if saved is not None and st.checkbox(f"Use previously uploaded file: {saved.name}", key=f"{kind}_reuse", value=True):
            return saved
        return st.file_uploader(f"{title} file", key=f"{kind}_upload", type=["json"],
                                help="Upload a Draft 2020-12 JSON Schema for one object.")

    st.caption("Add one row per field. Each listed field is required.")
    example = "Classification" if output else "ticket_name"
    rows = st.data_editor(
        st.session_state.get(rows_key, blank),
        column_config={
            "name": st.column_config.TextColumn("Field name", help=f"For example, {example}"),
            "type": st.column_config.SelectboxColumn("Field type", options=FIELD_TYPES),
        },
        key=f"{kind}_editor", hide_index=True, num_rows="dynamic",
        row_height=GRID_ROW_HEIGHT,
    )
    errors = manual_cell_errors(rows) if st.session_state.get("validate_inputs") else {}
    shade_unfilled_rows(rows, errors, f"{kind}_card")
    for message in errors.values():
        st.caption(f":red[{message}]")
    if not any((row.get("name") or "").strip() for row in rows):
        st.caption(f"Example field: `{example}` (string)")
    st.session_state[draft_key] = rows
    return rows


def manual_cell_errors(rows):
    errors = {}
    seen = set()
    for index, row in enumerate(rows):
        name = (row.get("name") or "").strip()
        if not name:
            errors[index, "name"] = f"Row {index + 1}: enter a field name."
        elif name in seen:
            errors[index, "name"] = f"Row {index + 1}: use a unique field name."
        seen.add(name)
        if row.get("type") not in FIELD_TYPES:
            errors[index, "type"] = f"Row {index + 1}: select a field type."
    return errors


def schema_from_input(source):
    if source is None:
        raise ValueError("Choose a JSON Schema file to preview.")
    if not isinstance(source, list):
        try:
            return parse_request_schema(source.getvalue().decode("utf-8-sig"))
        except UnicodeDecodeError as error:
            raise ValueError("Save the JSON file as UTF-8 and upload it again.") from error
    if manual_cell_errors(source):
        raise ValueError("Complete the highlighted schema fields.")
    properties = {row["name"].strip(): {"type": row["type"]} for row in source}
    if not properties:
        raise ValueError("Add at least one field name and type.")
    return {"type": "object", "properties": properties, "required": list(properties)}


def parse_request_schema(text):
    try:
        schema = json.loads(text)
    except json.JSONDecodeError as error:
        raise ValueError(f"Enter valid JSON in the request schema. {error.msg} (line {error.lineno}).") from error
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise ValueError('Set the request schema root to {"type": "object", ...}.')
    if "$schema" in schema and schema["$schema"] != Draft202012Validator.META_SCHEMA["$id"]:
        raise ValueError("Use JSON Schema Draft 2020-12 for this record.")
    try:
        Draft202012Validator.check_schema(schema)
    except SchemaError as error:
        raise ValueError(f"Invalid request schema. {error.message}") from error
    return schema
