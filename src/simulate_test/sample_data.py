import json
import logging
import re

import requests
from jsonschema import Draft202012Validator, ValidationError
from referencing import Registry
from referencing.exceptions import Unresolvable


class SampleGenerationError(Exception):
    """A sample could not be generated or validated."""


def provider_error(response, api_key):
    try:
        body = response.json()
    except ValueError:
        body = {}
    detail = body.get("error") if isinstance(body, dict) else None
    if not isinstance(detail, dict):
        detail = {}
    message = str(detail.get("message") or "The server returned no error message.")
    fields = {
        key: detail[key] for key in ("type", "code", "param") if detail.get(key)
    }
    if request_id := response.headers.get("x-request-id"):
        fields["request_id"] = request_id
    context = " ".join(f"{key}={value}" for key, value in fields.items())
    # Authentication errors can echo a complete or partially masked credential.
    def redact(text):
        return re.sub(r"sk-[\w.*-]+", "[redacted]", text.replace(api_key, "[redacted]"))

    context = redact(context)
    logging.getLogger(__name__).warning("OpenAI sample generation HTTP %s %s", response.status_code, context)
    return f"OpenAI returned HTTP {response.status_code}. {redact(message)} {context}".strip()


def generate_stress_sample(schema, workflow, api_key):
    instructions = (
        "Create one fictional input record for the workload in the supplied JSON. "
        "Follow its JSON Schema and use its task and expected outputs to understand "
        "the use case. Return only the input record as a JSON object. Do not answer "
        "the task or add an explanation. Choose a plausible difficult case from "
        "the described length mix and messy inputs. Combine variations only when "
        "they realistically occur together. If the profile says inputs are clean, "
        "keep them clean. Preserve required fields and their types."
    )
    sample = generate_json(schema, workflow, api_key, instructions)
    validate_record(schema, sample)
    return sample


def generate_json(schema, workflow, api_key, instructions):
    try:
        response = requests.post(
            "https://api.openai.com/v1/responses",
            headers={"Authorization": f"Bearer {api_key}"},
            json={
                "model": "gpt-4.1-mini",
                "instructions": instructions,
                "input": "Generate one JSON object for this workload.\n" + json.dumps(
                    {"request_schema": schema, "workflow_profile": workflow}
                ),
                "text": {"format": {"type": "json_object"}},
                "max_output_tokens": 4096,
                "store": False,
            },
            timeout=(5, 60),
        )
        response.raise_for_status()
    except requests.HTTPError as error:
        raise SampleGenerationError(provider_error(error.response, api_key)) from error
    except requests.RequestException as error:
        raise SampleGenerationError("Could not reach OpenAI. Try generating the sample again.") from error

    try:
        body = response.json()
    except requests.exceptions.JSONDecodeError as error:
        raise SampleGenerationError("OpenAI returned an unreadable response. Try again.") from error
    if body.get("status") != "completed":
        raise SampleGenerationError("Generation ended before the sample was complete. Try again or adjust the length mix.")
    text = "".join(
        part["text"] for item in body.get("output", []) if item.get("type") == "message"
        for part in item.get("content", []) if part.get("type") == "output_text"
    )
    try:
        return json.loads(text)
    except json.JSONDecodeError as error:
        raise SampleGenerationError("The generator did not return a complete JSON record. Try again.") from error


def validate_record(schema, sample):
    try:
        Draft202012Validator(schema, registry=Registry()).validate(sample)
    except ValidationError as error:
        raise SampleGenerationError(f"The sample failed schema validation at {error.json_path} ({error.validator}). Generate another sample.") from error
    except Unresolvable as error:
        raise SampleGenerationError("A schema reference could not be resolved. Include its definition in the uploaded schema.") from error


def generate_dataset(config, count, api_key, progress):
    schema = config["request_schema"]
    records = []
    batch_size = 10
    failures = 0
    while len(records) < count:
        size = min(batch_size, count - len(records))
        instructions = (
            f'Generate exactly {size} distinct fictional input records in a JSON object '
            'with one key "records" containing an array. Each item must match request_schema. '
            f'Start record IDs at {len(records) + 1}. Vary content across batches. '
            'Follow the workflow length and messy-input distributions across the batch. '
            'Include ordinary examples in proportion. Never include answers or explanations.'
        )
        try:
            batch = generate_json(schema, config["workflow_profile"], api_key, instructions)
            items = batch.get("records") if isinstance(batch, dict) else None
            if not isinstance(items, list) or len(items) != size:
                raise SampleGenerationError("Unexpected number of generated records.")
            for item in items:
                validate_record(schema, item)
        except SampleGenerationError as error:
            if failures >= 2 or str(error).startswith("OpenAI returned HTTP"):
                raise
            failures += 1
            batch_size = max(1, size // 2)
            continue
        records.extend(items)
        progress("Preparing inputs", len(records), count)
    return records
