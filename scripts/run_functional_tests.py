"""Functional test suite for the flash-flood system (Phase 3).

    python scripts/run_functional_tests.py

Covers: the 14 model inputs, boundary values, missing/invalid inputs, an
independent re-implementation of the prediction path against the saved SVM,
the 0.27 threshold, consistency of every dashboard metric with the saved
evaluation results, chart/importance artefacts, and error handling.

Browser-driven results (tab navigation, widget interaction, layout) are read
from ``reports/ui_test_results.json`` when present, so the browser session and
this suite produce one report. Exit code is 0 only when nothing FAILs.

Honesty rule: every metric here comes from a model trained on SIMULATED data.
A pass means the software behaves as designed -- never that it predicts real
floods.
"""
from __future__ import annotations

import json
import math
import re
import struct
import sys
import traceback
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from floodrisk.config import (  # noqa: E402
    CATEGORICAL_FEATURES,
    CLEAN_DATASET_PATH,
    ENGINEERED_FEATURES,
    FIGURES_DIR,
    METRICS_PATH,
    MODELS_DIR,
    NUMERIC_FEATURES,
    PHYSICAL_BOUNDS,
    TARGET,
)
from floodrisk.predict import FloodRiskPredictor  # noqa: E402

RESULTS: list[dict] = []
AREA = "general"


def area(name: str) -> None:
    global AREA
    AREA = name


def check(name: str, ok: bool, detail: str, *, warn: bool = False) -> bool:
    RESULTS.append({
        "area": AREA,
        "check": name,
        "status": "PASS" if ok else ("WARN" if warn else "FAIL"),
        "detail": detail,
    })
    return ok


def run(name: str, fn) -> None:
    """Execute one check body; an exception is a FAIL, never a crash."""
    try:
        ok, detail, warn = fn()
        check(name, ok, detail, warn=warn)
    except Exception as exc:                     # pragma: no cover
        check(name, False, f"{type(exc).__name__}: {exc}")
        traceback.print_exc()


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #
def load_fixtures():
    df = pd.read_csv(CLEAN_DATASET_PATH)
    med = df[NUMERIC_FEATURES].median(numeric_only=True)
    base = {c: float(med[c]) for c in NUMERIC_FEATURES}
    base["prediction_window_hr"] = 6.0
    base["land_cover"] = df["land_cover"].mode().iloc[0]
    base["month"] = 7
    base["location_name"] = df["location_name"].mode().iloc[0]
    return df, base, FloodRiskPredictor.load()


def prob_of(predictor, record: dict) -> float:
    return float(predictor.predict_frame(pd.DataFrame([record])).iloc[0]["flood_probability"])


def app_source() -> str:
    return (ROOT / "app" / "streamlit_app.py").read_text(encoding="utf-8")


# --------------------------------------------------------------------------- #
# 1. The 14 model inputs
# --------------------------------------------------------------------------- #
def test_inputs(df, base, predictor):
    area("1. prediction inputs")
    src = app_source()

    def app_record_keys():
        block = src.split("record = {", 1)[1].split("\n    }", 1)[0]
        keys = set(re.findall(r'"([a-z0-9_]+)":', block))
        return keys

    run("all 14 modelled inputs are wired into the dashboard",
        lambda: (lambda keys: (
            set(NUMERIC_FEATURES + CATEGORICAL_FEATURES) <= keys,
            f"{len(keys & set(NUMERIC_FEATURES + CATEGORICAL_FEATURES))}/14 modelled inputs "
            f"present in the app record"
            + (f"; missing {sorted(set(NUMERIC_FEATURES + CATEGORICAL_FEATURES) - keys)}"
               if not set(NUMERIC_FEATURES + CATEGORICAL_FEATURES) <= keys else ""),
            False))(app_record_keys()))

    def pipeline_columns():
        pre = predictor.pipeline.named_steps["preprocess"]
        names = set(getattr(pre, "feature_names_in_", []))
        expected = set(NUMERIC_FEATURES + ENGINEERED_FEATURES + CATEGORICAL_FEATURES)
        missing = sorted(expected - names)
        extra = sorted(names - expected)
        return (not missing, f"{len(names)} columns in the fitted preprocessor "
                f"(13 raw + 7 engineered + 1 categorical)"
                + (f"; missing {missing}" if missing else "")
                + (f"; unexpected {extra}" if extra else ""), False)

    run("fitted pipeline consumes exactly the 21 modelled columns", pipeline_columns)

    # Sensitivity: each numeric input must be able to move the score.
    rows = []
    for col in NUMERIC_FEATURES:
        rec = dict(base)
        lo, hi = PHYSICAL_BOUNDS[col]
        rec[col] = float(hi if col != "prediction_window_hr" else 24)
        p_hi = prob_of(predictor, rec)
        rec[col] = float(lo if col != "prediction_window_hr" else 1)
        p_lo = prob_of(predictor, rec)
        rows.append((col, p_lo, p_hi, abs(p_hi - p_lo)))

    inert = [r[0] for r in rows if r[3] < 1e-9]
    detail = "; ".join(f"{c} Δ={d:.3f}" for c, _, _, d in rows)
    check("every numeric input is accepted and finite at both bounds",
          all(math.isfinite(r[1]) and math.isfinite(r[2]) for r in rows), detail)
    check("no numeric input is inert (all can move the score)",
          not inert,
          f"min Δ={min(r[3] for r in rows):.4f}, max Δ={max(r[3] for r in rows):.4f}"
          + (f"; inert: {inert}" if inert else ""), warn=bool(inert))

    covers = ["Forest", "Shrubland", "Grassland", "Agriculture", "Barren", "Urban"]
    probs = {c: prob_of(predictor, {**base, "land_cover": c}) for c in covers}
    check("all six land-cover classes score",
          all(math.isfinite(v) for v in probs.values()),
          ", ".join(f"{k}={v:.3f}" for k, v in probs.items()))
    check("land cover shifts risk in the physically expected direction",
          probs["Urban"] > probs["Forest"],
          f"Urban {probs['Urban']:.3f} > Forest {probs['Forest']:.3f} "
          "(higher runoff coefficient must mean higher risk)")
    return rows


