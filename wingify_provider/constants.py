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

"""Shared constants for the Wingify OpenFeature provider."""

WINGIFY_PROVIDER_NAME = "wingify-openfeature-provider-python"

# OpenFeature evaluation context field that selects a feature variable.
VARIABLE_KEY_FIELD = "key"

# User identity fields accepted on the evaluation context.
TARGETING_KEY_FIELD = "targetingKey"
ID_FIELD = "id"
USER_FIELD = "user"
CUSTOM_ATTRIBUTES_FIELD = "customAttributes"
CUSTOM_VARIABLES_FIELD = "customVariables"

# Wingify Python SDK context keys copied onto the SDK context as-is.
WINGIFY_CONTEXT_FIELDS = (
    "user_agent",
    "userAgent",
    "ip_address",
    "ipAddress",
    "variation_targeting_variables",
    "variationTargetingVariables",
    "post_segmentation_variables",
    "postSegmentationVariables",
    "bucketing_seed",
    "bucketingSeed",
    "session_id",
    "sessionId",
    "platform_variables",
    "platformVariables",
    "is_dev_mode",
    "isDevMode",
    "_wingify",
    "_vwo",
    "uuid",
)

# Context fields rebuilt by the provider (not copied directly from attributes).
# Include snake_case bag aliases so they are merged, not nested into custom_variables.
RESERVED_CONTEXT_FIELDS = frozenset(
    {
        VARIABLE_KEY_FIELD,
        TARGETING_KEY_FIELD,
        ID_FIELD,
        USER_FIELD,
        CUSTOM_ATTRIBUTES_FIELD,
        CUSTOM_VARIABLES_FIELD,
        "custom_attributes",
        "custom_variables",
        *WINGIFY_CONTEXT_FIELDS,
    }
)

# ---------------------------------------------------------------------------
# Log / error message templates (``%``-style for ``logging`` and formatting).
# ---------------------------------------------------------------------------

LOG_FLAG_EVALUATION_ERROR = "Flag evaluation error for %s (%s): %s"
LOG_TRACK_SKIP_NO_TRACK_EVENT = "Skipping track %s: client has no track_event"
LOG_TRACK_SKIP_MISSING_USER_ID = (
    "Skipping track %s: context requires non-empty string id "
    "(targeting_key, id, or user.id)"
)
LOG_TRACK_EVENT_FAILED = "Wingify track_event failed for %s"
LOG_GET_FLAG_FAILED = "get_flag failed for %s"

MSG_INVALID_CLIENT = (
    "WingifyProvider requires an initialized Wingify client with get_flag()"
)
MSG_INVALID_FEATURE_KEY = "Feature key must be a non-empty string"
MSG_MISSING_USER_ID = (
    "Missing user id (targeting_key, id, or user.id) for flag %s"
)
MSG_FLAG_EVALUATION_FAILED = "Flag evaluation failed for %s: %s"
MSG_INVALID_JSON_VARIABLE = "Variable %s is not valid JSON for flag %s"