# Copyright 2024 Wingify Software Pvt. Ltd.
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#    http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

from __future__ import annotations

from typing import Any, Dict, Mapping, Optional, Sequence, Union

from openfeature.evaluation_context import EvaluationContext
from openfeature.flag_evaluation import FlagMetadata, FlagResolutionDetails
from openfeature.track import TrackingEventDetails

from wingify_provider.constants import (
    CUSTOM_ATTRIBUTES_FIELD,
    CUSTOM_VARIABLES_FIELD,
    ID_FIELD,
    RESERVED_CONTEXT_FIELDS,
    TARGETING_KEY_FIELD,
    USER_FIELD,
    VARIABLE_KEY_FIELD,
    WINGIFY_CONTEXT_FIELDS,
)

JsonValue = Union[bool, int, float, str, None, Sequence["JsonValue"], Dict[str, "JsonValue"]]


def is_valid_feature_key(feature_key: Any) -> bool:
    """
    Returns True when the feature / flag key is a non-empty string.

    :param feature_key: Candidate feature key from an OpenFeature resolve call.
    :return: ``True`` when ``feature_key`` is a non-empty ``str``; otherwise ``False``.
    """
    return isinstance(feature_key, str) and feature_key != ""


def has_valid_targeting_key(evaluation_context: Optional[EvaluationContext]) -> bool:
    """
    Returns True when OpenFeature context ``targeting_key`` is a non-empty string.

    :param evaluation_context: OpenFeature evaluation context, or ``None``.
    :return: ``True`` when ``targeting_key`` is a non-empty stripped string.
    """
    if evaluation_context is None:
        return False
    targeting_key = evaluation_context.targeting_key
    if not isinstance(targeting_key, str):
        return False
    return bool(targeting_key.strip())


def read_variable_key(evaluation_context: Optional[EvaluationContext]) -> Optional[str]:
    """
    Reads the feature variable name from OpenFeature context (``key``).

    When missing, boolean evaluation uses feature on/off instead of a variable.

    :param evaluation_context: OpenFeature evaluation context, or ``None``.
    :return: Non-empty variable key string, or ``None`` when absent.
    """
    if evaluation_context is None:
        return None
    key = evaluation_context.attributes.get(VARIABLE_KEY_FIELD)
    return key if isinstance(key, str) and key else None


def has_user_id(evaluation_context: Optional[EvaluationContext]) -> bool:
    """
    Returns True when the context maps to a usable Wingify user id.

    :param evaluation_context: OpenFeature evaluation context, or ``None``.
    :return: ``True`` when a non-empty user id can be resolved from the context.
    """
    user_id = _read_user_id(evaluation_context)
    return bool(user_id)


def convert_to_vwo_context(evaluation_context: Optional[EvaluationContext]) -> dict:
    """
    Converts an OpenFeature EvaluationContext to a Wingify SDK context dict.

    Deprecated alias of :func:`to_sdk_context` for existing integrations.

    :param evaluation_context: OpenFeature evaluation context, or ``None``.
    :return: Wingify SDK context dictionary.
    """
    return to_sdk_context(evaluation_context)


def to_sdk_context(evaluation_context: Optional[EvaluationContext]) -> dict:
    """
    Builds the context dict Wingify ``get_flag`` and ``track_event`` expect.

    User id is taken from ``targeting_key``, ``id``, or nested ``user.id``.
    ``custom_variables`` is merged from nested ``user`` fields, explicit
    ``custom_variables`` / ``custom_attributes``, then leftover top-level fields.

    :param evaluation_context: OpenFeature evaluation context, or ``None``.
    :return: Wingify SDK context dictionary (empty when context is ``None``).
    """
    if evaluation_context is None:
        return {}

    source = _context_as_dict(evaluation_context)
    sdk_context: Dict[str, Any] = {}

    user_id = _read_user_id(evaluation_context)
    if user_id:
        sdk_context["id"] = user_id

    for field in WINGIFY_CONTEXT_FIELDS:
        if field in (CUSTOM_VARIABLES_FIELD, "custom_variables"):
            continue
        if field in source:
            _set_wingify_field(sdk_context, field, source[field])

    custom_variables: Dict[str, Any] = {}
    user = source.get(USER_FIELD)
    if isinstance(user, dict):
        for field, value in user.items():
            if field != ID_FIELD:
                custom_variables[field] = value

    for bag_field in (CUSTOM_VARIABLES_FIELD, "custom_variables", CUSTOM_ATTRIBUTES_FIELD, "custom_attributes"):
        bag = source.get(bag_field)
        if isinstance(bag, dict):
            custom_variables.update(bag)

    for field, value in source.items():
        if field in RESERVED_CONTEXT_FIELDS:
            continue
        custom_variables[field] = value

    if custom_variables:
        sdk_context["custom_variables"] = custom_variables

    return sdk_context