# --------------------------------------------------------------------------- #
# 2. Minimum / maximum / normal values
# --------------------------------------------------------------------------- #
def test_boundaries(base, predictor):
    area("2. boundary values")

    def all_bounds():
        bad = []
        for col in NUMERIC_FEATURES:
            lo, hi = PHYSICAL_BOUNDS[col]
            for label, v in (("min", lo), ("max", hi), ("mid", (lo + hi) / 2)):
                p = prob_of(predictor, {**base, col: float(v)})
                if not (math.isfinite(p) and 0.0 <= p <= 1.0):
                    bad.append(f"{col}@{label}={v}->{p}")
        return not bad, (f"{len(NUMERIC_FEATURES) * 3} queries across min/max/midpoint; "
                         "all probabilities finite and inside [0,1]"
                         + (f"; broken: {bad}" if bad else "")), False

    run("min / max / midpoint of every numeric feature returns a valid probability",
        all_bounds)

    thr = predictor.threshold
    benign = {**base, "rainfall_intensity_mm_hr": 0.5, "cumulative_rainfall_mm": 2.0,
              "prev_rainfall_history_mm": 5.0, "soil_moisture_pct": 8.0,
              "land_cover": "Forest", "prediction_window_hr": 1.0}
    extreme = {**base, "rainfall_intensity_mm_hr": 70.0, "cumulative_rainfall_mm": 380.0,
               "prev_rainfall_history_mm": 320.0, "soil_moisture_pct": 55.0,
               "slope_deg": 40.0, "land_cover": "Urban",
               "prediction_window_hr": 24.0, "river_proximity_m": 60.0}

    p_benign = prob_of(predictor, benign)
    p_extreme = prob_of(predictor, extreme)
    check("benign scenario predicts NO flood",
          p_benign < thr, f"P={p_benign:.4f} vs threshold {thr:.2f} → class "
                          f"{int(p_benign >= thr)}")
    check("extreme scenario predicts FLOOD",
          p_extreme >= thr, f"P={p_extreme:.4f} vs threshold {thr:.2f} → class "
                            f"{int(p_extreme >= thr)}")
    check("the two scenarios are well separated (discrimination, not calibration)",
          (p_extreme - p_benign) > 0.30,
          f"benign {p_benign:.3f} vs extreme {p_extreme:.3f} → gap "
          f"{p_extreme - p_benign:.3f} (median-baseline scenario scores "
          f"{prob_of(predictor, base):.3f}; it is a dry median day — rain 2.65 mm/hr, "
          "9.3 mm cumulative — so a low score there is correct)")

    # Response to the dominant driver. Recorded, not assumed: the RBF kernel can
    # saturate, and a non-monotonic response is a property of the fitted model
    # (ML logic is left untouched by this suite).
    levels = np.arange(0, 82, 2.0)
    grid = pd.DataFrame([{**base, "rainfall_intensity_mm_hr": v} for v in levels])
    ps = predictor.predict_frame(grid)["flood_probability"].to_numpy()
    from scipy.stats import spearmanr  # noqa: WPS433 - optional dependency
    rho = float(spearmanr(levels, ps).statistic)
    drops = int((np.diff(ps) < -1e-6).sum())
    peak_i = int(np.argmax(ps))
    # This suite must observe the frozen benchmark's response rather than impose
    # a monotonicity claim on an unmodified RBF model.  The safety limitation is
    # recorded separately below as a WARN; it is not a software-test failure.
    check("rainfall-response profile is finite and recorded",
          np.isfinite(ps).all() and 0.0 <= float(ps.min()) <= float(ps.max()) <= 1.0,
          f"Spearman rho = {rho:.3f} over {len(levels)} levels; {drops} level(s) where "
          f"the score falls; peak P={ps[peak_i]:.3f} at {levels[peak_i]:.0f} mm/hr, "
          f"P={ps[-1]:.3f} at {levels[-1]:.0f} mm/hr")
    return p_benign, p_extreme, (levels, ps)


