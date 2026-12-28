"""Longest made EuroLeague shots since 2007-08 + coordinate-cap test."""
import glob, json, os, sys
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

OUT = sys.argv[1]
os.makedirs(OUT, exist_ok=True)
MADE = {"2FGM", "3FGM", "LAYUPMD", "DUNK"}
FG = MADE | {"2FGA", "3FGA", "LAYUPATT", "2FGAB", "3FGAB"}
END_MIN = {10, 20, 30, 40, 45, 50, 55, 60}
HALF_COURT = 1242

frames = []
for f in sorted(glob.glob("shot_data_*_*.csv")):
    d = pd.read_csv(f, low_memory=False)
    for c in ("TEAM", "ID_PLAYER", "ID_ACTION", "CONSOLE", "PLAYER"):
        d[c] = d[c].astype(str).str.strip()
    frames.append(d)
df = pd.concat(frames, ignore_index=True)

# 2026 file has no Phase/Round: take round from the schedule
for s in df.Season.unique():
    p = f"schedule_{s}.json"
    m = df.Season == s
    if df.loc[m, "Round"].isna().all() and os.path.exists(p):
        sched = {int(r["gamecode"].split("_")[-1]): int(r["gameday"])
                 for r in json.load(open(p, encoding="utf-8"))}
        df.loc[m, "Round"] = df.loc[m, "Gamecode"].map(sched)
        df.loc[m, "Phase"] = "RS"

# Which team is A (home) per game: a made shot that raised POINTS_A
df = df.sort_values(["Season", "Gamecode", "NUM_ANOT"]).reset_index(drop=True)
prevA = df.groupby(["Season", "Gamecode"]).POINTS_A.shift().fillna(0)
a_rows = df[(df.POINTS_A > prevA) & df.ID_ACTION.isin(MADE | {"FTM"})]
team_a = a_rows.groupby(["Season", "Gamecode"]).TEAM.agg(lambda s: s.mode()[0])
teams = df.groupby(["Season", "Gamecode"]).TEAM.agg(lambda s: sorted(set(s)))
df["TEAM_A"] = [team_a.get(k) for k in zip(df.Season, df.Gamecode)]
df["TEAM_B"] = [next((t for t in teams[k] if t != team_a.get(k)), None) for k in zip(df.Season, df.Gamecode)]

# Buzzer flags. buzzer_strict = spec rule on the shot feed's CONSOLE.
# buzzer_pbp = same rule on the play-by-play clock (MARKERTIME), joined on
# NUM_ANOT == NUMBEROFPLAY. The shot feed often stores 0:00 as "01:00" and
# 2007-08..2010-11 shot clocks are minute-only, so the PBP clock is the reliable one.
df["buzzer_strict"] = df.MINUTE.isin(END_MIN) & df.CONSOLE.isin(["00:00", "00:01", "00:02"])
pbp = []
for f in sorted(glob.glob("data_cache/pbp_[0-9]*.csv")):
    p = pd.read_csv(f, usecols=["Season", "Gamecode", "NUMBEROFPLAY", "PLAYTYPE", "MARKERTIME", "PERIOD"], low_memory=False)
    pbp.append(p)
pbp = pd.concat(pbp, ignore_index=True)
pbp["PLAYTYPE"] = pbp.PLAYTYPE.astype(str).str.strip()
pbp["MARKERTIME"] = pbp.MARKERTIME.astype(str).str.strip()
pbp["ROWPOS"] = range(len(pbp))  # file order = event order (NUMBEROFPLAY can be out of order)
shots_pbp = pbp[pbp.PLAYTYPE.isin(FG | {"FTM", "FTA"})]
last_pos = shots_pbp.groupby(["Season", "Gamecode", "PERIOD"]).ROWPOS.transform("max")
pbp["LAST_SHOT_OF_PERIOD"] = False
pbp.loc[shots_pbp.index, "LAST_SHOT_OF_PERIOD"] = shots_pbp.ROWPOS.values == last_pos.values
pbp = pbp.drop(columns="ROWPOS").drop_duplicates(["Season", "Gamecode", "NUMBEROFPLAY"])
df = df.merge(pbp.rename(columns={"NUMBEROFPLAY": "NUM_ANOT", "MARKERTIME": "PBP_CLOCK", "PLAYTYPE": "PBP_TYPE"}),
              on=["Season", "Gamecode", "NUM_ANOT"], how="left")