def to_track_sdk_context(evaluation_context: Optional[EvaluationContext]) -> Dict[str, Any]:
    """
    Builds Wingify track context per ``vwo-fme-python-sdk``.

    The SDK validates that ``context`` is a dict with ``id`` set to a non-empty ``str``.

    :param evaluation_context: OpenFeature evaluation context, or ``None``.
    :return: Track context with a non-empty string ``id``, or ``{}`` when invalid.
    """
    sdk_context = to_sdk_context(evaluation_context)
    user_id = sdk_context.get("id")
    if not isinstance(user_id, str):
        return {}
    user_id = user_id.strip()
    if not user_id:
        return {}
    sdk_context["id"] = user_id
    return sdk_context


def resolve_track_event_callable(client: Any):
    """
    Returns the Wingify client track method.

    Python FME SDK exposes ``track_event`` (Node SDK uses ``trackEvent``).

    :param client: Wingify / VWO FME client instance.
    :return: Bound ``track_event`` / ``trackEvent`` callable, or ``None`` when absent.
    """
    track_event = getattr(client, "track_event", None)
    if callable(track_event):
        return track_event
    track_event_camel = getattr(client, "trackEvent", None)
    if callable(track_event_camel):
        return track_event_camel
    return None


def build_track_event_properties(
    tracking_event_details: Optional[TrackingEventDetails],
) -> Dict[str, Any]:
    """
    Builds ``event_properties`` for ``WingifyClient.track_event``.

    Wingify event properties should be scalar values (bool, int, float, str).

    :param tracking_event_details: OpenFeature tracking event details, or ``None``.
    :return: Scalar event property dictionary suitable for ``track_event``.
    """
    properties: Dict[str, Any] = {}
    if tracking_event_details is None:
        return properties

    for key, value in tracking_event_details.attributes.items():
        if isinstance(value, (bool, int, float, str)):
            properties[key] = value

    if tracking_event_details.value is not None:
        properties["value"] = tracking_event_details.value

    return properties


def build_flag_metadata(flag: Any) -> FlagMetadata:
    """
    Builds OpenFeature ``flag_metadata`` from a Wingify ``get_flag`` result.

    Includes ``sessionId`` and ``uuid`` when the SDK exposes them on the flag.

    :param flag: Wingify flag object returned by ``get_flag``.
    :return: OpenFeature flag metadata mapping (may be empty).
    """
    metadata: Dict[str, bool | int | float | str] = {}

    if callable(getattr(flag, "get_session_id", None)):
        session_id = flag.get_session_id()
        if isinstance(session_id, int):
            metadata["sessionId"] = session_id

    if callable(getattr(flag, "get_uuid", None)):
        uuid = flag.get_uuid()
        if isinstance(uuid, str) and uuid:
            metadata["uuid"] = uuid

    return metadata


def with_flag_metadata(flag: Any, details: FlagResolutionDetails) -> FlagResolutionDetails:
    """
    Attaches ``flag_metadata`` to resolution details when Wingify exposed session/uuid.

    :param flag: Wingify flag object returned by ``get_flag``.
    :param details: OpenFeature resolution details to enrich.
    :return: Resolution details with ``flag_metadata`` when available; otherwise ``details``.
    """
    flag_metadata = build_flag_metadata(flag)
    if not flag_metadata:
        return details
    return FlagResolutionDetails(
        value=details.value,
        error_code=details.error_code,
        error_message=details.error_message,
        reason=details.reason,
        variant=details.variant,
        flag_metadata=flag_metadata,
    )


def find_variable(
    variables: Sequence[Mapping[str, Any]],
    types: Sequence[str],
    variable_key: str,
) -> Optional[Mapping[str, Any]]:
    """
    Finds one variable by key, optionally matching allowed type names.

    :param variables: Variable dictionaries from ``flag.get_variables()``.
    :param types: Allowed Wingify variable type names (for example ``string``).
    :param variable_key: Variable key to match.
    :return: Matching variable mapping, or ``None`` when not found.
    """
    allowed = {normalize_variable_type(t) for t in types}
    for variable in variables:
        if variable.get("key") != variable_key:
            continue
        var_type = normalize_variable_type(variable.get("type"))
        if not var_type or var_type in allowed:
            return variable
    return None