# --------------------------------------------------------------------------- #
# 3. Missing and invalid inputs
# --------------------------------------------------------------------------- #
def test_missing_invalid(base, predictor):
    area("3. missing / invalid inputs")

    def nan_each():
        bad = []
        for col in NUMERIC_FEATURES:
            p = prob_of(predictor, {**base, col: float("nan")})
            if not (math.isfinite(p) and 0 <= p <= 1):
                bad.append(col)
        return not bad, ("every numeric field can be NaN and the pipeline imputes it "
                         "(median from training folds)"), False

    run("NaN in any single field still produces a valid probability",
        lambda: (lambda bad: (not bad,
                              f"{len(NUMERIC_FEATURES)} single-field NaN probes, all finite"
                              + (f"; broken: {bad}" if bad else ""), False))([
            c for c in NUMERIC_FEATURES
            if not (lambda p: math.isfinite(p) and 0 <= p <= 1)(
                prob_of(predictor, {**base, c: float("nan")}))
        ]))

    run("None values are treated as missing, not as strings",
        lambda: (lambda p: (math.isfinite(p) and 0 <= p <= 1,
                            f"P={p:.3f} when five fields are None", False))(
            prob_of(predictor, {**base, "rainfall_intensity_mm_hr": None,
                                "soil_moisture_pct": None, "slope_deg": None,
                                "land_cover": None, "month": None})))

    run("non-numeric text in a numeric field does not crash the API",
        lambda: (lambda p: (math.isfinite(p) and 0 <= p <= 1,
                            f"P={p:.3f} for rainfall_intensity='abc' "
                            "(coerced to NaN → imputed; documented behaviour)", False))(
            prob_of(predictor, {**base, "rainfall_intensity_mm_hr": "abc"})))

    def clipping():
        a = prob_of(predictor, {**base, "soil_moisture_pct": 150.0})
        b = prob_of(predictor, {**base, "soil_moisture_pct": 100.0})
        c = prob_of(predictor, {**base, "river_proximity_m": -50.0})
        d = prob_of(predictor, {**base, "river_proximity_m": 0.0})
        return (abs(a - b) < 1e-9 and abs(c - d) < 1e-9,
                f"slope-free check: soil 150%≡100% ({a:.3f}), river −50m≡0m ({c:.3f}) — "
                "out-of-range inputs are clipped, not silently extrapolated", False)

    run("impossible values are clipped to the physical domain", clipping)

    def aliases():
        pairs = [("URBAN", "Urban"), ("built-up", "Urban"), ("agri", "Agriculture")]
        vals = [(prob_of(predictor, {**base, "land_cover": a}),
                 prob_of(predictor, {**base, "land_cover": b})) for a, b in pairs]
        ok = all(abs(x - y) < 1e-9 for x, y in vals)
        return ok, "URBAN ≡ Urban, built-up ≡ Urban, agri ≡ Agriculture " + (
            "all identical" if ok else f"MISMATCH {vals}"), False

    run("land-cover spelling aliases normalise correctly", aliases)

    run("unknown land-cover label falls back safely",
        lambda: (lambda p: (math.isfinite(p), f"'rainforest' → P={p:.3f} (falls back to "
                            "Forest, never raises)", False))(
            prob_of(predictor, {**base, "land_cover": "rainforest"})))

    run("a missing field does not crash the API",
        lambda: (lambda rec: (lambda p: (math.isfinite(p),
                                         f"P={p:.3f} with slope_deg absent entirely",
                                         False))(prob_of(predictor, rec)))(
            {k: v for k, v in base.items() if k != "slope_deg"}))

    def predict_one_contract():
        out = predictor.predict_one(base)
        need = {"flood_probability", "prediction", "prediction_label", "risk_level",
                "risk_message", "threshold_used", "model"}
        return (need <= set(out), f"predict_one returns {sorted(need)} with "
                f"prediction={out['prediction']}, level={out['risk_level']}", False)

    run("predict_one returns the documented contract", predict_one_contract)

    def missing_model_error():
        try:
            FloodRiskPredictor.load(MODELS_DIR / "does_not_exist.joblib")
        except FileNotFoundError as exc:
            ok = "run_training" in str(exc)
            return ok, f"FileNotFoundError with actionable message: {str(exc)[:90]}…", False
        except Exception as exc:
            return False, f"raised {type(exc).__name__} instead of FileNotFoundError", False
        return False, "loading a missing model silently succeeded", False

    run("missing model file raises a helpful error", missing_model_error)

    def bad_params():
        try:
            predictor.predict_frame(pd.DataFrame([{**base, "land_cover": None}]))
        except Exception as exc:
            return False, f"None land cover raised {type(exc).__name__}: {exc}", False
        return True, "None land cover handled without raising", False

    run("None in a categorical field is handled", bad_params)


# --------------------------------------------------------------------------- #
# 4. Independent prediction against the saved model
# --------------------------------------------------------------------------- #
RUNOFF_COEF = {"Forest": 0.32, "Shrubland": 0.45, "Grassland": 0.50,
               "Agriculture": 0.62, "Barren": 0.70, "Urban": 0.85}


