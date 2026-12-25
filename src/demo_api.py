"""Local OULAD demo. The browser supplies filters or a synthetic scenario, never outcomes."""
from functools import lru_cache
import json

import joblib
import numpy as np
import pandas as pd
from starlette.applications import Starlette
from starlette.concurrency import run_in_threadpool
from starlette.responses import JSONResponse
from starlette.routing import Route

from src.clustering_analysis import load_week
from src.config import ARTIFACTS_DIR, DATA_RAW_DIR, DEMO_DIR, HORIZON_WEEKS, KEY_COLS
from src.explainability import contributions
from src.export_demo_data import top_five
from src.fairness_study import ATTRS
from src.features import (_add_peer_relative_features, _build_assessment_features,
                          _build_vle_features)
from src.metrics import fairness_aware_capacity_flags, group_fairness_audit
from src.models import columns_for


def number(value, lo, hi, integer=True):
    types = (int,) if integer else (int, float)
    if type(value) not in types or not lo <= value <= hi:
        raise ValueError("Tham số nằm ngoài giới hạn")
    return value


@lru_cache(maxsize=4)
def cohort(week):
    return json.loads((DEMO_DIR / f"cohort_w{week:02d}.json").read_text("utf8"))


def allocate(week, term, module, budget, mode, attr, alpha):
    if term not in ("2014B", "2014J") or attr not in ATTRS or mode not in (
            "unconstrained", "equal_opportunity", "demographic_parity"):
        raise ValueError("Bộ lọc không hợp lệ")
    number(budget, 10, 30)
    number(alpha, 0, 1, False)
    data = cohort(week)
    ids, scores, groups, y = [], [], [], []
    for s in data["students"]:
        if s["term"] != term:
            continue
        items = [c for c in s["courses"] if module in ("all", c["module"])]
        if not items:
            continue
        ids.append(s["id"])
        scores.append(max(c["score"] for c in items))
        groups.append(s["groups"][attr])
        y.append(max(c["y"] for c in items))
    if not ids:
        raise ValueError("Không có lớp phù hợp")
    flags = fairness_aware_capacity_flags(np.array(scores), groups, budget / 100,
                                         0 if mode == "unconstrained" else alpha,
                                         mode, data["group_base_rates"][attr])
    _, audit = group_fairness_audit(y, scores, flags, groups, min_group_size=1)
    return dict(ids=[key for key, flag in zip(ids, flags) if flag],
                precision=audit["overall_precision"], recall=audit["overall_recall"],
                tpr=audit["equal_opportunity_diff"], dp=audit["demographic_parity_diff"])


@lru_cache(maxsize=4)
def reference(week):
    def course(frame):
        return frame[(frame.code_module == "DDD") & (frame.code_presentation == "2013B")]
    peers = course(load_week(week))
    tasks = course(pd.read_csv(DATA_RAW_DIR / "assessments.csv", na_values=["?"]))
    tasks = tasks[(tasks.assessment_type != "Exam") & (tasks.date <= week*7)].sort_values("date")
    sites = course(pd.read_csv(DATA_RAW_DIR / "vle.csv"))
    model = joblib.load(ARTIFACTS_DIR / f"model_week{week:02d}.joblib")
    return peers, tasks, sites, model


def simulate(week, clicks, submitted, grade, days):
    """Generate consistent toy activity logs on a fixed 2013 reference course."""
    number(clicks, 0, 2000)
    number(grade, 0, 100, False)
    number(days, 0, 28)
    if (days < 14) != (clicks > 0):
        raise ValueError("Lượt nhấp và số ngày không tương tác mâu thuẫn")
    peers, tasks, sites, model = reference(week)
    number(submitted, 0, len(tasks))
    cutoff = 7 * week
    base = peers.iloc[[0]].copy().reset_index(drop=True)
    for col in ("gender", "region", "highest_education", "imd_band", "age_band", "disability",
                "studied_credits", "num_of_prev_attempts", "date_registration"):
        base[col] = peers[col].mode().iloc[0]
    base["id_student"] = -1
    base["is_late_registration"] = (base.date_registration > 0).astype(int)
    keys = base[list(KEY_COLS)]
    chosen = tasks.iloc[:submitted]
    submissions = pd.DataFrame(dict(id_assessment=chosen.id_assessment, id_student=-1,
                                    date_submitted=chosen.date, score=float(grade)))
    assess = _build_assessment_features(keys, tasks, submissions, cutoff)
    # Earlier history is fixed at six clicks every two days, ending before the recent window.
    end = cutoff - max(days, 14)
    events = [(d, 6) for d in range(end, -1, -2)]
    if clicks:
        n = min(14-days, clicks)
        events.extend((cutoff-days-j, clicks//n + int(j < clicks % n)) for j in range(n))
    log = pd.DataFrame(events, columns=["date", "sum_click"])
    for key in KEY_COLS:
        log[key] = keys[key].iloc[0]
    log["id_site"] = np.resize(sites.id_site.to_numpy(), len(events))
    vle = _build_vle_features(keys, sites, log, week, cutoff)
    for block, prefix in ((vle, "vle_"), (assess, "assess_")):
        for col in base.filter(regex="^" + prefix):
            base[col] = block[col] if col in block else 0.
    # Recompute class-relative ranks with this synthetic student added.
    row = _add_peer_relative_features(pd.concat([peers, base], ignore_index=True)).tail(1)
    score = model.predict_proba(row[columns_for(row, "M4")])[:, 1]
    effects, _ = contributions(week, row, score, pipeline=model)
    return dict(score=float(score[0]), reasons=top_five(effects)[0], due=len(tasks))


async def endpoint(request):
    if request.headers.get("content-type", "").split(";")[0] != "application/json":
        return JSONResponse({"error": "Cần dữ liệu JSON"}, status_code=415)
    try:
        body = await request.json()
        if not isinstance(body, dict) or type(body.get("week")) is not int or body["week"] not in HORIZON_WEEKS:
            raise ValueError("Mốc tuần không hợp lệ")
        fn = simulate if request.url.path == "/api/predict" else allocate
        result = await run_in_threadpool(fn, **body)
        return JSONResponse(result)
    except (ValueError, TypeError):
        return JSONResponse({"error": "Kiểm tra lại tham số đầu vào"}, status_code=422)


async def health(request):
    return JSONResponse({"ready": True})


app = Starlette(routes=[Route("/api/allocate", endpoint, methods=["POST"]),
                        Route("/api/predict", endpoint, methods=["POST"]),
                        Route("/api/health", health)])
if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="127.0.0.1", port=8015)
