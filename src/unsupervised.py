"""Unsupervised student behavior clustering (PCA + K-Means, aligned with ML_Ch07 & ML_Ch08).

All transformers (Imputer, StandardScaler, PCA, KMeans) are fitted strictly on the training
cohort to prevent any data leakage into validation or test sets.
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.decomposition import PCA
from sklearn.impute import SimpleImputer
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

from src.config import RANDOM_SEED

BEHAVIOR_CLUSTER_FEATURES = (
    "vle_total_clicks",
    "vle_active_days",
    "vle_unique_sites",
    "vle_days_since_last_click",
    "vle_clicks_last14",
    "vle_click_ratio_last14_prev14",
    "vle_active_weeks_ratio",
    "vle_trailing_zero_weeks",
    "vle_weekly_slope",
    "assess_submission_rate",
    "assess_n_missed_due",
    "assess_mean_score",
)


@dataclass
class BehavioralClusterer:
    """PCA + K-Means behavioral segmentation fitted strictly on training data."""

    n_clusters: int = 4
    pca_variance: float = 0.90
    seed: int = RANDOM_SEED

    def __post_init__(self) -> None:
        self.imputer = SimpleImputer(strategy="median")
        self.scaler = StandardScaler()
        self.pca = PCA(n_components=self.pca_variance, random_state=self.seed)
        self.kmeans: KMeans | None = None
        self.feature_cols: list[str] = []
        self.cluster_order_: list[int] = []
        self.silhouette_train_: float = 0.0

    def _prepare_matrix(self, df: pd.DataFrame, fit: bool) -> np.ndarray:
        cols = [c for c in BEHAVIOR_CLUSTER_FEATURES if c in df.columns]
        if fit:
            self.feature_cols = cols
        X = df[self.feature_cols].to_numpy(dtype=float, copy=True)
        # Apply log1p to heavy-tailed click count features for cleaner spherical clusters.
        for idx, col in enumerate(self.feature_cols):
            if "clicks" in col and "ratio" not in col:
                X[:, idx] = np.log1p(np.maximum(X[:, idx], 0.0))
        if fit:
            X = self.imputer.fit_transform(X)
            X = self.scaler.fit_transform(X)
            X = self.pca.fit_transform(X)
        else:
            X = self.imputer.transform(X)
            X = self.scaler.transform(X)
            X = self.pca.transform(X)
        return X

    def select_k_and_fit(
        self,
        train_df: pd.DataFrame,
        k_candidates: tuple[int, ...] = (3, 4, 5, 6),
        silhouette_sample: int = 5000,
    ) -> pd.DataFrame:
        """Evaluate candidate k values on train_df by Silhouette Score and fit best KMeans."""
        Z = self._prepare_matrix(train_df, fit=True)
        rows = []
        best_k = self.n_clusters
        best_score = -1.0
        best_model: KMeans | None = None

        for k in k_candidates:
            km = KMeans(n_clusters=k, n_init=20, random_state=self.seed)
            labels = km.fit_predict(Z)
            sample_n = min(silhouette_sample, len(Z))
            sil = float(
                silhouette_score(Z, labels, sample_size=sample_n, random_state=self.seed)
            )
            rows.append(
                {
                    "k": k,
                    "inertia": float(km.inertia_),
                    "silhouette": round(sil, 4),
                    "pca_n_components": int(Z.shape[1]),
                    "pca_explained_var": round(float(self.pca.explained_variance_ratio_.sum()), 4),
                }
            )
            if sil > best_score:
                best_score = sil
                best_k = k
                best_model = km

        self.n_clusters = best_k
        self.kmeans = best_model
        self.silhouette_train_ = best_score

        # Sort cluster IDs by ascending mean engagement (vle_total_clicks) for interpretability.
        assert self.kmeans is not None
        raw_labels = self.kmeans.predict(Z)
        means = (
            pd.Series(train_df["vle_total_clicks"].to_numpy())
            .groupby(raw_labels)
            .mean()
            .sort_values()
        )
        self.cluster_order_ = [int(c) for c in means.index.tolist()]
        return pd.DataFrame(rows)

    def fit(self, train_df: pd.DataFrame) -> "BehavioralClusterer":
        """Fit PCA + K-Means with fixed self.n_clusters on train_df."""
        Z = self._prepare_matrix(train_df, fit=True)
        self.kmeans = KMeans(n_clusters=self.n_clusters, n_init=20, random_state=self.seed)
        raw_labels = self.kmeans.fit_predict(Z)
        sample_n = min(5000, len(Z))
        self.silhouette_train_ = float(
            silhouette_score(Z, raw_labels, sample_size=sample_n, random_state=self.seed)
        )
        means = (
            pd.Series(train_df["vle_total_clicks"].to_numpy())
            .groupby(raw_labels)
            .mean()
            .sort_values()
        )
        self.cluster_order_ = [int(c) for c in means.index.tolist()]
        return self

    def transform_features(self, df: pd.DataFrame) -> pd.DataFrame:
        """Return PCA coordinates, ordered cluster ID, and centroid distances."""
        if self.kmeans is None:
            raise RuntimeError("BehavioralClusterer must be fitted before transform_features.")
        Z = self._prepare_matrix(df, fit=False)
        raw_labels = self.kmeans.predict(Z)
        remap = {old: new for new, old in enumerate(self.cluster_order_)}
        ordered_labels = np.array([remap[int(c)] for c in raw_labels], dtype=int)
        dists = self.kmeans.transform(Z)[:, self.cluster_order_]

        out = pd.DataFrame(index=df.index)
        out["unsup_cluster_id"] = ordered_labels
        for j in range(min(3, Z.shape[1])):
            out[f"unsup_pca_{j + 1}"] = Z[:, j]
        for j in range(dists.shape[1]):
            out[f"unsup_dist_c{j}"] = dists[:, j]
        return out

    def profile_clusters(self, df: pd.DataFrame) -> pd.DataFrame:
        """Summarize behavioral profile and observed at-risk rate per ordered cluster."""
        feats = self.transform_features(df)
        tmp = df.copy()
        tmp["cluster"] = feats["unsup_cluster_id"]
        profile = (
            tmp.groupby("cluster", as_index=False)
            .agg(
                n_students=("id_student", "count"),
                at_risk_rate=("at_risk", "mean"),
                withdrawn_rate=("withdrawn_only", "mean"),
                mean_clicks=("vle_total_clicks", "mean"),
                mean_active_days=("vle_active_days", "mean"),
                mean_days_since_last=("vle_days_since_last_click", "mean"),
                mean_sub_rate=("assess_submission_rate", "mean"),
                mean_score=("assess_mean_score", "mean"),
            )
            .sort_values("cluster")
        )
        profile["share_pct"] = (profile["n_students"] / len(tmp) * 100.0).round(2)
        for col in (
            "at_risk_rate",
            "withdrawn_rate",
            "mean_clicks",
            "mean_active_days",
            "mean_days_since_last",
            "mean_sub_rate",
            "mean_score",
        ):
            profile[col] = profile[col].round(3)
        return profile
