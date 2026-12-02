"""Figures for the manuscript, drawn from the files in results/ and data/.

Sizes follow the IEEE two-column layout (column width 3.5 in, page width 7.16 in). Every
figure is written as PDF (vector, for LaTeX) and PNG at 300 dpi (for Word).

Colour: categorical slots blue/orange/aqua (validated for colour-vision deficiency with the
dataviz palette checker), a single-hue blue ramp for magnitudes and a blue-grey-red diverging
ramp for signed correlations. Identity is always also given by a legend or a direct label.

    python -m ccrisk.figures
"""
from __future__ import annotations

import json

import matplotlib
import matplotlib.ticker

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from matplotlib.colors import LinearSegmentedColormap  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

from . import config  # noqa: E402

COL, PAGE = 3.5, 7.16
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
GRAY, INK, INK2, GRID, AXIS = "#9c9c9c", "#191919", "#666666", "#e7e7e7", "#c2c2c2"
LANG_COLOR = {"JavaScript": BLUE, "PHP": ORANGE}
SEQ = LinearSegmentedColormap.from_list("seq_blue", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced",
                                                     "#2370cd", "#1757ac", "#0e3d7e"])
DIV = LinearSegmentedColormap.from_list("div", ["#b3261e", "#ec4647", "#f5a3a3", "#efefef",
                                                "#84b9f3", "#257de0", "#0e3d7e"])

plt.rcParams.update({
    "font.family": "Liberation Sans", "font.size": 7.5, "axes.titlesize": 8, "axes.labelsize": 7.5,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "legend.fontsize": 7, "legend.frameon": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": AXIS, "axes.linewidth": 0.6,
    "xtick.color": INK2, "ytick.color": INK2, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "axes.labelcolor": INK, "text.color": INK, "axes.titlecolor": INK, "axes.titleweight": "bold",
    "grid.color": GRID, "grid.linewidth": 0.5, "savefig.dpi": 300, "figure.dpi": 150,
    "pdf.fonttype": 42, "ps.fonttype": 42, "axes.titlelocation": "left", "axes.axisbelow": True,
})

R = config.RESULTS
OUT = config.FIGURES


def _save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for ext in ("pdf", "png"):
        fig.savefig(OUT / f"{name}.{ext}", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def _json(name: str) -> dict:
    return json.loads((R / name).read_text())


# --------------------------------------------------------------------------- pipeline
def pipeline() -> None:
    summ = _json("summary.json")["dataset"] if (R / "summary.json").exists() else {}
    n = summ.get("n_functions")
    fig, ax = plt.subplots(figsize=(PAGE, 1.9))
    ax.set_xlim(0, 100)
    ax.set_ylim(0, 40)
    ax.axis("off")

    def box(x, y, w, h, fill="#f2f7fe"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.2,rounding_size=0.7",
                                    linewidth=0.6, edgecolor=AXIS, facecolor=fill))

    def stage(x, y, w, h, title, body):
        box(x, y, w, h)
        ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=7.2, weight="bold")
        ax.text(x + w / 2, y + h - 7.4, body, ha="center", va="top", fontsize=6.3, color=INK2, linespacing=1.3)

    def arrow(x0, y0, x1, y1):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle="-|>", mutation_scale=7,
                                     linewidth=0.7, color=INK2, shrinkA=0, shrinkB=0))

    stage(0.4, 12, 14.2, 18, "Corpus", "16 projects\n8 JavaScript, 8 PHP\npinned releases")
    stage(16.6, 12, 14.2, 18, "Extraction", "Lizard: CC, NLOC,\ntokens, PARAM,\nlength; Halstead, MI")
    stage(32.8, 12, 14.2, 18, "Dataset", (f"{n:,} functions\n" if n else "") + "duplicates removed\nSEI risk labels")
    arrow(14.8, 21, 16.4, 21)
    arrow(31.0, 21, 32.6, 21)
    rows = [("RQ1  Correlation", "Pearson and Spearman at three levels; partial \u03c1"),
            ("RQ2  Classification", "six models, 3\u00d710-fold CV, Friedman, McNemar"),
            ("RQ3  Importance", "impurity and permutation vs. correlation ranking"),
            ("RQ4  Text replication", "char-bigram Naive Bayes vs. rule-based count")]
    top, h, gap, x0, w = 39.2, 6.0, 1.2, 50.0, 49.6
    for i, (t, b) in enumerate(rows):
        y = top - (i + 1) * h - i * gap
        box(x0, y, w, h, fill="#ffffff")
        ax.text(x0 + 1.0, y + h / 2, t.split("  ")[0], ha="left", va="center", fontsize=6.9, weight="bold")
        ax.text(x0 + 5.4, y + h / 2, t.split("  ")[1] + ": " + b, ha="left", va="center", fontsize=6.3, color=INK2)
        arrow(47.2, 21, x0 - 0.3, y + h / 2)
    box(x0, 0.4, w, 7.0, fill="#fff6f0")
    ax.text(x0 + 1.0, 3.9, "Synthetic twin", ha="left", va="center", fontsize=6.9, weight="bold")
    ax.text(x0 + 13.4, 3.9, "Gaussian copula fitted on site on private metrics;\n"
            "checked for fidelity, utility (TSTR) and privacy (DCR)",
            ha="left", va="center", fontsize=6.3, color=INK2, linespacing=1.25)
    arrow(47.2, 21, x0 - 0.3, 3.9)
    _save(fig, "pipeline")


