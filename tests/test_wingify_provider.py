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

import pytest
from openfeature.evaluation_context import EvaluationContext
from openfeature.exception import ErrorCode
from openfeature.flag_evaluation import Reason
from openfeature.track import TrackingEventDetails

from tests.helpers import CamelTrackOnlyClient, ClientWithoutTrack, MockClient, MockFlag
from wingify_provider import WingifyProvider
from wingify_provider.constants import (
    LOG_FLAG_EVALUATION_ERROR,
    MSG_INVALID_CLIENT,
    MSG_INVALID_FEATURE_KEY,
    WINGIFY_PROVIDER_NAME,
)


class TestWingifyProviderInit:
    def test_rejects_none_client(self):
        with pytest.raises(ValueError, match=MSG_INVALID_CLIENT):
            WingifyProvider(None)

    def test_rejects_client_without_get_flag(self):
        with pytest.raises(ValueError, match=MSG_INVALID_CLIENT):
            WingifyProvider(object())

    def test_accepts_valid_client(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        assert provider.get_client() is mock_client


class TestWingifyProviderMetadata:
    def test_get_metadata(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        assert provider.get_metadata().name == WINGIFY_PROVIDER_NAME

    def test_get_provider_hooks_empty(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        assert provider.get_provider_hooks() == []

    def test_get_client_returns_underlying_client(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        assert provider.get_client() is mock_client


class TestWingifyProviderTrack:
    def test_skips_when_client_has_no_track_api(self, user_context: EvaluationContext):
        client = ClientWithoutTrack()
        provider = WingifyProvider(client)
        provider.track("purchase", user_context)
        assert client.get_flag_calls == []

    def test_skips_when_context_has_no_user_id(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        provider.track("purchase", EvaluationContext())
        assert mock_client.track_event_calls == []

    def test_forwards_track_event_with_context_and_properties(
        self, mock_client: MockClient, user_context: EvaluationContext
    ):
        provider = WingifyProvider(mock_client)
        details = TrackingEventDetails(value=9.99, attributes={"sku": "abc", "ignored": {"x": 1}})
        provider.track("purchase", user_context, details)
        assert len(mock_client.track_event_calls) == 1
        event_name, context, props = mock_client.track_event_calls[0]
        assert event_name == "purchase"
        assert context["id"] == "user-123"
        assert props == {"sku": "abc", "value": 9.99}

    def test_uses_camel_case_track_method(self, user_context: EvaluationContext):
        client = CamelTrackOnlyClient()
        provider = WingifyProvider(client)
        provider.track("click", user_context)
        assert len(client.track_event_calls) == 1

    def test_swallows_track_exceptions(self, user_context: EvaluationContext):
        client = MockClient(track_raises=True)
        provider = WingifyProvider(client)
        provider.track("error_event", user_context)
        assert len(client.track_event_calls) == 1


class TestWingifyProviderResolveBoolean:
    def test_invalid_feature_key_returns_error(self, user_context: EvaluationContext, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("", False, user_context)
        assert details.value is False
        assert details.reason == Reason.ERROR
        assert details.error_code == ErrorCode.FLAG_NOT_FOUND
        assert mock_client.get_flag_calls == []

    def test_invalid_feature_key_logs_warning(
        self, user_context: EvaluationContext, mock_client: MockClient, caplog: pytest.LogCaptureFixture
    ):
        provider = WingifyProvider(mock_client)
        with caplog.at_level("WARNING", logger="wingify_provider.wingify_provider"):
            provider.resolve_boolean_details("", False, user_context)
        assert MSG_INVALID_FEATURE_KEY in caplog.text
        assert LOG_FLAG_EVALUATION_ERROR.split("%", 1)[0] in caplog.text

    def test_missing_user_returns_error(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("flag", False, EvaluationContext())
        assert details.value is False
        assert details.reason == Reason.ERROR
        assert details.error_code == ErrorCode.TARGETING_KEY_MISSING
        assert mock_client.get_flag_calls == []

    def test_get_flag_failure_returns_error(self, user_context: EvaluationContext):
        client = MockClient(get_flag_error=RuntimeError("network"))
        provider = WingifyProvider(client)
        details = provider.resolve_boolean_details("flag", False, user_context)
        assert details.value is False
        assert details.reason == Reason.ERROR
        assert details.error_code == ErrorCode.GENERAL

    def test_without_variable_key_uses_is_enabled(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(enabled=True)
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("flag", False, user_context)
        assert details.value is True
        assert details.reason == Reason.TARGETING_MATCH

    def test_disabled_feature_without_variable_key(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(enabled=False)
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("flag", True, user_context)
        assert details.value is False
        assert details.reason == Reason.DISABLED

    def test_with_boolean_variable_key(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(
            variables=[{"key": "on", "type": "boolean", "value": True}]
        )
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "on"})
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("flag", False, ctx)
        assert details.value is True
        assert details.reason == Reason.TARGETING_MATCH

    def test_wrong_variable_type_returns_default(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(
            variables=[{"key": "on", "type": "boolean", "value": "not-bool"}]
        )
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "on"})
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("flag", False, ctx)
        assert details.value is False
        assert details.reason == Reason.DEFAULT

    def test_attaches_flag_metadata(self, user_context: EvaluationContext, mock_client: MockClient):
        mock_client._flag = MockFlag(session_id=42, uuid="uuid-1")
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("flag", False, user_context)
        assert details.flag_metadata == {"sessionId": 42, "uuid": "uuid-1"}


class TestWingifyProviderResolveString:
    def test_without_variable_key_returns_default_without_get_flag(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        details = provider.resolve_string_details(
            "flag", "fallback", EvaluationContext(targeting_key="u1")
        )
        assert details.value == "fallback"
        assert details.reason == Reason.DEFAULT
        assert mock_client.get_flag_calls == []

    def test_resolves_string_variable(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(variables=[{"key": "color", "type": "string", "value": "red"}])
        provider = WingifyProvider(mock_client)
        details = provider.resolve_string_details("flag", "blue", variable_context)
        assert details.value == "red"
        assert details.reason == Reason.TARGETING_MATCH

    def test_missing_variable_returns_default(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(variables=[])
        provider = WingifyProvider(mock_client)
        details = provider.resolve_string_details("flag", "blue", variable_context)
        assert details.value == "blue"
        assert details.reason == Reason.DEFAULT


class TestWingifyProviderResolveInteger:
    def test_without_variable_key_missing_targeting_key_returns_error(
        self, mock_client: MockClient
    ):
        provider = WingifyProvider(mock_client)
        details = provider.resolve_integer_details("flag", 0, EvaluationContext())
        assert details.value == 0
        assert details.reason == Reason.ERROR
        assert details.error_code == ErrorCode.TARGETING_KEY_MISSING
        assert mock_client.get_flag_calls == []

    def test_resolves_integer_variable(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "count"})
        mock_client._flag = MockFlag(variables=[{"key": "count", "type": "integer", "value": 7}])
        provider = WingifyProvider(mock_client)
        details = provider.resolve_integer_details("flag", 0, ctx)
        assert details.value == 7
        assert details.reason == Reason.TARGETING_MATCH

    def test_bool_not_accepted_as_integer(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "count"})
        mock_client._flag = MockFlag(variables=[{"key": "count", "type": "integer", "value": True}])
        provider = WingifyProvider(mock_client)
        details = provider.resolve_integer_details("flag", 3, ctx)
        assert details.value == 3
        assert details.reason == Reason.DEFAULT


class TestWingifyProviderResolveFloat:
    def test_resolves_double_type(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "ratio"})
        mock_client._flag = MockFlag(
            variables=[{"key": "ratio", "type": "double", "value": 0.5}]
        )
        provider = WingifyProvider(mock_client)
        details = provider.resolve_float_details("flag", 0.0, ctx)
        assert details.value == 0.5

    def test_coerces_int_to_float(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "ratio"})
        mock_client._flag = MockFlag(variables=[{"key": "ratio", "type": "number", "value": 2}])
        provider = WingifyProvider(mock_client)
        details = provider.resolve_float_details("flag", 0.0, ctx)
        assert details.value == 2.0

    def test_bool_rejected_for_float(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "ratio"})
        mock_client._flag = MockFlag(
            variables=[{"key": "ratio", "type": "float", "value": True}]
        )
        provider = WingifyProvider(mock_client)
        details = provider.resolve_float_details("flag", 1.1, ctx)
        assert details.value == 1.1
        assert details.reason == Reason.DEFAULT


class TestWingifyProviderResolveObject:
    def test_missing_user_returns_error(self, mock_client: MockClient):
        provider = WingifyProvider(mock_client)
        details = provider.resolve_object_details("flag", {}, EvaluationContext())
        assert details.reason == Reason.ERROR
        assert details.error_code == ErrorCode.TARGETING_KEY_MISSING

    def test_without_variable_key_returns_all_variables_mapped(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(
            variables=[
                {"id": 1, "key": "a", "type": "json", "value": {"x": 1}},
                {"id": 2, "key": "b", "type": "string", "value": "s"},
            ]
        )
        provider = WingifyProvider(mock_client)
        details = provider.resolve_object_details("flag", [], user_context)
        assert details.reason == Reason.TARGETING_MATCH
        assert details.value == [
            {"id": 1, "key": "a", "type": "json", "value": {"x": 1}},
            {"id": 2, "key": "b", "type": "string", "value": "s"},
        ]

    def test_resolves_json_variable(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "config"})
        mock_client._flag = MockFlag(
            variables=[{"key": "config", "type": "json", "value": {"enabled": True}}]
        )
        provider = WingifyProvider(mock_client)
        details = provider.resolve_object_details("flag", {}, ctx)
        assert details.value == {"enabled": True}
        assert details.reason == Reason.TARGETING_MATCH

    def test_invalid_json_value_returns_type_mismatch(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "config"})

        def bad():
            return None

        mock_client._flag = MockFlag(
            variables=[{"key": "config", "type": "json", "value": bad}]
        )
        provider = WingifyProvider(mock_client)
        details = provider.resolve_object_details("flag", {"default": 1}, ctx)
        assert details.value == {"default": 1}
        assert details.reason == Reason.ERROR
        assert details.error_code == ErrorCode.TYPE_MISMATCH

    def test_missing_json_variable_returns_default(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="user-123", attributes={"key": "missing"})
        mock_client._flag = MockFlag(variables=[])
        provider = WingifyProvider(mock_client)
        default = {"k": "v"}
        details = provider.resolve_object_details("flag", default, ctx)
        assert details.value == default
        assert details.reason == Reason.DEFAULT


class TestWingifyProviderEvaluateFlagContext:
    def test_passes_sdk_context_to_get_flag(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        provider = WingifyProvider(mock_client)
        provider.resolve_boolean_details("my-flag", False, user_context)
        assert mock_client.get_flag_calls[0][0] == "my-flag"
        assert mock_client.get_flag_calls[0][1]["id"] == "user-123"


class TestCasesMdCoverage:
    """Maps expected provider scenarios to mocked SDK behaviour."""

    def test_case_01_user_not_set_returns_default_without_calling_sdk(
        self, mock_client: MockClient
    ):
        provider = WingifyProvider(mock_client)
        empty = EvaluationContext()

        assert provider.resolve_string_details("f", "def", empty).value == "def"
        assert provider.resolve_integer_details("f", 7, empty).value == 7
        assert provider.resolve_float_details("f", 1.5, empty).value == 1.5
        assert provider.resolve_boolean_details("f", True, empty).value is True
        assert mock_client.get_flag_calls == []

    def test_case_01_user_not_set_object_without_variable_key(
        self, mock_client: MockClient
    ):
        provider = WingifyProvider(mock_client)
        details = provider.resolve_object_details("f", {"d": 1}, EvaluationContext())
        assert details.value == {"d": 1}
        assert mock_client.get_flag_calls == []

    def test_case_02_boolean_off_without_variable_key(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(enabled=False)
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("f", True, user_context)
        assert details.value is False
        assert details.reason == Reason.DISABLED

    def test_case_02_boolean_variable_false(
        self, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(
            variables=[{"key": "on", "type": "boolean", "value": False}]
        )
        ctx = EvaluationContext(targeting_key="u1", attributes={"key": "on"})
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("f", True, ctx)
        assert details.value is False
        assert details.reason == Reason.TARGETING_MATCH

    def test_case_06_unknown_variable_key_returns_default(
        self, variable_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(variables=[])
        provider = WingifyProvider(mock_client)
        details = provider.resolve_string_details("f", "fallback", variable_context)
        assert details.value == "fallback"
        assert details.reason == Reason.DEFAULT

    def test_case_07_value_matches_sdk_flag_enabled(
        self, user_context: EvaluationContext, mock_client: MockClient
    ):
        mock_client._flag = MockFlag(enabled=True)
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("f", False, user_context)
        assert details.value == mock_client._flag.is_enabled()

    def test_case_08_failed_get_flag_returns_same_default_on_repeat(
        self, user_context: EvaluationContext
    ):
        client = MockClient(get_flag_error=RuntimeError("missing flag"))
        provider = WingifyProvider(client)
        first = provider.resolve_boolean_details("f", False, user_context)
        second = provider.resolve_boolean_details("f", False, user_context)
        assert first.value is False and second.value is False
        assert first.reason == Reason.ERROR and second.reason == Reason.ERROR
        assert len(client.get_flag_calls) == 2

    @pytest.mark.parametrize(
        "ctx,expected_id",
        [
            (EvaluationContext(targeting_key="target-user"), "target-user"),
            (EvaluationContext(attributes={"id": "id-attr-user"}), "id-attr-user"),
            (
                EvaluationContext(attributes={"user": {"id": "nested-user"}}),
                "nested-user",
            ),
        ],
    )
    def test_case_09_user_id_via_targeting_key_id_or_user_id(
        self,
        mock_client: MockClient,
        ctx: EvaluationContext,
        expected_id: str,
    ):
        """User ID via targetingKey, id, or user.id."""
        mock_client._flag = MockFlag(enabled=True)
        provider = WingifyProvider(mock_client)
        details = provider.resolve_boolean_details("f", False, ctx)
        assert details.value is True
        assert details.reason == Reason.TARGETING_MATCH
        assert mock_client.get_flag_calls[0][1]["id"] == expected_id

    def test_case_09_targeting_key_takes_precedence_over_id_attribute(
        self, mock_client: MockClient
    ):
        ctx = EvaluationContext(targeting_key="target-user", attributes={"id": "ignored"})
        mock_client._flag = MockFlag(enabled=True)
        provider = WingifyProvider(mock_client)
        provider.resolve_boolean_details("f", False, ctx)
        assert mock_client.get_flag_calls[0][1]["id"] == "target-user"

    def test_case_10_missing_user_skips_get_flag(
        self, mock_client: MockClient
    ):
        provider = WingifyProvider(mock_client)
        ctx = EvaluationContext(attributes={"key": "color"})
        provider.resolve_string_details("f", "x", ctx)
        assert mock_client.get_flag_calls == []

    def test_case_11_post_segmentation_in_get_flag_context(
        self, mock_client: MockClient
    ):
        ctx = EvaluationContext(
            targeting_key="u1",
            attributes={"postSegmentationVariables": ["tier"]},
        )
        provider = WingifyProvider(mock_client)
        provider.resolve_boolean_details("f", False, ctx)
        assert mock_client.get_flag_calls[0][1]["post_segmentation_variables"] == [
            "tier"
        ]

    def test_case_12_bucketing_seed_in_get_flag_context(self, mock_client: MockClient):
        ctx = EvaluationContext(
            targeting_key="u1", attributes={"bucketingSeed": "group-777"}
        )
        provider = WingifyProvider(mock_client)
        provider.resolve_boolean_details("f", False, ctx)
        assert mock_client.get_flag_calls[0][1]["bucketingSeed"] == "group-777"

    def test_case_14_get_flag_failure_returns_default(
        self, user_context: EvaluationContext
    ):
        """Network/SDK errors surface as ERROR reason with caller default."""
        client = MockClient(get_flag_error=OSError("network down"))
        provider = WingifyProvider(client)
        details = provider.resolve_boolean_details("f", True, user_context)
        assert details.value is True
        assert details.reason == Reason.ERROR

    def test_case_22_track_without_user_does_not_call_sdk(
        self, mock_client: MockClient
    ):
        provider = WingifyProvider(mock_client)
        provider.track("evt", EvaluationContext())
        assert mock_client.track_event_calls == []

    def test_case_25_invalid_client_error_message(self):
        with pytest.raises(ValueError, match=MSG_INVALID_CLIENT):
            WingifyProvider(object())

    @pytest.mark.parametrize(
        "resolver,default",
        [
            ("resolve_boolean_details", False),
            ("resolve_string_details", ""),
            ("resolve_integer_details", 0),
            ("resolve_float_details", 0.0),
        ],
    )
    def test_case_05_details_include_reason(
        self,
        mock_client: MockClient,
        resolver: str,
        default,
    ):
        """get*Details return value with a reason."""
        mock_client._flag = MockFlag(
            enabled=True,
            variables=[
                {"key": "v", "type": "string", "value": "ok"},
                {"key": "v", "type": "integer", "value": 1},
                {"key": "v", "type": "float", "value": 1.0},
            ],
        )
        provider = WingifyProvider(mock_client)
        ctx = EvaluationContext(targeting_key="u1")
        if resolver != "resolve_boolean_details":
            ctx = EvaluationContext(targeting_key="u1", attributes={"key": "v"})
        details = getattr(provider, resolver)("f", default, ctx)
        assert details.reason is not None
