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

import logging
from typing import Any, List, Optional, Union

from openfeature.evaluation_context import EvaluationContext
from openfeature.exception import ErrorCode
from openfeature.flag_evaluation import FlagResolutionDetails, Reason
from openfeature.hook import Hook
from openfeature.provider import AbstractProvider, Metadata
from openfeature.track import TrackingEventDetails

from wingify_provider.constants import (
    LOG_FLAG_EVALUATION_ERROR,
    LOG_GET_FLAG_FAILED,
    LOG_TRACK_EVENT_FAILED,
    LOG_TRACK_SKIP_MISSING_USER_ID,
    LOG_TRACK_SKIP_NO_TRACK_EVENT,
    MSG_FLAG_EVALUATION_FAILED,
    MSG_INVALID_CLIENT,
    MSG_INVALID_FEATURE_KEY,
    MSG_INVALID_JSON_VARIABLE,
    MSG_MISSING_USER_ID,
    WINGIFY_PROVIDER_NAME,
)
from wingify_provider.utils.function_util import (
    build_track_event_properties,
    find_variable,
    has_user_id,
    is_valid_feature_key,
    read_variable_key,
    resolve_track_event_callable,
    to_json_value,
    to_sdk_context,
    to_track_sdk_context,
    with_flag_metadata,
)

logger = logging.getLogger(__name__)


def _log_flag_evaluation_error(
    flag_key: str,
    error_code: ErrorCode,
    error_message: str,
) -> None:
    """
    Logs evaluation failures returned via ``get*Details`` (``get*Value`` returns default only).

    :param flag_key: Feature / flag key that failed evaluation.
    :param error_code: OpenFeature error code describing the failure.
    :param error_message: Human-readable failure message.
    :return: ``None``.
    """
    logger.warning(
        LOG_FLAG_EVALUATION_ERROR,
        flag_key,
        error_code,
        error_message,
    )


