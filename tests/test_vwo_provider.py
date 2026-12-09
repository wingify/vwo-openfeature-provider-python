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

"""Smoke tests that VWOProvider correctly delegates to WingifyProvider."""

from __future__ import annotations

import warnings

import pytest
from openfeature.evaluation_context import EvaluationContext
from openfeature.flag_evaluation import Reason
from openfeature.track import TrackingEventDetails

from tests.helpers import MockClient, MockFlag
from vwo_provider import VWOProvider
from vwo_provider.constants import MSG_VWO_PROVIDER_DEPRECATED, VWO_PROVIDER_NAME


@pytest.fixture
def vwo_provider(mock_client: MockClient) -> VWOProvider:
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        return VWOProvider(mock_client)


class TestVWOProviderConstruction:
    def test_emits_deprecation_warning(self, mock_client: MockClient):
        with pytest.warns(DeprecationWarning, match=MSG_VWO_PROVIDER_DEPRECATED):
            VWOProvider(mock_client)

    def test_get_metadata_uses_vwo_name(self, vwo_provider: VWOProvider):
        assert vwo_provider.get_metadata().name == VWO_PROVIDER_NAME

    def test_get_client_returns_underlying_client(self, vwo_provider: VWOProvider, mock_client: MockClient):
        assert vwo_provider.get_client() is mock_client


class TestVWOProviderIntegrationWithWingify:
    """One passing path per client-facing API to verify wiring."""

    def test_resolve_boolean(self, vwo_provider: VWOProvider, mock_client: MockClient):
        mock_client._flag = MockFlag(enabled=True)
        ctx = EvaluationContext(targeting_key="u1")
        details = vwo_provider.resolve_boolean_details("f", False, ctx)
        assert details.value is True
        assert details.reason == Reason.TARGETING_MATCH

    def test_resolve_string(self, vwo_provider: VWOProvider, mock_client: MockClient):
        mock_client._flag = MockFlag(
            variables=[{"key": "msg", "type": "string", "value": "hello"}]
        )
        ctx = EvaluationContext(targeting_key="u1", attributes={"key": "msg"})
        details = vwo_provider.resolve_string_details("f", "", ctx)
        assert details.value == "hello"

    def test_resolve_integer(self, vwo_provider: VWOProvider, mock_client: MockClient):
        mock_client._flag = MockFlag(variables=[{"key": "n", "type": "integer", "value": 5}])
        ctx = EvaluationContext(targeting_key="u1", attributes={"key": "n"})
        details = vwo_provider.resolve_integer_details("f", 0, ctx)
        assert details.value == 5

    def test_resolve_float(self, vwo_provider: VWOProvider, mock_client: MockClient):
        mock_client._flag = MockFlag(variables=[{"key": "n", "type": "float", "value": 1.5}])
        ctx = EvaluationContext(targeting_key="u1", attributes={"key": "n"})
        details = vwo_provider.resolve_float_details("f", 0.0, ctx)
        assert details.value == 1.5

    def test_resolve_object(self, vwo_provider: VWOProvider, mock_client: MockClient):
        mock_client._flag = MockFlag(
            variables=[{"key": "cfg", "type": "json", "value": {"a": 1}}]
        )
        ctx = EvaluationContext(targeting_key="u1", attributes={"key": "cfg"})
        details = vwo_provider.resolve_object_details("f", {}, ctx)
        assert details.value == {"a": 1}

    def test_track(self, vwo_provider: VWOProvider, mock_client: MockClient):
        ctx = EvaluationContext(targeting_key="u1")
        vwo_provider.track("evt", ctx, TrackingEventDetails(value=1.0))
        assert len(mock_client.track_event_calls) == 1
        assert mock_client.track_event_calls[0][0] == "evt"

    def test_get_provider_hooks(self, vwo_provider: VWOProvider):
        assert vwo_provider.get_provider_hooks() == []