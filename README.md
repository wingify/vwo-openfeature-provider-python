# VWO OpenFeature Provider for Python

![PyPI version](https://badge.fury.io/py/vwo-openfeature-provider-python.svg)
![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)
![Python](https://img.shields.io/pypi/pyversions/vwo-openfeature-provider-python)

Official [OpenFeature](https://openfeature.dev/) provider that connects your Python application to [VWO Feature Management and Experimentation (FME)](https://vwo.com/). Use the vendor-neutral OpenFeature API for flags, targeting, and analytics while VWO handles evaluation and delivery.

---

## Table of contents

- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
- [Quick start](#quick-start)
- [Flag metadata](#flag-metadata)
- [Event tracking](#event-tracking)
- [Migrating from](#migrating-from-vwoprovider) `VWOProvider`
- [Changelog](#changelog)
- [Contributing](#contributing)
- [Code of conduct](#code-of-conduct)
- [License](#license)
- [Authors](#authors)

## Features

- **OpenFeature-native** — Implements the standard provider interface for boolean, string, integer, float, and object flags.
- **VWO FME integration** — Bridges OpenFeature `EvaluationContext` to the Wingify / VWO Python SDK (`get_flag`, optional `track_event`).
- **Rich evaluation details** — `get*Details` responses include resolution reason and VWO-specific `flag_metadata` when evaluation succeeds.
- **Analytics forwarding** — `client.track(...)` maps to VWO event tracking when the underlying client supports it.
- **Backward compatible** — Legacy `VWOProvider` remains available with a deprecation path to `WingifyProvider`.

## Requirements

| Dependency                                                   | Version / notes                                                        |
| ------------------------------------------------------------ | ---------------------------------------------------------------------- |
| Python                                                       | 3.10+                                                                  |
| [openfeature-sdk](https://pypi.org/project/openfeature-sdk/) | `== 0.10.0` (installed with this package)                              |
| VWO FME Python SDK                                           | Initialized client from `wingify.init` or `vwo.init` with `get_flag()` |

Install the VWO FME SDK separately per [VWO developer documentation](https://developers.vwo.com/) before running the examples below.

## Installation

We recommend a virtual environment ([virtualenv](https://virtualenv.pypa.io/), `venv`, or similar):

```bash
pip install vwo-openfeature-provider-python
```

## Quick start

1. Initialize the VWO FME client with your account credentials.
2. Register `WingifyProvider` with the global OpenFeature API.
3. Evaluate flags through an OpenFeature client.

```python
from openfeature import api
from openfeature.evaluation_context import EvaluationContext
from wingify import init
from wingify_provider import WingifyProvider

options = {
    "sdk_key": "32-alpha-numeric-sdk-key",  # SDK key from the VWO dashboard
    "account_id": "123456",                  # VWO account ID
}

wingify_client = init(options)
api.set_provider(WingifyProvider(wingify_client))

client = api.get_client()

ctx = EvaluationContext(
    targeting_key="user_id",
    attributes={"key": "string_variable"},
)

# Convenience API (returns default on error)
value = client.get_string_value("unique_feature_key", "", ctx)
print("STRING", value)

# Full resolution details (reason, variant, metadata)
details = client.get_string_details("unique_feature_key", "", ctx)
print("DETAILS", details.reason, details.flag_metadata)
```

**Evaluation context**

- User id — Prefer OpenFeature `targeting_key`. Also accepted: `attributes.id` or `attributes.user.id` (same as Wingify track context).
- `attributes` — Custom context passed to Wingify (for example, `key` to select a feature variable).

## Flag metadata

When Wingify successfully resolves a flag, `get*Details` includes `flag_metadata`:

| Key | Type | Description |
| --- | --- | --- |
| `sessionId` | `int` | Session identifier from `flag.get_session_id()` |
| `uuid` | `str` | Assignment UUID from `flag.get_uuid()` |

```python
details = client.get_boolean_details(
    "unique-feature-key",
    False,
    EvaluationContext(targeting_key="user-1"),
)
print(details.flag_metadata)
# {'sessionId': 1700000000, 'uuid': '...'}
```

If the user id is missing or `get_flag` fails, `flag_metadata` is omitted.

## Event tracking

`client.track(...)` forwards events to Wingify `track_event` when the client implements it. A user id is required via `targeting_key` or an `id` attribute in the evaluation context.

```python
from openfeature.track import TrackingEventDetails

client.track(
    "purchase",
    EvaluationContext(targeting_key="user-1", attributes={"plan": "gold"}),
    TrackingEventDetails(attributes={"currency": "INR"}),
)
```

## Migrating from `VWOProvider`

Existing integrations may still import the legacy alias:

```python
from vwo_provider import VWOProvider
```

`VWOProvider` is deprecated. Prefer:

```python
from wingify_provider import WingifyProvider
```

`VWOProvider` delegates to the same implementation; switching is primarily an import and naming change.

## Changelog

See [CHANGELOG.md](CHANGELOG.md) for release notes. This project follows [Keep a Changelog](https://keepachangelog.com/) and [Semantic Versioning](https://semver.org/).

## Contributing

Contributions are welcome. Please read [CONTRIBUTING.md](CONTRIBUTING.md) for workflow, testing expectations, and pull request guidelines.

- **Bug reports** — [Open an issue](https://github.com/wingify/vwo-openfeature-provider-python/issues)
- **Questions** — Use GitHub issues or contact [dev@wingify.com](mailto:dev@wingify.com)

## Code of conduct

This project follows the guidelines in [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md). Instances of unacceptable behavior may be reported to [dev@wingify.com](mailto:dev@wingify.com).

## License

Copyright © 2024 Wingify Software Pvt. Ltd.

Licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE) for additional attribution information.

## Authors

- [Abhishek Joshi](https://github.com/Abhi591)

Maintained by [VWO / Wingify](https://github.com/wingify). Package metadata and support contact: [dev@wingify.com](mailto:dev@wingify.com).