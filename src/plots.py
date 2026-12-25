"""Rebuild seven double-column paper figures from verified OULAD results."""
import joblib
import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import PercentFormatter, MaxNLocator
import numpy as np
import pandas as pd

from src.config import ARTIFACTS_DIR, FIGURES_DIR, HORIZON_WEEKS, TABLES_DIR
from src.clustering_analysis import load_week
from src.sensitivity_calibration import MODEL

W = HORIZON_WEEKS
INK, BLUE, RUST, TEAL = "#172f43", "#27689d", "#ad4c16", "#00776e"
COLORS = [INK, RUST, TEAL, "#8062a5", "#8c6800", BLUE, "#b62345", "#08786a"]
MARKS = ["o", "s", "^", "D", "v", "P", "X", "h"]
STYLES = ["-", "--", "-.", ":", (0, (4, 1, 1, 1)), (0, (6, 2)), "-", (0, (2, 1))]
WIDTH = 7.16


def table(name):
    return pd.read_csv(TABLES_DIR / f"{name}.csv")


def canvas(n, height, **kwargs):
    return plt.subplots(1, n, figsize=(WIDTH, height), layout="constrained", **kwargs)


def line(ax, x, y, i, label):
    ax.plot(x, y, marker=MARKS[i], ms=4.4, color=COLORS[i], ls=STYLES[i],
            lw=1.15, label=label, mfc="white" if i < 4 else COLORS[i], mew=.95)


def decorate(ax, title, x=None, percent=False):
    ax.set_title(title, loc="left", fontweight="bold", pad=7)
    ax.grid(axis="y", color="#d4dce2", lw=.52)
    ax.set_axisbelow(True)
    if x:
        ax.set_xlabel(x)
    if percent:
        ax.yaxis.set_major_formatter(PercentFormatter(1, decimals=0))


def export(fig, name):
    target = FIGURES_DIR / f"{name}.png"
    fig.savefig(target, dpi=300, facecolor="white")
    plt.close(fig)
    print(target.name)


def horizons():
    data = table("main_temporal_results")
    fig, axes = canvas(3, 2.98)
    for ax, col, label in zip(axes, ["pr_auc", "roc_auc", "recall_at_20"],
                               ["(a) Average precision", "(b) ROC AUC", "(c) Recall at 20%"]):
        for i, (model, group) in enumerate(data.groupby("model", sort=False)):
            group = group.sort_values("week")
            line(ax, group.week, group[col], i, {"SVM": "Linear SVM + Platt"}.get(model, model))
        ax.set_xticks(W)
        if col == "recall_at_20":
            ax.yaxis.set_major_locator(mpl.ticker.MultipleLocator(.05))
        ax.margins(.09, .09)
        decorate(ax, label, "Week", col == "recall_at_20")
    fig.legend(*axes[0].get_legend_handles_labels(), loc="outside lower center",
               ncol=4, columnspacing=1.5)
    export(fig, "fig1_horizon_performance")


def personas():
    train = load_week(8).query("split == 'train_2013'")
    cluster = joblib.load(ARTIFACTS_DIR / "cluster_week08.joblib")
    points = cluster.transform_features(train)
    profile = table("clustering_profiles_w08")
    labels = ["Low", "Moderate", "High"]
    fig, (a, b) = canvas(2, 2.97)
    for i, group in points.groupby("unsup_cluster_id"):
        a.scatter(group.unsup_pca_1, group.unsup_pca_2, marker=MARKS[i], s=5,
                  alpha=.32, c=COLORS[i], linewidths=0)
    ratios = cluster.pca.explained_variance_ratio_
    decorate(a, "(a) Week 8 activity, 2013", f"PC1 ({ratios[0]:.1%})")
    a.set_ylabel(f"PC2 ({ratios[1]:.1%})")
    fig.legend([Line2D([], [], marker=MARKS[i], color=COLORS[i], ls="", ms=5)
                for i in range(3)], labels, ncol=3, handletextpad=.3,
               columnspacing=1.5, loc="outside lower center")
    for j, (split, year) in enumerate([("train_2013", "2013"), ("test_2014", "2014")]):
        d = profile[profile.split == split].sort_values("cluster")
        bars = b.bar(d.cluster + (j - .5) * .39, d.at_risk_rate, width=.37, label=year,
                     color=BLUE if j == 0 else "white", hatch="" if j == 0 else "////",
                     edgecolor=INK, lw=.7)
        b.bar_label(bars, labels=[f"{v*100:.1f}" for v in d.at_risk_rate], padding=2, fontsize=8)
    b.set_xticks(range(3), labels)
    b.set_ylim(0, 1)
    decorate(b, "(b) Observed risk by cluster", "Activity level", True)
    b.legend(loc="upper right")
    export(fig, "fig2_pca_kmeans_personas")


