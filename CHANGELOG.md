# Changelog
All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

[1.2.0] - 2026-11-25

### Added
- `WingifyProvider` as the recommended OpenFeature provider (`wingify_provider` package).
- `flag_metadata` on successful evaluations (session ID and UUID from Wingify flag results).
- Provider `get_metadata()` for OpenFeature provider discovery.
- Pytest-based unit test suite, shared test helpers, and `pytest.ini` configuration.
- `requirements-dev.txt` for local development and test dependencies.

### Changed
- `VWOProvider` now subclasses `WingifyProvider` and emits a deprecation warning; integrations should migrate to `WingifyProvider`.
- Evaluation and context-mapping logic moved to `wingify_provider.utils.function_util`.
- Flag evaluation accepts user id from `targeting_key`, `id`, or `user.id` (aligned with track).
- README expanded with quick start, flag metadata, event tracking, and migration guidance.
- Pinned `openfeature-sdk` to `0.10.0` in `requirements.txt`.

[1.1.0] - 2024-10-08

### Changed
- Simplified the import path for `VWOProvider` to enhance usability.

[1.0.0] - 2024-10-07

### Added
- First release of VWO OpenFeature Provider Python