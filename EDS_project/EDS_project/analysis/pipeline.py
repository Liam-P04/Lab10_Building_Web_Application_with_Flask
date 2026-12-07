"""Data pipeline: Load -> Standardize -> Filter -> Clean -> Analyze -> Visualize -> Export.
No Flask code lives here, so it can also be run alone:  python main.py
"""
import json
import time
from datetime import datetime
from pathlib import Path

import numpy as np
import pandas as pd


class PipelineError(Exception):
    """Expected, user-readable problem (missing file/column, empty subset, ...)."""


# ---------------------------------------------------------------- 1. LOAD
def load_data(cfg):
    path = Path(cfg["dataset_path"])
    if not path.exists():
        raise PipelineError(f"Dataset not found: {path.name}. Put the approved CSV in the data/ folder.")
    try:
        df = pd.read_csv(path)
    except Exception as exc:
        raise PipelineError(f"Could not read {path.name}: {exc}")
    needed = list(cfg["numeric_cols"])
    if cfg["group_col"] != "Battery mode":
        needed.append(cfg["group_col"])
    missing = [c for c in needed if c not in df.columns]
    if missing:
        raise PipelineError(f"Required column(s) missing from dataset: {missing}")
    return df


# ---------------------------------------------------------------- 2. STANDARDIZE
def standardize(df, cfg, log):
    df = df.copy()
    log["conversion_failures"] = {}
    for col in cfg["numeric_cols"]:
        before = int(df[col].isna().sum())
        df[col] = pd.to_numeric(df[col], errors="coerce")
        log["conversion_failures"][col] = int(df[col].isna().sum()) - before
    if cfg.get("time_col"):
        before = int(df[cfg["time_col"]].isna().sum())
        df[cfg["time_col"]] = pd.to_datetime(df[cfg["time_col"]], errors="coerce")
        log["conversion_failures"][cfg["time_col"]] = int(df[cfg["time_col"]].isna().sum()) - before
    if cfg["group_col"] == "Battery mode":
        threshold = 0.05
        df[cfg["group_col"]] = np.select(
            [df["P_BAT"] >= threshold, df["P_BAT"] <= -threshold],
            ["Discharging", "Charging"],
            default="Idle",
        )
    else:
        df[cfg["group_col"]] = df[cfg["group_col"]].astype(str).str.strip()
    return df


# ---------------------------------------------------------------- 3. FILTER
def apply_filters(df, cfg, log):
    log["filter_steps"] = []
    for f in cfg["filters"]:
        col, op, val = f["column"], f["op"], f["value"]
        if col not in df.columns:
            raise PipelineError(f"Filter column '{col}' not found.")
        if op == "in":
            mask = df[col].isin(val)
        elif op == "==":
            mask = df[col] == val
        elif op == ">=":
            mask = df[col] >= val
        elif op == "<=":
            mask = df[col] <= val
        elif op == "between":
            mask = df[col].between(val[0], val[1])
        else:
            raise PipelineError(f"Unknown filter operator '{op}'.")
        before = len(df)
        df = df[mask]
        log["filter_steps"].append({"rule": f"{col} {op} {val}", "rows_before": before, "rows_after": len(df)})
    if df.empty:
        raise PipelineError("The approved filter retained 0 rows (empty subset). Check the filter values.")
    return df.copy()


# ---------------------------------------------------------------- 4. CLEAN
def clean_data(df, cfg, log):
    log["rows_before_cleaning"] = len(df)
    cols = list(cfg["numeric_cols"])
    # (a) missing values -> listwise deletion on analysis columns (keeps real measurements only; no imputation)
    n_missing = int(df[cols].isna().any(axis=1).sum())
    df = df.dropna(subset=cols)
    # (b) exact duplicate records
    n_dup = int(df.duplicated().sum())
    df = df.drop_duplicates()
    # (c) invalid values (outside physical range) -> flagged, then excluded
    invalid = pd.Series(False, index=df.index)
    for col, (lo, hi) in cfg.get("valid_ranges", {}).items():
        invalid |= ~df[col].between(lo, hi)
    n_invalid = int(invalid.sum())
    df = df[~invalid]
    log.update({"missing_rows_removed": n_missing, "duplicates_removed": n_dup,
                "invalid_rows_flagged_and_removed": n_invalid, "final_rows": len(df),
                "missing_rule": "Listwise deletion on analysis columns (no imputation)."})
    if len(df) < 10:
        raise PipelineError(f"Insufficient data after cleaning ({len(df)} rows). Need at least 10.")
    return df.reset_index(drop=True)


# ---------------------------------------------------------------- 5. ANALYZE
def _f(x, nd=4):
    return None if x is None or not np.isfinite(x) else round(float(x), nd)


def describe(a, ddof=1):
    a = np.asarray(a, dtype=float)
    if a.size <= ddof + 1:
        raise PipelineError("Not enough observations to compute statistics.")
    mean = a.mean()
    m2, m3 = np.mean((a - mean) ** 2), np.mean((a - mean) ** 3)
    skew = m3 / m2 ** 1.5 if m2 > 0 else None            # moment coefficient g1
    q1, med, q3 = np.percentile(a, [25, 50, 75])
    iqr = q3 - q1
    low, high = q1 - 1.5 * iqr, q3 + 1.5 * iqr
    return {"count": int(a.size), "mean": _f(mean), "median": _f(med),
            "std": _f(a.std(ddof=ddof)), "variance": _f(a.var(ddof=ddof)),
            "skewness": _f(skew) if skew is not None else None,
            "min": _f(a.min()), "max": _f(a.max()), "range": _f(a.max() - a.min()),
            "q1": _f(q1), "q3": _f(q3), "iqr": _f(iqr),
            "outlier_low_fence": _f(low), "outlier_high_fence": _f(high),
            "outliers": int(((a < low) | (a > high)).sum())}