def ablation():
    data = table("ablation_results").query("model == @MODEL")
    delta = table("lomo_results").query("stage == 'M4' and model == @MODEL")
    fig = plt.figure(figsize=(WIDTH, 4.92), layout="constrained")
    grid = fig.add_gridspec(2, 2, height_ratios=[.85, 1.25])
    a = fig.add_subplot(grid[0, :])
    for i, week in enumerate(W):
        d = data[data.week == week].sort_values("stage")
        line(a, d.stage, d.pr_auc, i, f"W{week}")
    decorate(a, "(a) CatBoost · temporal AP by cumulative feature set")
    a.set_xticks(range(5), ["M1 · Profile", "M2 · Tasks", "M3 · VLE", "M4 · Relative", "M5 · PCA + clusters"])
    a.margins(x=.065)
    a.legend(ncol=4, loc="lower right")
    for col, metric, title in [(0, "delta_pr_auc", "(b) ΔAP (pp) · higher is better"),
                               (1, "delta_brier", "(c) ΔBrier · lower is better")]:
        ax = fig.add_subplot(grid[1, col])
        ap = col == 0
        mat = delta.pivot(index="held_out", columns="week", values=metric) * (100 if ap else 1)
        bound = abs(mat.values).max()
        ax.imshow(mat, cmap="RdBu" if ap else "RdBu_r", vmin=-bound, vmax=bound, aspect="auto")
        for i, row in enumerate(mat.values):
            for j, val in enumerate(row):
                label = f"{val:+.2f}" if ap else f"{val:+.4f}"
                if float(label) == 0:
                    label = "0.00" if ap else "0.0000"
                ax.text(j, i, label, ha="center", va="center", fontsize=8,
                        weight="bold" if i == 6 and j == 1 else "normal",
                        color="white" if abs(val) > .58*bound else "#101010")
        ax.set_xticks(range(4), [f"W{w}" for w in W])
        ax.set_yticks(range(len(mat)), mat.index)
        ax.set_title(title, loc="left", fontweight="bold", pad=7)
        ax.set_xlabel("LOMO · M4 minus M3")
    export(fig, "fig3_ablation_and_lomo")


def capacity():
    data = table("capacity_curves")
    fig, (a, b) = canvas(2, 2.92)
    for i, week in enumerate(W):
        d = data[data.week == week]
        line(a, d.budget, d.recall, i, f"W{week}")
        line(b, d.budget, d.precision, i, f"W{week}")
        b.axhline(d.prevalence.iloc[0], lw=.9, color=COLORS[i], ls=STYLES[i], alpha=.85)
    a.plot(d.budget, d.random_recall, color="0.45", lw=1, ls="--")
    for ax, label in zip((a, b), ["(a) Recall", "(b) Precision"]):
        ax.set_xticks(d.budget)
        ax.xaxis.set_major_formatter(PercentFormatter(1, decimals=0))
        decorate(ax, label, "Advisor budget per term", True)
    b.set_ylim(.31, 1.03)
    handles, labels = a.get_legend_handles_labels()
    handles.append(Line2D([], [], ls="--", color=".45", lw=1))
    fig.legend(handles, labels + ["Random (no markers)"], loc="outside lower center", ncol=5)
    export(fig, "fig4_capacity_curves")


def calibration():
    data = table("calibration_bins")
    metrics = table("calibration_comparison")
    fig, axes = canvas(2, 3.05)
    for ax, week, tag in zip(axes, [8, 12], ["a", "b"]):
        ax.plot([0, 1], [0, 1], "--", color=".55", lw=1)
        for i, method in enumerate(["Raw", "Platt", "Isotonic"]):
            d = data[(data.week == week) & (data.method == method)]
            row = metrics[(metrics.week == week) & (metrics.method == method)].iloc[0]
            line(ax, d.predicted, d.observed, i, f"{method}  {row.brier:.4f} / {row.ece:.4f}")
        ax.set(xlim=(0, 1), ylim=(0, 1))
        decorate(ax, f"({tag}) Week {week}", "Mean predicted risk")
        ax.legend(title="Brier / ECE", loc="upper left", fontsize=8, title_fontsize=8,
                  borderaxespad=.1, handlelength=1.7)
    axes[0].set_ylabel("Observed fraction at risk")
    export(fig, "fig5_calibration_reliability")