# --------------------------------------------------------------------------- dataset
def cc_distribution(df: pd.DataFrame) -> None:
    fig, ax = plt.subplots(figsize=(COL, 1.9))
    bins = np.unique(np.round(np.logspace(0, np.log10(df["ccn"].max() + 1), 40)))
    for lang, part in df.groupby("language"):
        h, e = np.histogram(part["ccn"], bins=bins)
        share = h / len(part)
        ax.step(e[:-1], np.where(share > 0, share, np.nan), where="post", color=LANG_COLOR[lang],
                linewidth=1.4, label=f"{lang} (n = {len(part):,})")
    ax.set_xscale("log")
    ax.set_yscale("log")
    for x in (10.5, 20.5):
        ax.axvline(x, color=INK2, linewidth=0.6)
    ymax = ax.get_ylim()[1]
    for x, lab in [(3.2, "Low"), (14.6, "Med."), (60, "High")]:
        ax.text(x, ymax * 0.55, lab, ha="center", va="top", fontsize=6.8, color=INK2)
    ax.set_xlabel("Cyclomatic complexity (log scale)")
    ax.set_ylabel("Share of functions")
    ax.grid(axis="y", which="major")
    ax.legend(loc="lower left")
    _save(fig, "cc_distribution")


# --------------------------------------------------------------------------- RQ1
def aggregation(df: pd.DataFrame, files: pd.DataFrame) -> None:
    lev = pd.read_csv(R / "correlation_levels.csv").set_index(["level", "pair"])
    proj = pd.read_csv(R / "project_aggregates.csv")
    lang = df.groupby("project")["language"].first()
    files = files[files["n_functions"] > 0]
    fig, axes = plt.subplots(1, 3, figsize=(PAGE, 2.15), layout="constrained")
    panels = [("Function", df["nloc"], df["ccn"], "NLOC", "CC"),
              ("File", files["nloc"], files["ccn_total"], "NLOC per file", "Summed CC per file"),
              ("Project", proj["nloc"], proj["ccn_total"], "NLOC per project", "Summed CC per project")]
    for i, (ax, (level, x, y, xl, yl)) in enumerate(zip(axes, panels)):
        if level == "Project":
            for _, r in proj.iterrows():
                ax.scatter(r["nloc"], r["ccn_total"], s=22, color=LANG_COLOR[lang[r["project"]]],
                           edgecolor="white", linewidth=0.8, zorder=3)
            offsets = {"wordpress": (4, -7, "left"), "webpack": (-5, 1, "right"),
                       "laravel": (4, -4, "left"), "express": (4, 2, "left")}
            for name, (dx, dy, ha) in offsets.items():
                r = proj.set_index("project").loc[name]
                ax.annotate(name, (r["nloc"], r["ccn_total"]), xytext=(dx, dy), ha=ha,
                            textcoords="offset points", fontsize=6.3, color=INK2)
            ax.scatter([], [], s=22, color=BLUE, label="JavaScript")
            ax.scatter([], [], s=22, color=ORANGE, label="PHP")
            ax.legend(loc="lower right", handletextpad=0.2)
            ax.set_xscale("log")
            ax.set_yscale("log")
        else:
            hb = ax.hexbin(np.maximum(x, 1), np.maximum(y, 1), xscale="log", yscale="log", gridsize=34,
                           bins="log", cmap=SEQ, mincnt=1, linewidths=0)
            cb = fig.colorbar(hb, ax=ax, fraction=0.06, pad=0.01, aspect=22)
            cb.set_label(f"{'functions' if i == 0 else 'files'} per cell (log)", fontsize=6.2, labelpad=1)
            cb.ax.tick_params(labelsize=6, length=1.5, pad=1)
            cb.outline.set_linewidth(0.3)
        s = lev.loc[(level, "CC vs LOC")]
        ax.set_title(f"({'abc'[i]}) {level} level", fontsize=7.5)
        ax.text(0.03, 0.97, f"n = {int(s['n']):,}\nr = {s['pearson_r']:.3f}\nρ = {s['spearman_rho']:.3f}",
                transform=ax.transAxes, va="top", fontsize=6.6,
                bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.0))
        ax.set_xlabel(xl)
        ax.set_ylabel(yl)
    _save(fig, "aggregation")