def normalize_variable_type(variable_type: Any) -> str:
    """
    Normalizes Wingify variable type strings for comparison.

    :param variable_type: Raw variable type from the SDK.
    :return: Lowercased stripped type string (empty when type is missing).
    """
    return str(variable_type or "").strip().lower()


def to_json_value(value: Any) -> JsonValue:
    """
    Converts a Wingify value into JSON suitable for OpenFeature object resolution.

    Unsupported values (for example callables) become ``None``.

    :param value: Raw Wingify variable value.
    :return: JSON-compatible value, or ``None`` when unsupported.
    """
    if value is None or isinstance(value, (str, bool, int, float)):
        return value
    if isinstance(value, list):
        return [to_json_value(item) for item in value]
    if isinstance(value, dict):
        return {str(key): to_json_value(item) for key, item in value.items()}
    return None


def _normalize_user_id(value: Any) -> Optional[str]:
    """
    Returns a non-empty stripped string user id, or None.

    :param value: Raw user id candidate from OpenFeature context.
    :return: Non-empty stripped string id, or ``None``.
    """
    if value is None or value == "":
        return None
    user_id = str(value).strip()
    return user_id or None


def _read_user_id(evaluation_context: Optional[EvaluationContext]) -> Optional[str]:
    """
    Resolves user id from OpenFeature context.

    Acceptance order: ``targeting_key``, ``id``, then ``user.id``.

    :param evaluation_context: OpenFeature evaluation context, or ``None``.
    :return: Non-empty stripped user id string, or ``None`` when missing.
    """
    if evaluation_context is None:
        return None

    user_id = _normalize_user_id(evaluation_context.targeting_key)
    if user_id:
        return user_id

    source = _context_as_dict(evaluation_context)
    for key in (ID_FIELD, TARGETING_KEY_FIELD):
        user_id = _normalize_user_id(source.get(key))
        if user_id:
            return user_id

    user = source.get(USER_FIELD)
    if isinstance(user, dict):
        user_id = _normalize_user_id(user.get(ID_FIELD))
        if user_id:
            return user_id

    return _normalize_user_id(source.get("id"))


def _context_as_dict(evaluation_context: EvaluationContext) -> Dict[str, Any]:
    """
    Flattens OpenFeature context into a single attribute bag for mapping.

    :param evaluation_context: OpenFeature evaluation context.
    :return: Attribute dictionary including targeting key aliases when present.
    """
    result: Dict[str, Any] = dict(evaluation_context.attributes)
    if evaluation_context.targeting_key:
        result.setdefault(TARGETING_KEY_FIELD, evaluation_context.targeting_key)
        result.setdefault(ID_FIELD, evaluation_context.targeting_key)
    return result


def _set_wingify_field(sdk_context: Dict[str, Any], field: str, value: Any) -> None:
    """
    Maps OpenFeature attribute names onto Wingify Python SDK context keys.

    :param sdk_context: Mutable Wingify SDK context being built.
    :param field: OpenFeature / source attribute name.
    :param value: Attribute value to assign.
    :return: ``None``.
    """
    if field in ("bucketingSeed", "bucketing_seed"):
        # FME expects a string seed; coerce so identical seeds stay identical.
        if value is None:
            return
        sdk_context["bucketingSeed"] = value if isinstance(value, str) else str(value)
        return

    if field in ("postSegmentationVariables", "post_segmentation_variables"):
        # FME expects a list of attribute keys (not a value map).
        if isinstance(value, Mapping):
            value = list(value.keys())
        elif isinstance(value, Sequence) and not isinstance(value, (str, bytes)):
            value = list(value)
        sdk_context["post_segmentation_variables"] = value
        return

    snake_aliases = {
        "userAgent": "user_agent",
        "ipAddress": "ip_address",
        "variationTargetingVariables": "variation_targeting_variables",
        "sessionId": "session_id",
        "platformVariables": "platform_variables",
        "isDevMode": "is_dev_mode",
    }
    sdk_context[snake_aliases.get(field, field)] = value