def fairness():
    data = table("fairness_pareto_curve").query("budget == 0.20")
    fig, axes = canvas(2, 3.08)
    for ax, week, tag in zip(axes, (8, 12), "ab"):
        for i, attr in enumerate(("imd_band", "highest_education")):
            d = data[(data.week == week) & (data.attribute == attr)].sort_values("alpha")
            x, y = d.equal_opportunity_diff*100, d.overall_recall*100
            ax.plot(x, y, lw=1.05, ls=STYLES[i], color=COLORS[i])
            for j, (gap, rec, pareto) in enumerate(zip(x, y, d.pareto)):
                ax.scatter(gap, rec, s=35, marker=MARKS[j], edgecolors=COLORS[i],
                           facecolors=COLORS[i] if pareto else "white", zorder=3)
        ax.margins(.1, .18)
        ax.yaxis.set_major_locator(MaxNLocator(5))
        ax.yaxis.set_major_formatter("{x:.2f}")
        ax.set_ylabel("Recall (%) at 20% budget")
        decorate(ax, f"({tag}) Week {week}", "Group recall gap (pp)")
    keys = [Line2D([], [], color=COLORS[i], ls=STYLES[i]) for i in range(2)]
    keys += [Line2D([], [], color=INK, marker=m, ms=5, ls="") for m in MARKS[:5]]
    fig.legend(keys, ["IMD", "Education", "α = 0", "0.25", "0.50", "0.75", "1.00"],
               loc="outside lower center", ncol=7, columnspacing=1, handletextpad=.4)
    export(fig, "fig6_fairness_pareto")


def importance():
    data = table("shap_top_features_w04_w12")
    names = {
        "highest_education": "Prior education", "assess_n_missed_due": "Missed tasks",
        "assess_weighted_score": "Weighted score", "assess_max_score": "Max. score",
        "rel_clicks_zscore": "Clicks (z)", "assess_mean_days_before_due": "Days before due",
        "rel_active_days_pct": "Active days (pct.)", "assess_mean_score": "Mean score",
        "rel_active_days_zscore": "Active days (z)", "assess_min_score": "Min. score",
        "rel_sub_rate_zscore": "Submission rate (z)", "assess_due_weight_sum": "Weight due",
        "assess_submission_rate": "Submission rate", "rel_clicks_last14_pct": "14-day clicks (pct.)",
        "rel_clicks_last14_zscore": "14-day clicks (z)", "assess_late_rate": "Late fraction",
        "rel_sub_rate_pct": "Submission rate (pct.)",
    }
    fig, axes = canvas(2, 3.56)
    for ax, week, tag, color in zip(axes, (4, 12), "ab", (BLUE, TEAL)):
        d = data[data.week == week].nsmallest(12, "rank").iloc[::-1]
        ax.barh([names.get(k, k) for k in d.feature], d.mean_abs_shap, color=color, height=.64)
        ax.set_xlim(0, data.mean_abs_shap.max()*1.07)
        ax.grid(axis="x", color="#d4dce2", lw=.52)
        ax.set_axisbelow(True)
        ax.set_xlabel("Mean |SHAP| (log-odds)")
        ax.set_title(f"({tag}) Week {week}", loc="left", fontweight="bold")
    export(fig, "fig7_shap_comparison")


def run():
    FIGURES_DIR.mkdir(parents=True, exist_ok=True)
    with mpl.rc_context({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.titlesize": 9.5,
                         "axes.labelsize": 8.5, "axes.spines.top": False, "axes.spines.right": False,
                         "axes.edgecolor": "#81909c", "axes.linewidth": .65, "text.color": INK,
                         "xtick.labelsize": 8, "ytick.labelsize": 8, "legend.frameon": False,
                         "legend.fontsize": 8, "legend.labelspacing": .35, "legend.handlelength": 2}):
        for draw in (horizons, personas, ablation, capacity, calibration, fairness, importance):
            draw()


if __name__ == "__main__":
    run()
