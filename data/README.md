# Data Directory

Place verified, documented datasets for CareerLens AI in this folder.

## Expected Usage

- Store raw datasets separately from processed outputs (for example, `raw/` and `processed/`).
- Document every dataset's **source**, **license**, **collection method**, and **target label definition** before training a model.
- Do **not** confuse occupational skill matrices (such as skill-to-role tables) with labelled student career outcome datasets.
- If a synthetic dataset is ever used during development, clearly mark it as synthetic in its filename, documentation, and training script metadata (`is_synthetic=True`), and never present it as real student data.

## Status

No dataset has been added yet. Career prediction models will report that no trained model is available until a valid dataset is provided and trained.