class WingifyProvider(AbstractProvider):
    """OpenFeature provider backed by an initialized Wingify FME Python client."""

    def __init__(self, wingify_client: Any) -> None:
        """
        Wraps a Wingify client from ``wingify.init`` / ``vwo.init``.

        :param wingify_client: Client exposing ``get_flag`` (and optionally ``track_event``).
        :return: ``None``.
        """
        if wingify_client is None or not callable(getattr(wingify_client, "get_flag", None)):
            raise ValueError(MSG_INVALID_CLIENT)
        self._client = wingify_client

    def get_metadata(self) -> Metadata:
        """
        Returns OpenFeature provider metadata for discovery.

        :return: Provider metadata with the Wingify provider name.
        """
        return Metadata(name=WINGIFY_PROVIDER_NAME)

    def get_provider_hooks(self) -> List[Hook]:
        """
        Returns provider-registered OpenFeature hooks.

        :return: Empty list; this provider does not register hooks.
        """
        return []

    def get_client(self) -> Any:
        """
        Returns the underlying Wingify client instance.

        :return: The Wingify / VWO FME client passed to the constructor.
        """
        return self._client

    def track(
        self,
        tracking_event_name: str,
        evaluation_context: Optional[EvaluationContext] = None,
        tracking_event_details: Optional[TrackingEventDetails] = None,
    ) -> None:
        """
        Forwards OpenFeature ``track`` to Wingify ``track_event``.

        Python FME SDK signature:
        ``client.track_event(event_name, context, event_properties)``

        No-ops when the client has no track API or context has no valid string user id.

        :param tracking_event_name: Event name to send to Wingify.
        :param evaluation_context: OpenFeature context used to resolve user id.
        :param tracking_event_details: Optional OpenFeature event value / attributes.
        :return: ``None``.
        """
        track_event = resolve_track_event_callable(self._client)
        if track_event is None:
            logger.debug(LOG_TRACK_SKIP_NO_TRACK_EVENT, tracking_event_name)
            return

        context = to_track_sdk_context(evaluation_context)
        if not context:
            logger.warning(LOG_TRACK_SKIP_MISSING_USER_ID, tracking_event_name)
            return

        event_properties = build_track_event_properties(tracking_event_details)

        try:
            track_event(tracking_event_name, context, event_properties)
        except Exception:
            logger.exception(LOG_TRACK_EVENT_FAILED, tracking_event_name)

    def resolve_boolean_details(
        self,
        flag_key: str,
        default_value: bool,
        evaluation_context: Optional[EvaluationContext] = None,
    ) -> FlagResolutionDetails[bool]:
        """
        Resolves feature on/off or a boolean variable when context includes ``key``.

        Used by OpenFeature ``get_boolean_value`` / ``get_boolean_details``. Requires a
        non-empty string feature key and a user id (``targeting_key``, ``id``, or ``user.id``).

        :param flag_key: Feature / flag key to evaluate.
        :param default_value: Fallback boolean when evaluation cannot resolve a value.
        :param evaluation_context: OpenFeature context with user id and optional ``key``.
        :return: Boolean resolution details including reason and optional metadata.
        """
        failure = self._validate_evaluation_request(flag_key, evaluation_context)
        if failure is not None:
            return failure.details(default_value)

        flag, failure = self._evaluate_flag(flag_key, evaluation_context)
        if failure is not None:
            return failure.details(default_value)

        variable_key = read_variable_key(evaluation_context)
        if not variable_key:
            enabled = flag.is_enabled()
            return with_flag_metadata(
                flag,
                FlagResolutionDetails(
                    value=enabled,
                    reason=Reason.TARGETING_MATCH if enabled else Reason.DISABLED,
                ),
            )

        variable = find_variable(flag.get_variables(), ("boolean",), variable_key)
        if not variable or not isinstance(variable.get("value"), bool):
            return with_flag_metadata(
                flag,
                FlagResolutionDetails(value=default_value, reason=Reason.DEFAULT),
            )

        return with_flag_metadata(
            flag,
            FlagResolutionDetails(value=variable["value"], reason=Reason.TARGETING_MATCH),
        )

    def resolve_string_details(
        self,
        flag_key: str,
        default_value: str,
        evaluation_context: Optional[EvaluationContext] = None,
    ) -> FlagResolutionDetails[str]:
        """
        Resolves a string feature variable; requires context ``key``.

        Used by OpenFeature ``get_string_value`` / ``get_string_details``. Requires a
        non-empty string feature key and a user id (``targeting_key``, ``id``, or ``user.id``).

        :param flag_key: Feature / flag key to evaluate.
        :param default_value: Fallback string when the variable is missing or mismatched.
        :param evaluation_context: OpenFeature context with user id and variable ``key``.
        :return: String resolution details including reason and optional metadata.
        """
        return self._resolve_typed_variable(
            flag_key,
            default_value,
            evaluation_context,
            ("string",),
            "string",
        )

    def resolve_integer_details(
        self,
        flag_key: str,
        default_value: int,
        evaluation_context: Optional[EvaluationContext] = None,
    ) -> FlagResolutionDetails[int]:
        """
        Resolves an integer feature variable; requires context ``key``.

        Used by OpenFeature ``get_integer_value`` / ``get_integer_details``. Requires a
        non-empty string feature key and a user id (``targeting_key``, ``id``, or ``user.id``).

        :param flag_key: Feature / flag key to evaluate.
        :param default_value: Fallback integer when the variable is missing or mismatched.
        :param evaluation_context: OpenFeature context with user id and variable ``key``.
        :return: Integer resolution details including reason and optional metadata.
        """
        return self._resolve_typed_variable(
            flag_key,
            default_value,
            evaluation_context,
            ("integer",),
            "integer",
        )

    def resolve_float_details(
        self,
        flag_key: str,
        default_value: float,
        evaluation_context: Optional[EvaluationContext] = None,
    ) -> FlagResolutionDetails[float]:
        """
        Resolves a float/double feature variable; requires context ``key``.

        Used by OpenFeature ``get_float_value`` / ``get_float_details``. Requires a
        non-empty string feature key and a user id (``targeting_key``, ``id``, or ``user.id``).

        :param flag_key: Feature / flag key to evaluate.
        :param default_value: Fallback float when the variable is missing or mismatched.
        :param evaluation_context: OpenFeature context with user id and variable ``key``.
        :return: Float resolution details including reason and optional metadata.
        """
        return self._resolve_typed_variable(
            flag_key,
            default_value,
            evaluation_context,
            ("double", "float", "number"),
            "float",
        )

    def resolve_object_details(
        self,
        flag_key: str,
        default_value: Union[dict, list],
        evaluation_context: Optional[EvaluationContext] = None,
    ) -> FlagResolutionDetails[Union[dict, list]]:
        """
        Resolves a JSON variable when context includes ``key``.

        Without ``key``, returns every variable on the feature as a list of dicts.

        Used by OpenFeature ``get_object_value`` / ``get_object_details``. Requires a
        non-empty string feature key and a user id (``targeting_key``, ``id``, or ``user.id``).

        :param flag_key: Feature / flag key to evaluate.
        :param default_value: Fallback object when the variable is missing or invalid.
        :param evaluation_context: OpenFeature context with user id and optional ``key``.
        :return: Object resolution details including reason and optional metadata.
        """
        failure = self._validate_evaluation_request(flag_key, evaluation_context)
        if failure is not None:
            return failure.details(default_value)

        flag, failure = self._evaluate_flag(flag_key, evaluation_context)
        if failure is not None:
            return failure.details(default_value)

        variables = flag.get_variables()
        variable_key = read_variable_key(evaluation_context)

        if not variable_key:
            mapped = [
                {
                    "id": variable.get("id"),
                    "key": variable.get("key"),
                    "type": variable.get("type"),
                    "value": to_json_value(variable.get("value")),
                }
                for variable in variables
            ]
            return with_flag_metadata(
                flag,
                FlagResolutionDetails(value=mapped, reason=Reason.TARGETING_MATCH),
            )

        variable = find_variable(variables, ("json",), variable_key)
        if not variable or variable.get("value") is None:
            return with_flag_metadata(
                flag,
                FlagResolutionDetails(value=default_value, reason=Reason.DEFAULT),
            )

        raw_value = variable.get("value")
        json_value = to_json_value(raw_value)
        if json_value is None and raw_value is not None:
            json_error = MSG_INVALID_JSON_VARIABLE % (variable_key, flag_key)
            _log_flag_evaluation_error(flag_key, ErrorCode.TYPE_MISMATCH, json_error)
            return with_flag_metadata(
                flag,
                FlagResolutionDetails(
                    value=default_value,
                    reason=Reason.ERROR,
                    error_code=ErrorCode.TYPE_MISMATCH,
                    error_message=json_error,
                ),
            )

        return with_flag_metadata(
            flag,
            FlagResolutionDetails(value=json_value, reason=Reason.TARGETING_MATCH),
        )

    def _resolve_typed_variable(
        self,
        flag_key: str,
        default_value: Any,
        evaluation_context: Optional[EvaluationContext],
        variable_types: tuple[str, ...],
        kind: str,
    ) -> FlagResolutionDetails[Any]:
        """
        Shared path for typed variable reads (string, integer, float).

        :param flag_key: Feature / flag key to evaluate.
        :param default_value: Fallback value when the variable cannot be resolved.
        :param evaluation_context: OpenFeature context with user id and variable ``key``.
        :param variable_types: Allowed Wingify variable type names for this resolve path.
        :param kind: Coercion kind (``string``, ``integer``, or ``float``).
        :return: Typed resolution details including reason and optional metadata.
        """
        failure = self._validate_evaluation_request(flag_key, evaluation_context)
        if failure is not None:
            return failure.details(default_value)

        variable_key = read_variable_key(evaluation_context)
        if not variable_key:
            return FlagResolutionDetails(value=default_value, reason=Reason.DEFAULT)

        flag, failure = self._evaluate_flag(flag_key, evaluation_context)
        if failure is not None:
            return failure.details(default_value)

        variable = find_variable(flag.get_variables(), variable_types, variable_key)
        if not variable:
            return with_flag_metadata(
                flag,
                FlagResolutionDetails(value=default_value, reason=Reason.DEFAULT),
            )

        value = variable.get("value")
        resolved_value = self._coerce_variable_value(value, kind)
        if resolved_value is None:
            return with_flag_metadata(
                flag,
                FlagResolutionDetails(value=default_value, reason=Reason.DEFAULT),
            )

        return with_flag_metadata(
            flag,
            FlagResolutionDetails(value=resolved_value, reason=Reason.TARGETING_MATCH),
        )

    def _coerce_variable_value(self, value: Any, kind: str) -> Any:
        """
        Validates and coerces a Wingify variable value for OpenFeature typed reads.

        :param value: Raw variable value from Wingify.
        :param kind: Coercion kind (``string``, ``integer``, or ``float``).
        :return: Coerced value, or ``None`` when the value does not match ``kind``.
        """
        if kind == "string":
            return value if isinstance(value, str) else None
        if kind == "integer":
            return value if isinstance(value, int) and not isinstance(value, bool) else None
        if kind == "float":
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                return None
            return float(value)
        return None

    def _evaluate_flag(
        self,
        flag_key: str,
        evaluation_context: Optional[EvaluationContext],
    ) -> tuple[Optional[Any], Optional["_FlagEvalFailure"]]:
        """
        Loads a Wingify flag for evaluation.

        Call :meth:`_validate_evaluation_request` before invoking this helper.

        :param flag_key: Feature / flag key to load.
        :param evaluation_context: OpenFeature context mapped to Wingify SDK context.
        :return: ``(flag, None)`` on success, or ``(None, failure)`` when ``get_flag`` raises.
        """
        try:
            flag = self._client.get_flag(flag_key, to_sdk_context(evaluation_context))
            return flag, None
        except Exception as exc:
            logger.exception(LOG_GET_FLAG_FAILED, flag_key)
            return None, _FlagEvalFailure.error(flag_key, str(exc))

    def _validate_evaluation_request(
        self,
        flag_key: Any,
        evaluation_context: Optional[EvaluationContext],
    ) -> Optional["_FlagEvalFailure"]:
        """
        Validates inputs for OpenFeature get*Value / get*Details evaluation paths only.

        :param flag_key: Feature / flag key from the OpenFeature resolve call.
        :param evaluation_context: OpenFeature context that must include a user id.
        :return: Failure helper when validation fails; otherwise ``None``.
        """
        if not is_valid_feature_key(flag_key):
            return _FlagEvalFailure.invalid_feature_key(flag_key)
        if not has_user_id(evaluation_context):
            return _FlagEvalFailure.missing_targeting_key(flag_key)
        return None