def spearman_heatmap() -> None:
    m = pd.read_csv(R / "correlation_matrix_spearman.csv", index_col=0)
    names = {"ccn": "CC", "nloc": "NLOC", "token_count": "Tokens", "length": "Length",
             "parameter_count": "PARAM", "halstead_volume": "Halstead V", "mi": "MI"}
    m = m.rename(index=names, columns=names)
    fig, ax = plt.subplots(figsize=(COL, 2.9))
    im = ax.imshow(m.to_numpy(), cmap=DIV, vmin=-1, vmax=1)
    ax.set_xticks(range(len(m)), m.columns, rotation=40, ha="right")
    ax.set_yticks(range(len(m)), m.index)
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    for i in range(len(m)):
        for j in range(len(m)):
            v = m.iat[i, j]
            ax.text(j, i, f"{v:.2f}", ha="center", va="center", fontsize=6.3,
                    color="white" if abs(v) > 0.62 else INK)
    cb = fig.colorbar(im, ax=ax, fraction=0.045, pad=0.02)
    cb.set_label("Spearman ρ", fontsize=6.8)
    cb.ax.tick_params(labelsize=6.3)
    cb.outline.set_linewidth(0.4)
    _save(fig, "spearman_heatmap")


def mi_decomposition() -> None:
    ex = _json("correlation_extra.json")
    func = pd.read_csv(R / "correlation_function.csv")
    allf = func[func["scope"] == "All"].set_index("metric")
    rows = [("CC vs NLOC", allf.loc["NLOC", "spearman_rho"]),
            ("CC vs NLOC, tokens held constant", ex["partial_spearman_cc_nloc_given_tokens"]),
            ("CC vs MI", allf.loc["Maintainability Index", "spearman_rho"]),
            ("CC vs MI without its CC term", ex["spearman_cc_vs_mi_without_cc_term"]),
            ("CC vs MI, NLOC and Halstead V\nheld constant", ex["partial_spearman_cc_mi_given_size"])]
    fig, ax = plt.subplots(figsize=(COL, 1.85))
    y = np.array([5.4, 4.4, 2.8, 1.8, 0.8])
    vals = [v for _, v in rows]
    ax.barh(y, vals, height=0.6, color=BLUE)
    for yi, v in zip(y, vals):
        ax.text(v + (0.03 if v >= 0 else -0.03), yi, f"{v:+.3f}", va="center",
                ha="left" if v >= 0 else "right", fontsize=6.6)
    ax.set_yticks(y, [n for n, _ in rows], fontsize=6.6)
    ax.axvline(0, color=INK2, linewidth=0.6)
    ax.axhline(3.6, color=GRID, linewidth=0.8)
    ax.set_xlim(-0.85, 1.0)
    ax.set_xlabel("Spearman \u03c1 with CC (partial where a variable is held constant)")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    _save(fig, "mi_decomposition")


# --------------------------------------------------------------------------- RQ2
MAIN = ["Naive Bayes", "Decision tree", "Random forest", "SVM", "Gradient boosting", "XGBoost"]