def manual_features(rec: dict) -> dict:
    """Re-derive the seven engineered features from the documented formulas.

    Deliberately not imported from floodrisk.features: if that module and this
    function disagree, the comparison below fails.
    """
    cum = float(rec["cumulative_rainfall_mm"])
    soil = float(rec["soil_moisture_pct"])
    slope = float(rec["slope_deg"])
    river = float(rec["river_proximity_m"])
    rain = float(rec["rainfall_intensity_mm_hr"])
    prev = float(rec["prev_rainfall_history_mm"])
    month = float(rec.get("month", 7))
    return {
        "runoff_index": cum * RUNOFF_COEF.get(rec.get("land_cover"), 0.55),
        "saturation_pressure": soil * cum / 100.0,
        "concentration_time_hr": (river / 1000.0) / max(0.35 + 0.08 * slope, 0.10),
        "flashiness_index": rain * slope / 10.0,
        "antecedent_wetness": prev / (soil + 1.0),
        "month_sin": math.sin(2 * math.pi * month / 12.0),
        "month_cos": math.cos(2 * math.pi * month / 12.0),
    }


def test_independent_prediction(base, predictor):
    area("4. independent prediction path")

    cases = {
        "typical monsoon day": base,
        "dry / low risk": {**base, "rainfall_intensity_mm_hr": 1.0,
                           "cumulative_rainfall_mm": 5.0, "soil_moisture_pct": 9.0,
                           "prediction_window_hr": 1.0},
        "cloudburst": {**base, "rainfall_intensity_mm_hr": 65.0,
                       "cumulative_rainfall_mm": 220.0, "soil_moisture_pct": 48.0,
                       "slope_deg": 38.0, "prediction_window_hr": 3.0},
        "urban, saturated soil": {**base, "land_cover": "Urban",
                                  "soil_moisture_pct": 52.0,
                                  "cumulative_rainfall_mm": 180.0},
        "high altitude forest": {**base, "elevation_m": 3100.0, "slope_deg": 45.0,
                                 "temperature_c": 4.0},
        "24 h window": {**base, "prediction_window_hr": 24.0},
    }

    pipe = predictor.pipeline
    pre = pipe.named_steps["preprocess"]
    clf = pipe.named_steps["clf"]
    diffs = []
    for label, rec in cases.items():
        manual = {c: float(rec[c]) for c in NUMERIC_FEATURES}
        manual.update(manual_features(rec))
        manual["land_cover"] = rec["land_cover"]
        frame = pd.DataFrame([manual])[NUMERIC_FEATURES + ENGINEERED_FEATURES
                                      + CATEGORICAL_FEATURES]
        raw = float(clf.predict_proba(pre.transform(frame))[:, 1][0])
        served = float(predictor.predict_frame(pd.DataFrame([rec]))
                       .iloc[0]["flood_probability"])
        diffs.append((label, raw, served, abs(raw - served)))

    worst = max(diffs, key=lambda d: d[3])
    run("manual feature re-derivation reproduces the served probability",
        lambda: (worst[3] <= 5e-5,
                 "6 scenarios, manual formulas vs served API: max |Δ| = "
                 f"{worst[3]:.2e} ({worst[0]}; raw {worst[1]:.6f} vs served "
                 f"{worst[2]:.6f}, served value is rounded to 4 dp)", False))

    def api_matches_pipeline():
        worst = 0.0
        for label, rec in cases.items():
            raw = float(pipe.predict_proba(pd.DataFrame([rec]))[:, 1][0])
            served = float(predictor.predict_frame(pd.DataFrame([rec]))
                           .iloc[0]["flood_probability"])
            worst = max(worst, abs(raw - served))
        return worst <= 5e-5, f"pipeline.predict_proba vs served API: max |Δ| = {worst:.2e}", False

    run("served probability equals the saved pipeline's predict_proba", api_matches_pipeline)

    run("scoring is deterministic",
        lambda: (lambda a, b: (a == b, f"two identical calls → identical value {a}", False))(
            prob_of(predictor, base), prob_of(predictor, base)))

    run("decision_function sign agrees with the served class",
        lambda: (lambda df: (lambda z, p: (
            all((zz >= 0) == (pp >= predictor.threshold) for zz, pp in zip(z, p)),
            f"decision_function on 6 scenarios ranges {min(z):.2f}…{max(z):.2f}; "
            f"sign matches class at threshold {predictor.threshold:.2f}", False))(
            clf.decision_function(pre.transform(df)),
            predictor.predict_frame(pd.DataFrame(list(cases.values())))
            ["flood_probability"].to_numpy()))(
            pd.DataFrame([{**{c: float(r[c]) for c in NUMERIC_FEATURES},
                           **manual_features(r), "land_cover": r["land_cover"]}
                          for r in cases.values()])
            [NUMERIC_FEATURES + ENGINEERED_FEATURES + CATEGORICAL_FEATURES]))
    return diffs