df["buzzer_pbp"] = df.PBP_CLOCK.isin(["00:00", "00:01", "00:02"])
# Rounded-clock buzzer: last FG/FT of the period, period-ending minute, clock shown as 01:00
df["buzzer_rounded"] = (df.LAST_SHOT_OF_PERIOD.fillna(False).astype(bool) & df.MINUTE.isin(END_MIN)
                        & (df.PBP_CLOCK == "01:00") & ~df.buzzer_pbp)
df["BUZZER"] = np.select([df.buzzer_pbp, df.buzzer_rounded], ["yes (clock 0:00-0:02)", "likely (last shot of period, clock rounded to 01:00)"], "no")
minute_only = df.Season <= 2010
df.loc[minute_only & (df.BUZZER == "no") & df.MINUTE.isin(END_MIN), "BUZZER"] = "unknown (minute-only clock, not last shot of period)"
print("PBP join coverage:", df.groupby("Season").PBP_CLOCK.apply(lambda s: f"{s.notna().mean():.0%}").to_dict())
print("PBP clock :00-only share by season:", df.groupby("Season").PBP_CLOCK.apply(
    lambda s: f"{s.dropna().str.endswith(':00').mean():.0%}").to_dict())

fg = df[df.ID_ACTION.isin(FG)].copy()
fg["DIST_CM"] = np.hypot(fg.COORD_X, fg.COORD_Y)
fg["DIST_M"] = (fg.DIST_CM / 100).round(2)
fg["SEASON_LABEL"] = fg.Season.map(lambda s: f"{s}-{str(s + 1)[2:]}")
fg["SCORE_AFTER"] = fg.TEAM_A.fillna("?") + " " + fg.POINTS_A.astype(str) + "-" + fg.POINTS_B.astype(str) + " " + fg.TEAM_B.fillna("?")
fg["NEAR_HALF_COURT"] = fg.COORD_Y >= 1225

# ---- 1. Cap test -------------------------------------------------------------
INK, MUTED, BAR = "#1f2328", "#6b7280", "#3b6ea8"
def hist(series, bins, title, xlabel, path, marks, zoom=None):
    fig, axes = plt.subplots(1, 2 if zoom else 1, figsize=(12 if zoom else 7, 4))
    axes = np.atleast_1d(axes)
    for ax, (lo, hi, sub) in zip(axes, [(None, None, title)] + ([zoom] if zoom else [])):
        s = series if lo is None else series[(series >= lo) & (series <= hi)]
        b = bins if lo is None else np.arange(lo, hi + 1, (hi - lo) / 40)
        ax.hist(s, bins=b, color=BAR, edgecolor="white", linewidth=0.5)
        for x, lab in marks:
            if lo is None or lo <= x <= hi:
                ax.axvline(x, color=MUTED, lw=1, ls="--")
                ax.text(x, ax.get_ylim()[1] * 0.95, " " + lab, color=MUTED, fontsize=8, va="top")
        ax.set_title(sub, fontsize=10, color=INK, loc="left")
        ax.set_xlabel(xlabel, color=MUTED); ax.set_ylabel("Attempts", color=MUTED)
        if lo is not None: ax.set_yscale("log")
        for sp in ("top", "right"): ax.spines[sp].set_visible(False)
        ax.grid(axis="y", color="#e5e7eb", lw=0.6); ax.set_axisbelow(True)
    fig.tight_layout(); fig.savefig(path, dpi=150); plt.close(fig)

marks = [(675, "3PT 675"), (HALF_COURT, "half court 1242")]
hist(fg.COORD_Y, np.arange(-200, 1350, 25), "COORD_Y, all FG attempts 2007-08 to 2026-27 (cm)",
     "COORD_Y (cm)", f"{OUT}/hist_coord_y.png", marks, zoom=(900, 1320, "Zoom 900-1320 cm (log scale)"))
hist(fg.DIST_CM, np.arange(0, 1500, 25), "Distance from hoop, all FG attempts (cm)",
     "Distance (cm)", f"{OUT}/hist_distance.png", marks, zoom=(900, 1480, "Zoom 900-1480 cm (log scale)"))

ymax, dmax = fg.COORD_Y.max(), fg.DIST_CM.max()
band = lambda lo, hi: int(((fg.COORD_Y > lo) & (fg.COORD_Y <= hi)).sum())
print(f"FG attempts: {len(fg):,}  made: {fg.ID_ACTION.isin(MADE).sum():,}")
print(f"max COORD_Y = {ymax} cm, max distance = {dmax:.0f} cm; no attempt has |Y| > {ymax}")
for lo, hi in [(1000, 1100), (1100, 1150), (1150, 1200), (1200, 1240), (1240, 1270), (1270, 1304)]:
    print(f"  COORD_Y {lo}-{hi}: {band(lo, hi)}")
