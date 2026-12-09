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

from typing import Any, Dict, List, Optional, Sequence, Tuple


class MockFlag:
    """Minimal stand-in for a Wingify ``get_flag`` result."""

    def __init__(
        self,
        *,
        enabled: bool = True,
        variables: Optional[Sequence[Dict[str, Any]]] = None,
        session_id: Optional[int] = None,
        uuid: Optional[str] = None,
    ) -> None:
        """
        Creates a mock flag result used by unit tests.

        :param enabled: Value returned by ``is_enabled``.
        :param variables: Variable dictionaries returned by ``get_variables``.
        :param session_id: Optional session id returned by ``get_session_id``.
        :param uuid: Optional assignment uuid returned by ``get_uuid``.
        :return: ``None``.
        """
        self._enabled = enabled
        self._variables = list(variables or [])
        self._session_id = session_id
        self._uuid = uuid

    def is_enabled(self) -> bool:
        """
        Returns whether the mock feature is enabled.

        :return: Configured enabled flag.
        """
        return self._enabled

    def get_variables(self) -> List[Dict[str, Any]]:
        """
        Returns the mock feature variables.

        :return: List of variable dictionaries.
        """
        return self._variables

    def get_session_id(self) -> Optional[int]:
        """
        Returns the mock session id for flag metadata tests.

        :return: Session id integer, or ``None``.
        """
        return self._session_id

    def get_uuid(self) -> Optional[str]:
        """
        Returns the mock assignment uuid for flag metadata tests.

        :return: UUID string, or ``None``.
        """
        return self._uuid


class MockClient:
    """Records ``get_flag`` / ``track_event`` calls for assertions."""

    def __init__(
        self,
        flag: Optional[MockFlag] = None,
        *,
        get_flag_error: Optional[Exception] = None,
        track_raises: bool = False,
    ) -> None:
        """
        Creates a mock Wingify client for provider unit tests.

        :param flag: Flag object returned by ``get_flag`` when no error is configured.
        :param get_flag_error: Exception raised by ``get_flag`` when set.
        :param track_raises: When ``True``, track methods raise ``RuntimeError``.
        :return: ``None``.
        """
        self._flag = flag if flag is not None else MockFlag()
        self._get_flag_error = get_flag_error
        self._track_raises = track_raises
        self.get_flag_calls: List[Tuple[str, dict]] = []
        self.track_event_calls: List[Tuple[str, dict, dict]] = []

    def get_flag(self, flag_key: str, context: dict) -> MockFlag:
        """
        Records a ``get_flag`` call and returns the configured mock flag.

        :param flag_key: Feature key requested by the provider.
        :param context: Wingify SDK context dictionary.
        :return: Configured ``MockFlag`` instance.
        """
        self.get_flag_calls.append((flag_key, context))
        if self._get_flag_error is not None:
            raise self._get_flag_error
        return self._flag

    def track_event(self, event_name: str, context: dict, event_properties: dict) -> None:
        """
        Records a Python-style ``track_event`` call.

        :param event_name: Event name passed by the provider.
        :param context: Wingify track context dictionary.
        :param event_properties: Event property dictionary.
        :return: ``None``.
        """
        self.track_event_calls.append((event_name, context, event_properties))
        if self._track_raises:
            raise RuntimeError("track_event failed")

    def trackEvent(self, event_name: str, context: dict, event_properties: dict) -> None:
        """
        Records a Node-style ``trackEvent`` call.

        :param event_name: Event name passed by the provider.
        :param context: Wingify track context dictionary.
        :param event_properties: Event property dictionary.
        :return: ``None``.
        """
        self.track_event_calls.append((event_name, context, event_properties))
        if self._track_raises:
            raise RuntimeError("track_event failed")


class ClientWithoutTrack:
    """Client with ``get_flag`` only (no ``track_event`` / ``trackEvent``)."""

    def __init__(self, flag: Optional[MockFlag] = None) -> None:
        """
        Creates a client that supports ``get_flag`` but no track API.

        :param flag: Optional mock flag forwarded to the inner client.
        :return: ``None``.
        """
        self._inner = MockClient(flag)
        self.get_flag = self._inner.get_flag
        self.get_flag_calls = self._inner.get_flag_calls


class CamelTrackOnlyClient:
    """Client that exposes only the Node-style ``trackEvent`` method."""

    def __init__(self, flag: Optional[MockFlag] = None) -> None:
        """
        Creates a client that exposes ``trackEvent`` instead of ``track_event``.

        :param flag: Optional mock flag forwarded to the inner client.
        :return: ``None``.
        """
        self._inner = MockClient(flag)
        self.get_flag = self._inner.get_flag
        self.track_event_calls = self._inner.track_event_calls

    def trackEvent(self, event_name: str, context: dict, event_properties: dict) -> None:
        """
        Forwards to the inner mock client's ``trackEvent`` implementation.

        :param event_name: Event name passed by the provider.
        :param context: Wingify track context dictionary.
        :param event_properties: Event property dictionary.
        :return: ``None``.
        """
        self._inner.trackEvent(event_name, context, event_properties)
