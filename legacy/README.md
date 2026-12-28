# Legacy

Early experiments and one-off analyses, kept for reference. Nothing here is used by the site, the refresh pipeline or the tests.

- `scripts/`: old analysis, inspection and debugging scripts
- `data/`: the results they wrote (JSON, CSV, text, notes)
- `charts/`: the charts and pages they drew
- `player_cards/`, `clutch_viz*/`: player card images and clutch charts
- `local/`: screenshots on the author's machine only (not in git)

The scripts were written to run from the root of the repository, with their data next to them. To try one, run it from the root with the root on the Python path, for example:

```bash
PYTHONPATH=. python legacy/scripts/the_gravity_map.py
```

A script that reads an old result needs that file copied from `data/` to the root first. They are not maintained, and some no longer run.