print("top COORD_Y values >=1240:", fg[fg.COORD_Y >= 1240].COORD_Y.value_counts().head(8).to_dict())

# ---- 2/3. Top 50 makes ---------------------------------------------------------
made = fg[fg.ID_ACTION.isin(MADE)]
cols = ["SEASON_LABEL", "Season", "Phase", "Round", "Gamecode", "TEAM", "PLAYER", "ID_ACTION",
        "COORD_X", "COORD_Y", "DIST_M", "ZONE", "MINUTE", "CONSOLE", "SCORE_AFTER",
        "PBP_CLOCK", "PERIOD", "buzzer_strict", "buzzer_pbp", "buzzer_rounded", "BUZZER", "NEAR_HALF_COURT"]
top = made.sort_values("DIST_CM", ascending=False).head(50)[cols]
top.insert(0, "RANK", range(1, len(top) + 1))
top.to_csv(f"{OUT}/top50_longest_makes.csv", index=False)

# ---- 4. Data errors -------------------------------------------------------------
three_short = made[(made.ID_ACTION == "3FGM") & (made.DIST_CM < 640)]
two_long = made[(made.ID_ACTION.isin({"2FGM", "LAYUPMD", "DUNK"})) & (made.DIST_CM > 690) & (made.COORD_Y > 142)]
err = pd.concat([three_short.assign(ISSUE="3FGM under 640 cm"),
                 two_long.assign(ISSUE="2-pt make over 690 cm, not corner")])
err[["ISSUE"] + cols].sort_values(["ISSUE", "Season"]).to_csv(f"{OUT}/data_errors.csv", index=False)
print(f"\n3FGM < 640 cm: {len(three_short)}   2-pt makes > 690 cm (non-corner): {len(two_long)}")

# ---- 5. Sanity checks -------------------------------------------------------------
def show(mask, label):
    r = made[mask]
    print(f"\n{label}:"); print(r[["SEASON_LABEL", "Round", "Gamecode", "SCORE_AFTER", "COORD_X", "COORD_Y", "DIST_M", "MINUTE", "CONSOLE", "PBP_CLOCK", "buzzer_strict", "buzzer_pbp"]].to_string(index=False))
    if len(r):
        print(f"  all-time distance rank: {(made.DIST_CM > r.DIST_CM.max()).sum() + 1}")
show((made.Season == 2017) & (made.Gamecode == 91) & made.PLAYER.str.contains("DONCIC") & (made.MINUTE == 30), "Doncic vs BAR, 14 Dec 2017")
show(made.PLAYER.str.contains("PLANINIC") & (made.DIST_CM > 1000), "Planinic long makes")

# ---- Summary ---------------------------------------------------------------------
hc = made[made.NEAR_HALF_COURT]
bz = made[made.BUZZER.str.startswith(("yes", "likely")) & (made.ID_ACTION == "3FGM")]
print(f"\nmade FG with COORD_Y >= 1225: {len(hc)}; BUZZER: {hc.BUZZER.value_counts().to_dict()}; spec CONSOLE rule: {int(hc.buzzer_strict.sum())}")
print(f"made 3s at/likely at a buzzer: {len(bz)};  >= 10 m: {(bz.DIST_CM >= 1000).sum()};  >= 11 m: {(bz.DIST_CM >= 1100).sum()}")
print(f"top-50 BUZZER: {top.BUZZER.value_counts().to_dict()}; spec CONSOLE rule alone: {int(top.buzzer_strict.sum())}")
long_bz = bz[bz.DIST_CM >= 1100].sort_values("DIST_CM", ascending=False)
long_bz[cols].to_csv(f"{OUT}/buzzer_makes_over_11m.csv", index=False)
print("\nTOP 10:"); print(top.head(10)[["RANK", "SEASON_LABEL", "Phase", "Round", "Gamecode", "PLAYER", "TEAM", "DIST_M", "COORD_Y", "PBP_CLOCK", "SCORE_AFTER", "BUZZER"]].to_string(index=False))
print("\nTop-50 not flagged:"); print(top[top.BUZZER.str.startswith(("no", "unknown"))][["RANK", "SEASON_LABEL", "Gamecode", "PLAYER", "DIST_M", "MINUTE", "PBP_CLOCK", "BUZZER"]].to_string(index=False))