def classifier_cv() -> None:
    folds = pd.read_csv(R / "classification_folds.csv")
    order = folds.groupby("model")["macro_f1"].median().sort_values().index.tolist()
    fig, ax = plt.subplots(figsize=(COL, 2.35))
    data = [folds.loc[folds["model"] == m, "macro_f1"].to_numpy() for m in order]
    bp = ax.boxplot(data, orientation="horizontal", widths=0.55, patch_artist=True, showfliers=True,
                    medianprops=dict(color=INK, linewidth=1.0),
                    whiskerprops=dict(color=INK2, linewidth=0.6), capprops=dict(color=INK2, linewidth=0.6),
                    flierprops=dict(marker="o", markersize=2, markerfacecolor=INK2, markeredgewidth=0))
    for patch, m in zip(bp["boxes"], order):
        patch.set_facecolor(BLUE if m in MAIN else "#d9d9d9")
        patch.set_edgecolor("white")
        patch.set_linewidth(0.6)
    ax.set_yticks(range(1, len(order) + 1), order)
    ax.set_xlabel("Macro-F1 per fold (3 × 10-fold CV)")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    ax.text(0.02, 0.98, "blue: compared models\ngrey: reference models", transform=ax.transAxes,
            ha="left", va="top", fontsize=6.3, color=INK2)
    _save(fig, "classifier_cv")


def cd_diagram() -> None:
    fr = _json("classification.json")["friedman"]
    ranks, cd = fr["average_ranks"], fr["critical_difference"]
    names = sorted(ranks, key=ranks.get)
    k = len(names)
    fig, ax = plt.subplots(figsize=(COL, 1.45))
    ax.set_xlim(k + 0.15, 0.85)
    ax.set_ylim(-2.9, 1.6)
    ax.axis("off")
    ax.plot([1, k], [0, 0], color=INK, linewidth=0.7)
    for t in range(1, k + 1):
        ax.plot([t, t], [0, 0.18], color=INK, linewidth=0.7)
        ax.text(t, 0.3, str(t), ha="center", va="bottom", fontsize=6.6)
    for t in np.arange(1.5, k, 1):
        ax.plot([t, t], [0, 0.09], color=INK, linewidth=0.5)
    ax.plot([k, k - cd], [1.25, 1.25], color=INK, linewidth=0.9)
    for x in (k, k - cd):
        ax.plot([x, x], [1.15, 1.35], color=INK, linewidth=0.9)
    ax.text(k - cd / 2, 1.42, f"CD = {cd:.2f}", ha="center", va="bottom", fontsize=6.4)
    half = (k + 1) // 2
    for i, nme in enumerate(names):          # best ranks on the right (Demsar convention)
        r = ranks[nme]
        if i < half:
            yy = -0.55 - 0.85 * i
            ax.plot([r, r, 0.95], [0, yy, yy], color=INK2, linewidth=0.6)
            ax.text(0.92, yy, f"{nme} ({r:.2f})", ha="left", va="center", fontsize=6.4)
        else:
            yy = -0.55 - 0.85 * (k - 1 - i)
            ax.plot([r, r, k + 0.05], [0, yy, yy], color=INK2, linewidth=0.6)
            ax.text(k + 0.08, yy, f"({r:.2f}) {nme}", ha="right", va="center", fontsize=6.4)
    vals = [ranks[n] for n in names]
    cliques = []
    for i in range(k):
        j = max(j for j in range(i, k) if vals[j] - vals[i] < cd)
        if j > i and not any(a <= i and j <= b for a, b in cliques):
            cliques.append((i, j))
    for c, (i, j) in enumerate(cliques):
        yy = -0.22 - 0.16 * c
        ax.plot([vals[i] - 0.03, vals[j] + 0.03], [yy, yy], color=INK, linewidth=2.0, solid_capstyle="round")
    _save(fig, "cd_diagram")


