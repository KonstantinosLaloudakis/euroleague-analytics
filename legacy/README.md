# Legacy

Early experiments and one-off analyses, kept for reference. Nothing here is used by the site, the refresh pipeline or the tests.

- `scripts/`: old analysis, inspection and debugging scripts
- `data/`: the results they wrote (JSON, CSV, text, notes)
- `charts/`: the charts and pages they drew
- `player_cards/`, `clutch_viz*/`: player card images and clutch charts
- `ANALYSES.md`: what the main scripts and charts were about, with the findings of the Olympiacos and Panathinaikos study
- `analysis/longest_shots/`: the longest made shots since 2007-08, with the shots whose recorded place looks wrong
- `local/`: screenshots on the author's machine only (not in git)

The scripts were written to run from the root of the repository, with their data next to them. To try one, copy the files it reads to the root (old results from `legacy/data/`, shots from `data/`, play-by-play from `data_cache/`) and run it from there with the root on the Python path:

```bash
cp data/shot_data_2024_2024.csv .
PYTHONPATH=. python legacy/scripts/the_gravity_map.py
```

They are not maintained, and some no longer run.
