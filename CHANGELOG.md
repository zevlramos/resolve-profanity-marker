# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

## [0.3.1] - 2026-02-22

### Fixed
- Fix stale project reference — poll `GetProjectManager().GetCurrentProject()` on each tick instead of caching; detects disconnect, reconnect, and mid-session project switches (#16, #22)
- Fix Refine button loading state — button text reads "Loading VOSK model..." while model loads, reverts to "Refine with Audio" on completion (#20, #23)

## [0.3.0] - 2026-02-20

### Added
- Add standalone PySide6 GUI app with VOSK audio refinement for word-level marker placement (#4)
- Add VOSK model background loading — window appears immediately while model loads in a QThread (#19)
- Add timeline switch detection via QTimer polling (#12)
- Add uninstall script (#8)

### Fixed
- Fix refined marker placement and move launcher stub to Utility folder (#11)
- Fix console window appearing on launch; bring app to foreground on Windows (#15, #21)

### Changed
- Consolidate VOSK model config and upgrade to en-us-0.22 model (#13)
- Upgrade Python references from 3.12 to 3.13 (#9)

## [0.2.0] - 2026-01-23

### Added
- Add in-app Fusion plugin with bundled `_better_profanity` (no pip install required)
- Add main dialog and entry point for plugin UI
- Add UIManager dialogs and smart UI detection for Resolve Free vs Studio
- Add marker placement, subtitle reading, profanity detection, and config functions
- Add installation README for plugin

### Fixed
- Fix error handling in config functions
- Fix profanity init performance and add empty-detection feedback

## [0.1.0] - 2026-01-19

### Added
- Initial CLI tool — detects profanity in SRT files and places red markers in DaVinci Resolve timelines
- Add cross-platform support for macOS and Linux

[Unreleased]: https://github.com/zevlramos/resolve-profanity-marker/compare/v0.3.1...HEAD
[0.3.1]: https://github.com/zevlramos/resolve-profanity-marker/compare/v0.3.0...v0.3.1
[0.3.0]: https://github.com/zevlramos/resolve-profanity-marker/compare/v0.2.0...v0.3.0
[0.2.0]: https://github.com/zevlramos/resolve-profanity-marker/compare/v0.1.0...v0.2.0
[0.1.0]: https://github.com/zevlramos/resolve-profanity-marker/releases/tag/v0.1.0
