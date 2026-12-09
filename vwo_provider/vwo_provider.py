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

import warnings

from openfeature.provider import Metadata

from vwo_provider.constants import MSG_VWO_PROVIDER_DEPRECATED, VWO_PROVIDER_NAME
from wingify_provider import WingifyProvider


class VWOProvider(WingifyProvider):
    """
    Legacy VWO OpenFeature provider for existing integrations.

    New projects should use ``wingify_provider.WingifyProvider``.
    """

    def __init__(self, vwo_client):
        """
        Initializes the legacy provider and emits a deprecation warning.

        :param vwo_client: Initialized Wingify/VWO FME client with ``get_flag``.
        :return: ``None``.
        """
        warnings.warn(
            MSG_VWO_PROVIDER_DEPRECATED,
            DeprecationWarning,
            stacklevel=2,
        )
        super().__init__(vwo_client)

    def get_metadata(self) -> Metadata:
        """
        Returns legacy VWO provider metadata for existing integrations.

        :return: Provider metadata with the legacy VWO provider name.
        """
        return Metadata(name=VWO_PROVIDER_NAME)