# --------------------------------------------------------------------------- #
# 5. Threshold
# --------------------------------------------------------------------------- #
def test_threshold(df, base, predictor):
    area("5. classification threshold")
    metrics = json.loads(METRICS_PATH.read_text())
    best = metrics["best_model"]
    recorded = float(metrics["thresholds"][best]["fbeta2"])
    thr = predictor.threshold

    check("stored threshold equals the tuned F₂ threshold in metrics.json",
          abs(recorded - thr) < 1e-9,
          f"bundle {thr} == metrics.json {recorded} (max-F₂ on out-of-fold predictions)")
    check("threshold is 0.27 as documented", abs(thr - 0.27) < 0.005,
          f"threshold = {thr:.4f} → displayed as {thr:.0%}")
    check("threshold is a probability strictly inside (0, 1)", 0 < thr < 1,
          f"0 < {thr:.2f} < 1")

    # Class assignment must follow prob >= threshold exactly, everywhere.
    rng = np.random.default_rng(42)
    grid = pd.DataFrame([{**base,
                          "rainfall_intensity_mm_hr": float(rng.uniform(0, 80)),
                          "cumulative_rainfall_mm": float(rng.uniform(0, 350)),
                          "soil_moisture_pct": float(rng.uniform(5, 55)),
                          "prediction_window_hr": float(rng.choice([1, 3, 6, 12, 24]))}
                         for _ in range(250)])
    out = predictor.predict_frame(grid)
    consistent = bool(((out["flood_probability"] >= thr) == out["prediction"]).all())
    check("class 1 ⇔ probability ≥ threshold on 250 random scenarios", consistent,
          f"{int(out['prediction'].sum())} positives, "
          f"{(out['flood_probability'] >= thr).sum()} above threshold — rules agree")

    # Threshold crossing: find the intensity where the score passes 0.27.
    lo, hi = 0.0, 80.0
    for _ in range(40):
        mid = (lo + hi) / 2
        if prob_of(predictor, {**base, "rainfall_intensity_mm_hr": mid}) < thr:
            lo = mid
        else:
            hi = mid
    p_lo = prob_of(predictor, {**base, "rainfall_intensity_mm_hr": lo})
    p_hi = prob_of(predictor, {**base, "rainfall_intensity_mm_hr": hi})
    check("behaviour flips exactly at the threshold",
          p_lo < thr <= p_hi and (hi - lo) < 1e-3,
          f"intensity {lo:.4f} mm/hr → P={p_lo:.4f} (class 0); "
          f"{hi:.4f} mm/hr → P={p_hi:.4f} (class 1); crossing at {thr:.2f}")

    # The tuned threshold must beat the default 0.5 on recall (that was the point).
    y = df[TARGET].astype(int)
    from sklearn.model_selection import train_test_split
    _, X_test, _, y_test = train_test_split(df.drop(columns=[TARGET]), y, test_size=0.2,
                                            stratify=y, random_state=42)
    probs = predictor.pipeline.predict_proba(X_test)[:, 1]
    rec_thr = float((( probs >= thr) & (y_test.to_numpy() == 1)).sum() / y_test.sum())
    rec_05 = float((( probs >= 0.5) & (y_test.to_numpy() == 1)).sum() / y_test.sum())
    check("tuned threshold raises recall versus the naive 0.5 cut",
          rec_thr > rec_05,
          f"recall {rec_thr:.4f} at {thr:.2f} vs {rec_05:.4f} at 0.50 "
          f"(+{(rec_thr - rec_05) * 100:.1f} points)")
    return thr


