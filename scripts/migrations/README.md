# Completed one-time migrations

Scripts here have already been applied to the live DB. They are kept as a record of
what was done (and are idempotent — a re-run finds nothing to do), not as part of the
routine pipeline.

- `merge_accent_duplicates.py` — merged accent-split person entities left by the
  pre-accent-fold era (e.g. `baptiste roziere` + `baptiste rozière` → one), re-pointing
  every foreign key. `normalize_person` now folds accents at write time, so new data
  can't re-split.
