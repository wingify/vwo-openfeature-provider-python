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

"""Unit tests for wingify_provider.utils.function_util context mapping helpers."""

from __future__ import annotations

import pytest
from openfeature.evaluation_context import EvaluationContext

from wingify_provider.utils.function_util import (
    has_user_id,
    has_valid_targeting_key,
    is_valid_feature_key,
    to_sdk_context,
    to_track_sdk_context,
)


class TestEvaluationInputValidation:
    @pytest.mark.parametrize("key", ["flag", "a"])
    def test_valid_feature_key(self, key: str):
        assert is_valid_feature_key(key)

    @pytest.mark.parametrize("key", ["", None, 1, []])
    def test_invalid_feature_key(self, key):
        assert not is_valid_feature_key(key)

    def test_valid_targeting_key(self):
        assert has_valid_targeting_key(EvaluationContext(targeting_key="user-1"))

    @pytest.mark.parametrize(
        "ctx",
        [
            None,
            EvaluationContext(),
            EvaluationContext(targeting_key=""),
            EvaluationContext(targeting_key="   "),
            EvaluationContext(attributes={"targetingKey": "via-attr"}),
        ],
    )
    def test_invalid_targeting_key(self, ctx):
        assert not has_valid_targeting_key(ctx)


class TestUserIdentification:
    """User ID via targetingKey, id, or user.id."""

    def test_targeting_key(self):
        ctx = EvaluationContext(targeting_key="user-a")
        assert has_user_id(ctx)
        assert to_sdk_context(ctx)["id"] == "user-a"

    def test_id_attribute(self):
        ctx = EvaluationContext(attributes={"id": "user-b"})
        assert has_user_id(ctx)
        assert to_sdk_context(ctx)["id"] == "user-b"

    def test_targeting_key_attribute(self):
        ctx = EvaluationContext(attributes={"targetingKey": "user-c"})
        assert has_user_id(ctx)
        assert to_sdk_context(ctx)["id"] == "user-c"

    def test_nested_user_id(self):
        ctx = EvaluationContext(attributes={"user": {"id": "user-d", "plan": "pro"}})
        assert has_user_id(ctx)
        sdk = to_sdk_context(ctx)
        assert sdk["id"] == "user-d"
        assert sdk["custom_variables"]["plan"] == "pro"

    def test_missing_user_id(self):
        """User ID missing — no usable id in context."""
        assert not has_user_id(None)
        assert not has_user_id(EvaluationContext())
        assert not has_user_id(EvaluationContext(attributes={"key": "var"}))
        assert to_track_sdk_context(EvaluationContext()) == {}


class TestSdkContextFields:
    """Pre-segmentation and bucketing seed forwarded to the SDK."""

    def test_custom_variables_bags_do_not_nest(self):
        ctx = EvaluationContext(
            targeting_key="u1",
            attributes={
                "custom_variables": {"plan": "pro"},
                "customVariables": {"tier": "gold"},
            },
        )
        sdk = to_sdk_context(ctx)
        assert sdk["custom_variables"] == {"plan": "pro", "tier": "gold"}
        assert "custom_variables" not in sdk["custom_variables"]
        assert "customVariables" not in sdk["custom_variables"]

    def test_post_segmentation_variables_as_key_list(self):
        ctx = EvaluationContext(
            targeting_key="u1",
            attributes={"postSegmentationVariables": ["country"]},
        )
        sdk = to_sdk_context(ctx)
        assert sdk["post_segmentation_variables"] == ["country"]

    def test_post_segmentation_variables_dict_uses_keys(self):
        ctx = EvaluationContext(
            targeting_key="u1",
            attributes={"postSegmentationVariables": {"country": "IN"}},
        )
        sdk = to_sdk_context(ctx)
        assert sdk["post_segmentation_variables"] == ["country"]

    def test_bucketing_seed_coerced_to_string(self):
        ctx = EvaluationContext(
            targeting_key="u1",
            attributes={"bucketingSeed": 4242},
        )
        sdk = to_sdk_context(ctx)
        assert sdk["bucketingSeed"] == "4242"

    def test_same_bucketing_seed_maps_identically(self):
        """Two users with the same bucketingSeed map to the same SDK seed."""
        seed = "group-99"
        ctx_a = EvaluationContext(targeting_key="u1", attributes={"bucketingSeed": seed})
        ctx_b = EvaluationContext(targeting_key="u2", attributes={"bucketingSeed": seed})
        assert to_sdk_context(ctx_a)["bucketingSeed"] == seed
        assert to_sdk_context(ctx_b)["bucketingSeed"] == seed


class TestTrackSdkContext:
    def test_strips_whitespace_id_for_eval_and_track(self):
        ctx = EvaluationContext(targeting_key="  u1  ")
        assert to_sdk_context(ctx)["id"] == "u1"
        assert to_track_sdk_context(ctx)["id"] == "u1"

    def test_numeric_id_coerced_to_string(self):
        ctx = EvaluationContext(attributes={"id": 12345})
        track_ctx = to_track_sdk_context(ctx)
        assert track_ctx["id"] == "12345"