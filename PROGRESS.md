# Development tracker

| Workstream | Integration gate | Status |
| --- | --- | --- |
| Reference v0.1 | Original 150 cases and five changes reproduced | Passed |
| Reliability | Approved baseline, visibility, inventory and stale-output tests | Passed locally |
| Integration | Wheel, CLI, external checkout fixture | Passed locally |
| Typography | Expanded corpus and diagnostic evidence | Passed locally |
| Reports | Offline HTML, XML, JSON and SARIF | Passed locally |
| Delivery | Browser matrix, independent benchmark, review and release | Local tests complete, see GitHub Actions for release status |

## v1.1 evidence still needed

- Independent language and typography review using the worksheet in [the language guide](docs/languages.md).
- Physical Android and iOS observations using [the mobile protocol](mobile/README.md).
- Live site checks with original fonts, styles and JavaScript. The [snapshot study](validation/) isolates content.
- Manual Chromium toolbar permission and unpacked extension check. [Instructions](extension/README.md).
- PyPI owner configuration and publication approval. [Release procedure](docs/ci.md).