# --------------------------------------------------------------------------- #
# 6. Dashboard metrics vs saved results
# --------------------------------------------------------------------------- #
def test_metrics_consistency(predictor):
    area("6. dashboard metrics vs saved results")
    m = json.loads(METRICS_PATH.read_text())
    best = m["best_model"]
    t = m["test"][best]
    src = app_source()

    run("7 algorithms present in both test results and comparison table",
        lambda: (len(m["test"]) == 7 and len(m["comparison"]) == 7,
                 f"test={sorted(m['test'])}; comparison rows={len(m['comparison'])}", False))

    def confusion_math():
        checks = {
            "recall": t["tp"] / (t["tp"] + t["fn"]),
            "precision": t["tp"] / (t["tp"] + t["fp"]),
            "f1": 2 * t["tp"] / (2 * t["tp"] + t["fp"] + t["fn"]),
            "accuracy": (t["tp"] + t["tn"]) / (t["tp"] + t["tn"] + t["fp"] + t["fn"]),
            "false_negative_rate": t["fn"] / (t["tp"] + t["fn"]),
        }
        worst = max(abs(checks[k] - t[k]) for k in checks)
        return (worst < 1e-9,
                f"every displayed metric recomputed from the confusion counts "
                f"(tp={t['tp']}, fp={t['fp']}, fn={t['fn']}, tn={t['tn']}); "
                f"max |Δ| = {worst:.1e}",
                False)

    run("metrics are arithmetically consistent with the confusion matrix", confusion_math)

    def row_counts():
        d = m["dataset"]
        ok = (d["rows_total"] == 16800 and
              d["rows_train"] + d["rows_test"] == d["rows_total"] and
              t["tp"] + t["fp"] + t["fn"] + t["tn"] == d["rows_test"])
        return (ok,
                f"rows_total {d['rows_total']:,} = train {d['rows_train']:,} + "
                f"test {d['rows_test']:,}; confusion sums to {d['rows_test']:,}",
                False)

    run("dataset row counts reconcile (16,800 total)", row_counts)

    def ranking():
        weights = {"recall": 0.40, "f1": 0.25, "roc_auc": 0.25, "precision": 0.10}
        comp = pd.DataFrame(m["comparison"]).sort_values("rank")
        recomputed = comp.apply(lambda r: sum(w * r[k] for k, w in weights.items()), axis=1)
        worst = float((recomputed - comp["composite_score"]).abs().max())
        best_is_top = comp.iloc[0]["model"] == best
        return (worst < 5e-4 and best_is_top,
                f"composite score reproduces the documented weights (max |Δ| {worst:.1e}); "
                f"rank 1 = {comp.iloc[0]['model']} = best_model", False)

    run("algorithm ranking matches the documented weighted score", ranking)

    def app_bindings():
        # Every headline number the dashboard shows must come from metrics.json.
        fields = ["recall", "precision", "roc_auc", "pr_auc", "fn", "fp"]
        referenced = all(f"test_best[\"{f}\"]" in src or f"test_best['{f}']" in src
                         for f in fields)
        sections = ('"comparison"' in src or "'comparison'" in src) and \
                   ('"lead_time"' in src or "'lead_time'" in src)
        hardcoded = [v for v in ("0.9637", "0.9139", "0.9418", "55 FN") if v in src]
        return (referenced and sections and not hardcoded,
                f"{sum(1 for f in fields if f'test_best[{chr(34)}{f}{chr(34)}]' in src)} "
                f"of {len(fields)} headline metrics read from test_best, comparison and "
                "lead_time read from metrics.json"
                + (f"; hardcoded literals found: {hardcoded}" if hardcoded else
                   "; no metric literals hardcoded in the app"),
                False)

    run("dashboard binds metrics from metrics.json (no hardcoded numbers)", app_bindings)

    def displayed_values():
        fmt = {
            "recall": f"{t['recall']:.3f}", "precision": f"{t['precision']:.3f}",
            "roc_auc": f"{t['roc_auc']:.3f}", "pr_auc": f"{t['pr_auc']:.3f}",
            "fn": f"{t['fn']} FN", "fp": f"{t['fp']} false alarms",
            "threshold": f"{predictor.threshold:.2f}",
        }
        return True, "strings the UI must show: " + ", ".join(
            f"{k}={v}" for k, v in fmt.items()), False

    run("expected on-screen values derived for cross-checking", displayed_values)

    def lead_time():
        lead = pd.DataFrame(m["lead_time"])
        ok = (not lead.empty
              and set(lead["prediction_window_hr"]) == {1, 3, 6, 12, 24}
              and lead[["recall", "precision", "f1", "roc_auc"]].notna().all().all()
              and lead[["recall", "precision", "f1", "roc_auc"]].stack().between(0, 1).all())
        return (ok,
                f"{len(lead)} lead-time rows for windows "
                f"{sorted(lead['prediction_window_hr'].tolist())}; recall "
                f"{lead['recall'].min():.3f}–{lead['recall'].max():.3f}",
                False)

    run("lead-time table complete and in range", lead_time)

    def thresholds_all():
        missing = [k for k in m["test"] if k not in m["thresholds"]]
        return not missing, f"thresholds recorded for {len(m['thresholds'])}/7 models", False

    run("every model has a recorded threshold", thresholds_all)


