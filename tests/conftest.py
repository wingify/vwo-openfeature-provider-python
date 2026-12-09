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

import pytest
from openfeature.evaluation_context import EvaluationContext

from tests.helpers import MockClient


@pytest.fixture
def user_context() -> EvaluationContext:
    """
    Provides an evaluation context with a targeting key.

    :return: Evaluation context for a fixed test user.
    """
    return EvaluationContext(targeting_key="user-123")


@pytest.fixture
def variable_context() -> EvaluationContext:
    """
    Provides an evaluation context with targeting key and variable key.

    :return: Evaluation context selecting the ``color`` variable.
    """
    return EvaluationContext(targeting_key="user-123", attributes={"key": "color"})


@pytest.fixture
def mock_client() -> MockClient:
    """
    Provides a fresh mock Wingify client for each test.

    :return: ``MockClient`` instance.
    """
    return MockClient()
