# Local upload centre

This directory is created by the dashboard's **Data & File Management** page
(`app/file_manager.py`).

- `files/<category>/` — original uploaded bytes, unchanged, one directory per category.
- `imported/` — validated CSV copies created only after schema checks and an explicit
  user confirmation.
- `registry.json` — metadata index: id, original name, stored name, category,
  description, size, SHA-256, upload time, evidence status and import record.

Uploaded files are unverified evidence and are not part of the project's verified
datasets. Nothing here is read by the saved predictor, and nothing here can start model
training: the Phase 4.7 readiness gate is NO-GO and is enforced in code.

Generated uploads and the registry are git-ignored; they are machine-local.
See `docs/FILE_MANAGEMENT.md` for the full workflow and security notes.