def correlation(x, y):
    x, y = np.asarray(x, float), np.asarray(y, float)
    if np.std(x) == 0 or np.std(y) == 0:
        return {"pearson": None, "spearman": None, "note": "A variable is constant; correlation is undefined."}
    pear = np.corrcoef(x, y)[0, 1]
    rx, ry = pd.Series(x).rank().to_numpy(), pd.Series(y).rank().to_numpy()
    spear = np.corrcoef(rx, ry)[0, 1]
    return {"pearson": _f(pear), "spearman": _f(spear),
            "note": "Pearson measures linear association; Spearman (rank) is robust to outliers."}


def strength(r):
    if r is None:
        return "undefined"
    a = abs(r)
    return "very weak" if a < .2 else "weak" if a < .4 else "moderate" if a < .6 else "strong" if a < .8 else "very strong"


def analyze(df, cfg):
    ddof = cfg["ddof"]
    desc = {c: describe(df[c], ddof) for c in cfg["numeric_cols"]}
    corr = correlation(df[cfg["x_col"]], df[cfg["y_col"]])
    corr.update({"x": cfg["x_col"], "y": cfg["y_col"], "strength": strength(corr["pearson"])})
    groups = {}
    for g in cfg["groups"]:
        sub = df[df[cfg["group_col"]] == g]
        if len(sub) < 3:
            groups[g] = {"n": len(sub), "note": "Too few observations for statistics."}
            continue
        groups[g] = {"n": len(sub)}
        for c in cfg["numeric_cols"]:
            a = sub[c].to_numpy(float)
            groups[g][c] = {"mean": _f(a.mean()), "median": _f(np.median(a)), "std": _f(a.std(ddof=ddof))}
    interp = interpret(desc, corr, groups, cfg)
    return {"descriptive": desc, "correlation": corr, "groups": groups, "interpretations": interp}


def interpret(desc, corr, groups, cfg):
    """Auto-generated first-draft interpretations. REWRITE them in your own words for the paper."""
    out = {}
    for c, d in desc.items():
        gap = d["mean"] - d["median"]
        skew = d["skewness"]
        shape = "undefined" if skew is None else "roughly symmetric" if abs(skew) < .5 else ("right-skewed" if skew > 0 else "left-skewed")
        out[c] = (f"{c}: mean {d['mean']} vs median {d['median']} (difference {gap:.3f}); spread SD {d['std']}, "
                  f"IQR {d['iqr']}; distribution is {shape} (skewness {skew}). {d['outliers']} IQR-rule outliers were "
                  f"flagged — they are unusual observations, not confirmed faults.")
    r = corr["pearson"]
    out["correlation"] = (f"{corr['x']} and {corr['y']} show a {corr['strength']} "
                          f"{'positive' if r and r > 0 else 'negative' if r else ''} linear association "
                          f"(Pearson r = {r}, Spearman = {corr['spearman']}). Association does not prove causation.")
    gs = [g for g in groups if "n" in groups[g] and cfg["y_col"] in groups[g]]
    if len(gs) >= 2:
        a, b = gs[0], gs[1]
        out["groups"] = (f"Mean {cfg['y_col']} is {groups[a][cfg['y_col']]['mean']} for {a} (n={groups[a]['n']}) and "
                         f"{groups[b][cfg['y_col']]['mean']} for {b} (n={groups[b]['n']}). Differences describe this "
                         f"sample only.")
    return out


# ---------------------------------------------------------------- 8. RUN EVERYTHING
def run_pipeline(cfg, output_dir):
    from analysis.visuals import make_static_graphs, make_animations   # 6. VISUALIZE
    t0 = time.perf_counter()
    output_dir = Path(output_dir)
    for sub in ("static", "animations", "tables"):
        (output_dir / sub).mkdir(parents=True, exist_ok=True)

    log = {}
    raw = load_data(cfg)
    log["rows_loaded"] = len(raw)
    df = standardize(raw, cfg, log)
    df = apply_filters(df, cfg, log)
    log["rows_after_filter"] = len(df)
    df = clean_data(df, cfg, log)
    results = analyze(df, cfg)

    make_static_graphs(df, cfg, output_dir / "static")
    make_animations(df, cfg, output_dir / "animations")

    # outlier flags (flag only, never auto-delete)
    flagged = df.copy()
    for c in cfg["numeric_cols"]:
        d = results["descriptive"][c]
        flagged[f"outlier_{c}"] = (flagged[c] < d["outlier_low_fence"]) | (flagged[c] > d["outlier_high_fence"])
    flagged.to_csv(cfg["cleaned_path"], index=False)                       # cleaned data export

    results["meta"] = {
        "topic_id": cfg["topic_id"], "title": cfg["title"], "dataset": cfg["dataset_name"],
        "subset": "; ".join(s["rule"] for s in log["filter_steps"]), "n_final": len(df),
        "ddof_note": "Sample statistics (ddof=1)" if cfg["ddof"] == 1 else "Population statistics (ddof=0)",
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "runtime_s": None,
    }
    results["cleaning"] = log
    results["meta"]["runtime_s"] = round(time.perf_counter() - t0, 3)   # scope: load -> export (incl. plots)

    (output_dir / "tables" / "results.json").write_text(json.dumps(results, indent=2))
    pd.DataFrame(results["descriptive"]).T.to_csv(output_dir / "tables" / "descriptive_stats.csv")
    pd.DataFrame(log["filter_steps"]).to_csv(output_dir / "tables" / "filter_steps.csv", index=False)
    return results


def load_results(output_dir):
    p = Path(output_dir) / "tables" / "results.json"
    return json.loads(p.read_text()) if p.exists() else None