class _FlagEvalFailure:
    """Small helper for consistent failure responses from ``_evaluate_flag``."""

    def __init__(self, flag_key: str, error_code: ErrorCode, message: str) -> None:
        """
        Stores failure details used to build OpenFeature error resolution results.

        :param flag_key: Feature / flag key associated with the failure.
        :param error_code: OpenFeature error code.
        :param message: Human-readable error message.
        :return: ``None``.
        """
        self._flag_key = flag_key
        self._error_code = error_code
        self._message = message

    @classmethod
    def missing_targeting_key(cls, flag_key: str) -> "_FlagEvalFailure":
        """
        Builds a failure for a missing OpenFeature / Wingify user id.

        :param flag_key: Feature / flag key associated with the failure.
        :return: Failure configured with ``ErrorCode.TARGETING_KEY_MISSING``.
        """
        return cls(
            flag_key,
            ErrorCode.TARGETING_KEY_MISSING,
            MSG_MISSING_USER_ID % flag_key,
        )

    @classmethod
    def invalid_feature_key(cls, flag_key: Any) -> "_FlagEvalFailure":
        """
        Builds a failure for an invalid feature / flag key.

        :param flag_key: Invalid feature key value from the caller.
        :return: Failure configured with ``ErrorCode.FLAG_NOT_FOUND``.
        """
        display = flag_key if isinstance(flag_key, str) else repr(flag_key)
        return cls(
            display if isinstance(display, str) else str(display),
            ErrorCode.FLAG_NOT_FOUND,
            MSG_INVALID_FEATURE_KEY,
        )

    @classmethod
    def error(cls, flag_key: str, detail: str) -> "_FlagEvalFailure":
        """
        Builds a general evaluation failure from an SDK / runtime exception.

        :param flag_key: Feature / flag key associated with the failure.
        :param detail: Exception or failure detail string.
        :return: Failure configured with ``ErrorCode.GENERAL``.
        """
        return cls(
            flag_key,
            ErrorCode.GENERAL,
            MSG_FLAG_EVALUATION_FAILED % (flag_key, detail),
        )

    def details(self, default_value: Any) -> FlagResolutionDetails[Any]:
        """
        Builds resolution details for the configured failure.

        :param default_value: Caller default returned on error paths.
        :return: OpenFeature resolution details with ``Reason.ERROR``.
        """
        _log_flag_evaluation_error(self._flag_key, self._error_code, self._message)
        return FlagResolutionDetails(
            value=default_value,
            reason=Reason.ERROR,
            error_code=self._error_code,
            error_message=self._message,
        )
