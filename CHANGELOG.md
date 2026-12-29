# Changelog

## 0.1.2 — 2026-12-14

### Added

- One-command Docker installer for macOS and Linux.
- A ten-question in-app answerability evaluation with refusal rate, refusal
  recall, classification accuracy, and false-answer rate.
- Nineteen in-scope questions to keep the 40-question retrieval evaluation
  focused on the DPDP Act, DPDP Rules, and Information Technology Act.

### Changed

- The default seeded corpus now contains only the three IT and data-protection
  sources. Other supplied PDFs are no longer copied into the backend image or
  registered as baseline sources.
- Split the frontend's large `App.jsx` into focused presentational components.
- Consolidated overlapping authentication API tests.
- Aligned application and frontend package version metadata at 0.1.2.

### Fixed

- Updated installation and evaluation documentation to describe the existing
  in-app retrieval screen and the new model-dependent refusal check.
- Removed the empty Changed section from the prior release notes.

### Known limits

- Image-only or scanned PDFs requiring OCR are not supported.
- Retrieval and answerability evaluations are small regression checks; they do
  not certify legal correctness.
- Answer generation and refusal evaluation require a compatible model endpoint.

## 0.1.1 — release artifact

The 0.1.1 release ZIP and Git tag existed in the prior workspace state, but the
previous changelog contained no separate 0.1.1 change notes. Version 0.1.2
records the next documented source release.

## 0.1.0 — 2026-12-09

### Added

- One-command Windows Docker install using `install.ps1`.
- Docker Compose services for PostgreSQL, the API, corpus seeding, and the web
  application.
- Bundled Indian legal corpus, user registration/login, private uploads,
  library browsing, hybrid search, grounded answers, research threads, pinning,
  printable notes, retrieval evaluation, model settings, and usage reporting.

### Known limits

- Image-only or scanned PDFs requiring OCR are not supported.
- Retrieval evaluation measures expected-section retrieval rather than answer
  correctness.