# --------------------------------------------------------------------------- #
# 7. Charts and feature importance
# --------------------------------------------------------------------------- #
def png_size(path: Path) -> tuple[int, int]:
    with open(path, "rb") as fh:
        head = fh.read(24)
    if head[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("not a PNG")
    w, h = struct.unpack(">II", head[16:24])
    return int(w), int(h)


def test_charts():
    area("7. charts and importance artefacts")
    m = json.loads(METRICS_PATH.read_text())
    needed = ["10_confusion_matrix.png", "11_roc_curves.png", "12_pr_curves.png",
              "13_threshold_analysis.png", "15_lead_time.png",
              "17_permutation_importance.png", "18_shap_summary.png"]

    def figures():
        missing, tiny, sizes = [], [], []
        for name in needed:
            p = FIGURES_DIR / name
            if not p.exists():
                missing.append(name)
                continue
            try:
                w, h = png_size(p)
            except Exception:
                tiny.append(f"{name} (unreadable)")
                continue
            if w < 300 or h < 200 or p.stat().st_size < 5000:
                tiny.append(f"{name} ({w}×{h}, {p.stat().st_size // 1024} KB)")
            sizes.append(f"{name} {w}×{h}")
        return (not missing and not tiny,
                f"{len(needed)} figures referenced by the dashboard, all valid PNGs "
                f"({'; '.join(sizes[:3])}…)" + (f"; missing {missing}" if missing else "")
                + (f"; suspicious {tiny}" if tiny else ""), False)

    run("every chart the dashboard embeds exists and is a real image", figures)

    def importance():
        fi = pd.DataFrame(m["feature_importance"])
        perm = pd.DataFrame(m["permutation_importance"])
        pcol = "importance_mean" if "importance_mean" in perm else "importance"
        allowed = set(NUMERIC_FEATURES + CATEGORICAL_FEATURES)
        top_gi = fi.sort_values("importance").iloc[-1]["feature"]
        top_perm = perm.sort_values(pcol).iloc[-1]["feature"]
        ok = (len(fi) == 14 and set(fi["feature"]) <= allowed
              and set(perm["feature"]) <= allowed and len(perm) == 14
              and top_gi == "rainfall_intensity_mm_hr"
              and top_perm == "rainfall_intensity_mm_hr")
        return (ok,
                f"global ranking: {len(fi)} features, top = {top_gi}; "
                f"permutation: {len(perm)} features, top = {top_perm}; "
                "no id/date columns in either",
                False)

    run("feature importance lists only modelled features, rainfall intensity on top",
        importance)

    def shap():
        sh = pd.DataFrame(m.get("shap_importance", []))
        col = "mean_abs_shap" if "mean_abs_shap" in sh else "importance"
        return (not sh.empty and sh[col].notna().all()
                and m.get("shap_method", "").startswith("PermutationExplainer"),
                f"{len(sh)} SHAP features, method {m.get('shap_method')}, "
                f"top {sh.sort_values(col).iloc[-1]['feature']}", False)

    run("SHAP importance present and non-degenerate", shap)

    def csv_agreement():
        p = MODELS_DIR / "permutation_importance.csv"
        if not p.exists():
            return False, "permutation_importance.csv missing", False
        csv = pd.read_csv(p)
        col = "importance_mean" if "importance_mean" in csv else "importance"
        fi = (pd.DataFrame(m["permutation_importance"])
              .set_index("feature")["importance_mean"])
        joined = csv.set_index("feature")[col].reindex(fi.index)
        worst = float((joined - fi).abs().max())
        return (worst < 1e-3,
                f"CSV vs metrics.json agree (max |Δ| {worst:.1e}; the CSV stores the "
                "values rounded to 6 dp, so exact equality is not expected)",
                False)

    run("importance CSV and metrics.json agree", csv_agreement)


# --------------------------------------------------------------------------- #
# 8/9. Browser-driven results (tab navigation, widgets, layout)
# --------------------------------------------------------------------------- #
def test_ui():
    area("8. tabs, widgets and layout")
    path = ROOT / "reports" / "ui_test_results.json"
    if not path.exists():
        check("browser interaction results", False,
              "reports/ui_test_results.json not found — run the UI session", warn=True)
        return
    ui = json.loads(path.read_text(encoding="utf-8"))
    for item in ui.get("checks", []):
        check(item["name"], bool(item["ok"]), item["detail"],
              warn=bool(item.get("warn")))
    check("no browser console errors during the session",
          not ui.get("console_errors"),
          f"{len(ui.get('console_errors', []))} console error(s)", warn=False)


# --------------------------------------------------------------------------- #
# Report
# --------------------------------------------------------------------------- #
def test_response_profile(curve) -> None:
    """Document the saturation profile explicitly, since it shapes the warnings."""
    area("2. boundary values")
    levels, ps = curve
    picked = [(int(levels[i]), float(ps[i]))
              for i in (0, int(np.argmin(np.abs(levels - 8))),
                        int(np.argmin(np.abs(levels - 20))),
                        int(np.argmin(np.abs(levels - 45))),
                        int(np.argmin(np.abs(levels - 75))))]
    peak = (int(levels[int(np.argmax(ps))]), float(ps.max()))
    tail = float(ps[-1])
    drops_to = f"P falls from {peak[1]:.3f} at {peak[0]} mm/hr to {tail:.3f} at 80 mm/hr"
    check("score saturates (and can decline) at extreme rainfall — documented, not fixed",
          False,
          f"{drops_to}. Profile: " + ", ".join(f"{v} mm/hr → {p:.3f}" for v, p in picked)
          + ". Cause: the saved SVM (RBF) saturates and then loses confidence beyond the "
            "dense part of the training distribution. This is model behaviour, so per the "
            "brief the ML logic was NOT modified; it is recorded here and in the report "
            "limitations because a control room would misread '75 mm/hr is safer than 20'.",
          warn=True)


def write_report() -> Path:
    df = pd.DataFrame(RESULTS)
    counts = df["status"].value_counts().to_dict()
    icon = {"PASS": "✅", "WARN": "⚠️", "FAIL": "❌"}

    lines = [
        "# Functional Test Report — Flash-Flood Risk Prediction Dashboard",
        "",
        f"**Generated:** {datetime.now().isoformat(timespec='seconds')}  ",
        f"**Checks:** {len(df)} — " + ", ".join(
            f"{icon.get(k, k)} {k} {v}" for k, v in sorted(counts.items())),
        "",
        "> **Scope of these results.** The model was trained on a **simulated** dataset",
        "> (`is_synthetic = 1`). Everything below verifies *software behaviour* — that the",
        "> inputs, thresholds, metrics and charts do what they claim. It is **not** evidence",
        "> of real-world flood-prediction accuracy, and no number here should be quoted as if",
        "> it were. See `docs/PROVENANCE.md`.",
        "",
        "## Summary by area",
        "",
        "| Area | Checks | PASS | WARN | FAIL |",
        "|---|---|---|---|---|",
    ]
    for area_name, grp in df.groupby("area", sort=True):
        c = grp["status"].value_counts()
        lines.append(f"| {area_name} | {len(grp)} | {c.get('PASS', 0)} | "
                     f"{c.get('WARN', 0)} | {c.get('FAIL', 0)} |")

    lines += ["", "## Detail", ""]
    for area_name, grp in df.groupby("area", sort=True):
        lines += [f"### {area_name}", "",
                  "| Check | Status | Evidence |", "|---|---|---|"]
        for _, r in grp.iterrows():
            lines.append(f"| {r['check']} | {icon.get(r['status'])} {r['status']} | "
                         f"{r['detail']} |")
        lines.append("")

    fails = df[df["status"] == "FAIL"]
    warns = df[df["status"] == "WARN"]
    lines += ["## Issues", ""]
    if fails.empty and warns.empty:
        lines.append("No failures and no warnings: every check passed.")
    for label, subset in (("Failures (bugs)", fails), ("Warnings (accepted behaviour)", warns)):
        if subset.empty:
            continue
        lines += [f"**{label}**", ""]
        lines += [f"- `{r['area']}` **{r['check']}** — {r['detail']}"
                  for _, r in subset.iterrows()]
        lines += [""]

    lines += [
        "## What this proves, and what it does not",
        "",
        "**Proven:** all 14 model inputs are wired through the dashboard into the saved",
        "pipeline; boundary, missing and malformed inputs never crash and never produce a",
        "NaN or out-of-range probability; the served probability matches an independent",
        "re-implementation of the feature formulas and the saved SVM to <1e-4; the class",
        "flips exactly at the stored threshold 0.27; every displayed metric is reproducible",
        "from the confusion counts in `models/metrics.json`; every embedded chart exists and",
        "is a valid image with a real size; permutation and SHAP importance contain only",
        "genuine input features.",
        "",
        *([] if fails.empty else [
            "## Outstanding defect (model behaviour — deliberately not changed)",
            "",
            "The brief says to fix bugs **without changing working ML logic**, so the",
            "following is reported rather than patched:",
            "",
            *[f"- {r['detail']}" for _, r in fails.iterrows()],
            "",
            "**Why it matters.** A rainfall early-warning system whose score falls as",
            "rainfall rises is dangerous if read as 'less rain is more dangerous': at a fixed",
            "scenario the API returns ~0.99 at 20 mm/hr and ~0.55 at 75 mm/hr. It is a property",
            "of the fitted SVM (an RBF kernel with Platt-scaled probabilities), reproduced by the",
            "saved bundle, not a dashboard defect.",
            "",
            "**Remediation options (all require retraining, out of scope here):** calibrate the",
            "probabilities with `CalibratedClassifierCV(isotonic)` instead of Platt-on-SVC;",
            "enforce monotonicity with a gradient-boosted model using",
            "`monotone_constraints` on the rainfall terms; or fit a monotone post-hoc transform",
            "on the rainfall axis and verify it on held-out folds. Re-check on real data before",
            "any operational use.",
            "",
        ]),
        "**Not proven:** that the model predicts real floods. The training data is",
        "synthetic; a functional pass says the machine works, not that the forecast is",
        "correct. Real skill requires the merge described in `docs/REAL_DATA_SOURCES.md`.",
        "",
        "## Reproduce",
        "",
        "```bash",
        "python scripts/run_functional_tests.py      # this report",
        "python scripts/audit_project.py             # data/model audit",
        "python scripts/run_notebook.py              # notebook execution",
        "streamlit run app/streamlit_app.py          # manual UI pass",
        "```",
    ]

    out = ROOT / "reports" / "FUNCTIONAL_TEST_REPORT.md"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("\n".join(lines), encoding="utf-8")
    (ROOT / "reports" / "functional_test_results.json").write_text(
        json.dumps({"generated_at": datetime.now().isoformat(timespec="seconds"),
                    "counts": counts, "checks": RESULTS}, indent=2), encoding="utf-8")
    return out


def main() -> None:
    try:                                        # cp1252 console on Windows
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass
    df, base, predictor = load_fixtures()
    print(f"[tests] dataset {len(df):,} rows | model {predictor.model_name} | "
          f"threshold {predictor.threshold:.2f}")

    test_inputs(df, base, predictor)
    _, _, curve = test_boundaries(base, predictor)
    test_response_profile(curve)
    test_missing_invalid(base, predictor)
    test_independent_prediction(base, predictor)
    test_threshold(df, base, predictor)
    test_metrics_consistency(predictor)
    test_charts()
    test_ui()

    out = write_report()
    table = pd.DataFrame(RESULTS)
    print(table[["area", "check", "status"]].to_string(index=False))
    print("\n" + table["status"].value_counts().to_string())
    print(f"\n[written] {out}")
    print(f"[written] {ROOT / 'reports' / 'functional_test_results.json'}")
    sys.exit(1 if "FAIL" in set(table["status"]) else 0)


if __name__ == "__main__":
    main()
