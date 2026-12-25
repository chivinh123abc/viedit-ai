"""Shared feature definitions and estimators for OULAD experiments."""
import numpy as np
import pandas as pd
from catboost import CatBoostClassifier
from lightgbm import LGBMClassifier
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GroupKFold, GroupShuffleSplit
from sklearn.metrics import average_precision_score
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import Pipeline, make_pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from sklearn.svm import LinearSVC
from sklearn.tree import DecisionTreeClassifier
from xgboost import XGBClassifier

from src.config import RANDOM_SEED
from src.features import DEMO_REG_CATEGORICALS, get_feature_groups
from src.unsupervised import BehavioralClusterer

FAMILIES = ("LR", "DT", "RF", "SVM", "LightGBM", "XGBoost", "CatBoost", "MLP")
STAGES = {
    "M1": ("demo_reg",),
    "M2": ("demo_reg", "assessments"),
    "M3": ("demo_reg", "assessments", "vle"),
    "M4": ("demo_reg", "assessments", "vle", "peer_relative"),
}
STAGES["M5"] = STAGES["M4"]  # Add the learned transformation inside the pipeline.


def columns_for(frame, stage):
    groups = get_feature_groups(frame)
    return [c for group in STAGES[stage] for c in groups[group]]


class ClusterFeatures(TransformerMixin, BaseEstimator):
    """Learn the extra M5 features on each fitting partition."""

    def __init__(self, k):
        self.k = k

    def fit(self, X, y=None):
        self.clusterer_ = BehavioralClusterer(n_clusters=self.k).fit(X)
        return self

    def transform(self, X):
        return self.clusterer_.transform_features(X)

    def get_feature_names_out(self, input_features=None):
        return np.array(["unsup_cluster_id", "unsup_pca_1", "unsup_pca_2", "unsup_pca_3",
                         *(f"unsup_dist_c{j}" for j in range(self.k))], dtype=object)


def estimator(name):
    seed = RANDOM_SEED
    factories = {
        "LR": lambda: LogisticRegression(solver="lbfgs", max_iter=2000, random_state=seed),
        "DT": lambda: DecisionTreeClassifier(max_depth=8, min_samples_leaf=35, random_state=seed),
        "RF": lambda: RandomForestClassifier(
            n_estimators=120, max_features="sqrt", min_samples_leaf=5, n_jobs=1, random_state=seed
        ),
        "SVM": lambda: LinearSVC(dual=False, C=0.1, max_iter=5000, random_state=seed),
        "LightGBM": lambda: LGBMClassifier(
            n_estimators=120, learning_rate=0.05, num_leaves=23, random_state=seed,
            verbosity=-1, n_jobs=1, force_col_wise=True, deterministic=True,
        ),
        "XGBoost": lambda: XGBClassifier(
            n_estimators=120, learning_rate=0.05, max_depth=5, random_state=seed,
            tree_method="hist", n_jobs=1, eval_metric="logloss",
        ),
        # Epoch selection uses a student-disjoint validation subset in fit_mlp.
        "MLP": lambda: MLPClassifier(
            hidden_layer_sizes=(32, 16), activation="relu", solver="adam", alpha=0.01,
            batch_size="auto", learning_rate_init=0.001, max_iter=80,
            tol=0.0001, n_iter_no_change=6, early_stopping=False, random_state=seed,
        ),
        "CatBoost": lambda: CatBoostClassifier(
            iterations=120, learning_rate=0.07, depth=6, random_seed=seed,
            thread_count=1, allow_writing_files=False, verbose=False,
        ),
    }
    return factories[name]()


def make_model(name, X, student_ids, k=None):
    """X contains only the covariates authorized for this stage."""
    numeric = [c for c in X if c not in DEMO_REG_CATEGORICALS]
    categorical = [c for c in X if c in DEMO_REG_CATEGORICALS]
    impute = SimpleImputer(strategy="median", keep_empty_features=True)
    linear = name in ("LR", "SVM", "MLP")
    transforms = [
        ("numeric", make_pipeline(impute, StandardScaler()) if linear else impute, numeric),
        ("category", OneHotEncoder(handle_unknown="ignore", sparse_output=False), categorical),
    ]
    if k is not None:
        features = ClusterFeatures(k)
        transforms.append(("behavior", make_pipeline(features, StandardScaler()) if linear else features, numeric))
    preprocess = ColumnTransformer(transforms, sparse_threshold=0)
    if name == "LightGBM":
        preprocess.set_output(transform="pandas")
    pipe = Pipeline([("preprocess", preprocess), ("model", estimator(name))])
    if name == "SVM":
        folds = list(GroupKFold(3).split(X, groups=student_ids))
        return CalibratedClassifierCV(pipe, method="sigmoid", cv=folds, ensemble=False, n_jobs=1)
    return pipe


def fit_mlp(model, X, y, groups):
    """Choose an epoch count within the training groups, then restart on all training data."""
    from sklearn.base import clone

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=RANDOM_SEED)
    left, right = next(splitter.split(X, groups=groups))
    inner = clone(model)
    fit = inner[0].fit_transform(X.iloc[left])
    valid = inner[0].transform(X.iloc[right])
    net = inner[-1]
    best_score, best_epoch = -1., 0
    for epoch in range(1, net.max_iter + 1):
        net.partial_fit(fit, y[left], classes=[0, 1])
        ap = average_precision_score(y[right], net.predict_proba(valid)[:, 1])
        if ap > best_score + net.tol:
            best_score, best_epoch = ap, epoch
        if epoch - best_epoch >= net.n_iter_no_change:
            break
    full = model[0].fit_transform(X)
    for _ in range(best_epoch):
        model[-1].partial_fit(full, y, classes=[0, 1])
    model[-1].selected_epochs_ = best_epoch


def fit_predict(name, train, test, stage="M4", k=None, *, params=None):
    if (stage == "M5") != (k is not None):
        raise ValueError("Only M5 requires a training-derived k")
    cols = columns_for(train, stage)
    X = train[cols]
    model = make_model(name, X, train.id_student, k)
    if params:
        model.set_params(**{f"model__{key}": value for key, value in params.items()})
    if name == "MLP":
        fit_mlp(model, X, train.at_risk.to_numpy(), train.id_student)
    else:
        model.fit(X, train.at_risk.to_numpy())
    probability = model.predict_proba(test[cols])[:, 1]
    if not np.isfinite(probability).all() or (probability < 0).any() or (probability > 1).any():
        raise ValueError(f"Invalid probabilities from {name}")
    return model, probability