def confusion() -> None:
    test = _json("classification.json")["test_split"]
    fig, axes = plt.subplots(1, 2, figsize=(COL, 1.75), sharey=True)
    for ax, name, tag in zip(axes, ["Gradient boosting", "Naive Bayes"], "ab"):
        cm = np.array(test[name]["confusion"], float)
        share = cm / cm.sum(axis=1, keepdims=True)
        ax.imshow(share, cmap=SEQ, vmin=0, vmax=1)
        for i in range(3):
            for j in range(3):
                ax.text(j, i, f"{100 * share[i, j]:.1f}%\n({int(cm[i, j]):,})", ha="center", va="center",
                        fontsize=5.9, color="white" if share[i, j] > 0.55 else INK, linespacing=1.1)
        ax.set_xticks(range(3), ["Low", "Med.", "High"])
        ax.set_yticks(range(3), ["Low", "Med.", "High"])
        ax.set_xlabel("Predicted")
        ax.set_title(f"({tag}) {name}", fontsize=7.2)
        ax.tick_params(length=0)
        for s in ax.spines.values():
            s.set_visible(False)
    axes[0].set_ylabel("Actual")
    _save(fig, "confusion")


# --------------------------------------------------------------------------- RQ3
def importance() -> None:
    imp = pd.read_csv(R / "importance.csv").sort_values("permutation_importance")
    fig, axes = plt.subplots(1, 3, figsize=(COL, 1.75), sharey=True)
    y = np.arange(len(imp))
    panels = [("spearman_rho", "(a) Spearman \u03c1", None, 2),
              ("impurity_importance", "(b) Impurity", None, 2),
              ("permutation_importance", "(c) Permutation", "permutation_sd", 3)]
    for ax, (col, title, err, dec) in zip(axes, panels):
        vals = imp[col].to_numpy()
        ax.barh(y, vals, height=0.56, color=BLUE, xerr=imp[err] if err else None,
                error_kw=dict(ecolor=INK2, elinewidth=0.6, capsize=1.2))
        pad = (imp[err].to_numpy() if err else np.zeros(len(vals)))
        for yi, v, e in zip(y, vals, pad):
            x = max(v, 0) + e
            ax.text(x, yi, " " + f"{v:.{dec}f}".replace("-", "\u2212"), va="center", fontsize=5.9)
        ax.set_title(title, fontsize=6.9)
        ax.grid(axis="x")
        ax.tick_params(axis="y", length=0)
        ax.tick_params(axis="x", labelsize=6)
        lo = min(0.0, vals.min()) * 1.6
        ax.set_xlim(lo, vals.max() * 1.6)
        ax.axvline(0, color=AXIS, linewidth=0.6)
        ax.xaxis.set_major_locator(matplotlib.ticker.MaxNLocator(3))
    axes[0].set_yticks(y, imp["feature"], fontsize=6.4)
    _save(fig, "importance")


# --------------------------------------------------------------------------- RQ4
def text_model() -> None:
    tm = _json("text_model.json")
    tasks = [("A1_natural", "A1\nnatural"), ("A2_balanced", "A2\nbalanced"), ("B_risk", "B\nrisk bands")]
    methods = [("rule_reference", "Rule (decisions + 1)", GRAY),
               ("mnb_bigrams", "Bigram MNB", ORANGE),
               ("random_forest_metrics", "RF on metrics", BLUE)]
    fig, axes = plt.subplots(1, 2, figsize=(COL, 2.15), sharey=True)
    fig.subplots_adjust(top=0.80, wspace=0.12)
    x = np.arange(len(tasks))
    w = 0.26
    for ax, metric, title in zip(axes, ["accuracy", "macro_f1"], ["(a) Accuracy", "(b) Macro-F1"]):
        for k, (key, label, color) in enumerate(methods):
            vals = [tm[t][key][metric] for t, _ in tasks]
            ax.bar(x + (k - 1) * w, vals, width=w - 0.03, color=color, label=label)
        ax.set_xticks(x, [lab for _, lab in tasks], fontsize=6.0)
        ax.tick_params(axis="x", length=0)
        ax.set_ylim(0, 1.0)
        ax.set_title(title, fontsize=7.2, pad=3)
        ax.grid(axis="y")
    axes[0].set_ylabel("10-fold CV score")
    handles, labels = axes[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=3, bbox_to_anchor=(0.53, 1.0), fontsize=6.3,
               columnspacing=1.0, handlelength=1.0, handletextpad=0.4)
    _save(fig, "text_model")


