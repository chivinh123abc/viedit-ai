"""Select behavioral clusters on 2013 and describe their transfer to 2014."""
import joblib
import pandas as pd
from threadpoolctl import threadpool_limits

from src.config import ARTIFACTS_DIR, DATA_PROCESSED_DIR, HORIZON_WEEKS, TABLES_DIR, ensure_directories
from src.unsupervised import BehavioralClusterer


def load_week(week):
    df = pd.read_parquet(DATA_PROCESSED_DIR / f"oulad_week{week:02d}.parquet")
    cutoff = week * 7
    if not df["date_registration"].le(cutoff).all() or df["date_unregistration"].le(cutoff).any():
        raise ValueError("Rebuild cohort with python -m src.features")
    if not df["cutoff_day"].eq(cutoff).all():
        raise ValueError("Cutoff mismatch")
    return df


def cluster_week(train, test, week):
    clusterer = BehavioralClusterer()
    selection = clusterer.select_k_and_fit(train)
    selection.insert(0, "week", week)
    selection["selected"] = selection["k"].eq(clusterer.n_clusters)
    profiles = []
    for split, df in (("train_2013", train), ("test_2014", test)):
        frame = clusterer.profile_clusters(df).rename(columns={"n_students": "n_enrollments"})
        labels = clusterer.transform_features(df)["unsup_cluster_id"]
        by_cluster = df.groupby(labels)
        frame["unique_students"] = frame["cluster"].map(by_cluster["id_student"].nunique())
        frame["at_risk_count"] = frame["cluster"].map(by_cluster["at_risk"].sum())
        frame["at_risk_rate"] = frame["at_risk_count"] / frame["n_enrollments"]
        frame["median_clicks_last14"] = frame["cluster"].map(by_cluster["vle_clicks_last14"].median())
        frame["median_clicks_prev14"] = frame["cluster"].map(by_cluster["vle_clicks_prev14"].median())
        profiles.append(frame.assign(week=week, split=split))

    # Cluster IDs are ordered by total clicks on the training split.
    names = {0: "Ít hoạt động gần đây", clusterer.n_clusters - 1: "Tương tác cao"}
    for row in profiles[0].itertuples():
        if row.cluster not in names:
            rising = row.median_clicks_prev14 == 0 and row.median_clicks_last14 > 0
            names[row.cluster] = "Lượt nhấp tăng mạnh" if rising else "Tương tác vừa"
    result = pd.concat(profiles)
    result["profile"] = result["cluster"].map(names)
    result.to_csv(TABLES_DIR / f"clustering_profiles_w{week:02d}.csv", index=False, encoding="utf-8-sig")
    joblib.dump(clusterer, ARTIFACTS_DIR / f"cluster_week{week:02d}.joblib")
    return selection


def main():
    ensure_directories()
    tables = []
    with threadpool_limits(limits=2):
        for week in HORIZON_WEEKS:
            df = load_week(week)
            table = cluster_week(df[df.split == "train_2013"], df[df.split == "test_2014"], week)
            print(table[table.selected].to_string(index=False), flush=True)
            tables.append(table)
    pd.concat(tables).to_csv(TABLES_DIR / "clustering_k_selection.csv", index=False)


if __name__ == "__main__":
    main()
