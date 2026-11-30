### [Stage 5] — 2026-11-30
- обавлены схема `PilotAnalysis` (`pilot_analysis` в `HypothesisEngineOutput`), загрузчик YAML-правил `rules_loader.py` (`LoadedRulesBundle`, `rules/`) и новые тесты.
- бновлены проверка блокирующих ограничений в `engine.py` и тесты пилота под новую структуру вывода; пройдены 363 теста с 100% покрытием строк и ветвлений.

## [0.3.0] - 2026-11-24

### Added
- Expanded regression tests in `tests/test_v03_bifurcation_pilot.py`, including `test_snapshot_adapter_attaches_sha256_and_paths_per_branch`, with all 74 tests passing under `pytest --import-mode=importlib`.

### Changed
- Standardized all user-facing strings, conflict descriptions, hypothesis labels, logic messages, and follow-up test prompts in `src/bioos/experimental/bifurcation_pilot.py` to English, and restored complete `EvidenceItem` initialization in `__main__`.
- Preserved conflict detection and inference mode adjustments in `src/bioos/experimental/snapshot_adapter.py` while assigning `related_path_refs` per branch.