# --------------------------------------------------------------------------- generalisation
def lopo() -> None:
    lp = pd.read_csv(R / "leave_one_project_out.csv").sort_values("macro_f1")
    cv = pd.read_csv(R / "classification_cv.csv").set_index("model")
    pooled = cv.loc["Random forest", "macro_f1_mean"]
    fig, ax = plt.subplots(figsize=(COL, 2.55))
    y = np.arange(len(lp))
    for lang in ["JavaScript", "PHP"]:
        part = lp["language"] == lang
        ax.scatter(lp.loc[part, "macro_f1"], y[part.to_numpy()], s=20, color=LANG_COLOR[lang],
                   edgecolor="white", linewidth=0.8, zorder=3, label=lang)
    ax.axvline(pooled, color=INK2, linewidth=0.7)
    ax.text(pooled, len(lp) - 0.3, f" pooled CV {pooled:.2f}", fontsize=6.3, color=INK2, va="bottom")
    ax.set_yticks(y, [f"{p} ({n:,})" for p, n in zip(lp["project"], lp["n"])])
    ax.set_xlabel("Macro-F1 on the held-out project (random forest)")
    ax.grid(axis="x")
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="lower right")
    ax.set_ylim(-0.7, len(lp) + 0.4)
    _save(fig, "lopo")


# --------------------------------------------------------------------------- synthetic twin
def synthetic() -> None:
    train = pd.read_csv(config.INTERIM / "synthetic_validation_train.csv")
    synth = pd.read_csv(config.DATA / "synthetic" / "synthetic_twin_of_open_source_train_half.csv")
    dcr = pd.read_csv(R / "synthetic_dcr.csv")
    fig, axes = plt.subplots(1, 3, figsize=(PAGE, 1.85))
    for ax, col, label, tag in [(axes[0], "ccn", "CC", "a"), (axes[1], "nloc", "NLOC", "b")]:
        for data, name, color, ls in [(train, "real (training half)", BLUE, "-"),
                                      (synth, "synthetic twin", ORANGE, "--")]:
            v = np.sort(data[col].to_numpy())
            ax.step(v, np.arange(1, len(v) + 1) / len(v), where="post", color=color, linewidth=1.3,
                    linestyle=ls, label=name)
        ax.set_xscale("log")
        ax.set_xlabel(f"{label} (log scale)")
        ax.set_title(f"({tag}) {label}: real vs. synthetic", fontsize=7.2)
        ax.grid(True)
    axes[0].set_ylabel("Cumulative share")
    axes[0].legend(loc="lower right")
    ax = axes[2]
    xmax = float(np.percentile(dcr["dcr"], 99))
    for name, label, color, ls in [("real holdout", "real holdout", BLUE, "-"),
                                   ("synthetic", "synthetic twin", ORANGE, "--")]:
        v = np.sort(dcr.loc[dcr["set"] == name, "dcr"].to_numpy())
        ax.step(v, np.arange(1, len(v) + 1) / len(v), where="post", color=color, linewidth=1.3, linestyle=ls,
                label=f"{label} ({100 * np.mean(v == 0):.0f}% at 0)")
    ax.set_xlim(-0.01, xmax)
    ax.set_xlabel("Distance to closest training record")
    ax.set_title("(c) Distance to closest record", fontsize=7.2)
    ax.legend(loc="lower right")
    ax.grid(True)
    _save(fig, "synthetic")


def main() -> None:
    df = pd.read_csv(config.DATA / "functions.csv")
    files = pd.read_csv(config.DATA / "files.csv")
    steps = [("pipeline", pipeline, ()), ("cc_distribution", cc_distribution, (df,)),
             ("aggregation", aggregation, (df, files)), ("spearman_heatmap", spearman_heatmap, ()),
             ("mi_decomposition", mi_decomposition, ()), ("classifier_cv", classifier_cv, ()),
             ("cd_diagram", cd_diagram, ()), ("confusion", confusion, ()), ("importance", importance, ()),
             ("text_model", text_model, ()), ("lopo", lopo, ()), ("synthetic", synthetic, ())]
    for name, fn, args in steps:
        try:
            fn(*args)
            print(f"figure {name}: ok")
        except FileNotFoundError as e:       # an analysis has not been run yet
            print(f"figure {name}: skipped ({e.filename})")


if __name__ == "__main__":
    main()
