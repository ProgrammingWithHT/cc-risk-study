"""Numbers and table bodies for the manuscript, computed from results/summary.json and the CSV
files in results/. Every {{placeholder}} in manuscript.md must be defined here."""
from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
R = ROOT / "results"
DATA = ROOT / "data"
MINUS = "−"
REPO_URL = "https://github.com/ProgrammingWithHT/cc-risk-study"


SHORT_DOMAIN = {"SQL query builder": "Query builder", "Dependency manager": "Dependency mgr.",
                "Logging library": "Logging", "E-mail library": "E-mail", "CMS application": "CMS",
                "Static analysis": "Linter"}


def f(x: float, d: int = 3) -> str:
    s = f"{x:.{d}f}"
    return s.replace("-", MINUS)


def pct(x: float, d: int = 1) -> str:
    return f"{100 * x:.{d}f}"


def n(x) -> str:
    return f"{int(x):,}"


def pval(p: float) -> str:
    if p < 0.001:
        mant, exp = f"{p:.1e}".split("e")
        return f"${mant} \\times 10^{{{int(exp)}}}$"
    return f"{p:.3f}" if p >= 0.01 else f"{p:.4f}"


def ci(lo: float, hi: float, d: int = 2) -> str:
    return f"[{f(lo, d)}, {f(hi, d)}]"


def compute_values() -> dict:
    s = json.loads((R / "summary.json").read_text())
    ds, cor, cls = s["dataset"], s["correlation"], s["classification"]
    imp, tm, gen, syn = s["importance"], s["text_model"], s["generalization"], s["synthetic"]
    v: dict[str, str] = {"repo_url": REPO_URL}
    df = pd.read_csv(DATA / "functions.csv")
    projects = pd.read_csv(DATA / "projects.csv")

    # ---------------------------------------------------------------- dataset
    v.update(n_func=n(ds["n_functions"]), n_js=n(ds["functions_by_language"]["JavaScript"]),
             n_php=n(ds["functions_by_language"]["PHP"]), n_files=n(ds["files_analysed"]),
             kloc=f"{ds['kloc_total']:.1f}", n_dup=n(ds["duplicates_removed"]),
             pct_low=pct(ds["risk_share"]["Low"]), pct_med=pct(ds["risk_share"]["Medium"]),
             pct_high=pct(ds["risk_share"]["High"]), rule_exact=pct(ds["rule_cc_exact_agreement"]),
             rule_within1=pct(ds["rule_cc_within_one"]), nloc_median=f"{ds['nloc_median']:.0f}",
             ccn_median=f"{ds['ccn_median']:.0f}")

    env = s["environment"]
    v.update(py_ver=".".join(env["python"].split(".")[:2]), sk_ver=env["packages"]["scikit-learn"],
             xgb_ver=env["packages"]["xgboost"])
    cvt = pd.read_csv(R / "classification_cv.csv").set_index("model").loc["Gradient boosting"]
    v.update(gb_low_f1=f(cvt["Low_f1_mean"], 2), gb_med_f1=f(cvt["Medium_f1_mean"], 2),
             gb_high_f1=f(cvt["High_f1_mean"], 2), gb_med_prec=f(cvt["Medium_precision_mean"], 2),
             gb_med_rec=f(cvt["Medium_recall_mean"], 2))
    v.update(rule_extra_exact=pct(ds["rule_plus_lizard_extra_exact_agreement"]),
             php_extra_share=pct(ds["share_with_lizard_extra_by_language"]["PHP"]),
             js_extra_share=pct(ds["share_with_lizard_extra_by_language"]["JavaScript"]),
             band_moves=n(ds["band_changes_without_lizard_extra"]),
             rho_cc_nloc_noextra=f(ds["spearman_cc_nloc_without_lizard_extra"]))
    v["pct_cc1"] = pct((df["ccn"] == 1).mean())
    v["pct_cc50"] = pct((df["ccn"] > 50).mean())
    mh = df["risk"].ne("Low").groupby(df["language"]).mean()
    v.update(js_medhigh=pct(mh["JavaScript"]), php_medhigh=pct(mh["PHP"]))
    dens = (10 * df["ccn"] / df["nloc"]).groupby(df["language"]).median()
    high = df[df["risk"] == "High"].groupby("language")["nloc"].median()
    v.update(js_cc_density=f"{dens['JavaScript']:.1f}", php_cc_density=f"{dens['PHP']:.1f}",
             js_high_nloc=f"{high['JavaScript']:.0f}", php_high_nloc=f"{high['PHP']:.0f}")

    rows = []
    risk = pd.crosstab(df["project"], df["risk"])
    for lang in ["JavaScript", "PHP"]:
        rows.append(f"| _{lang}_ | | | | |")
        for _, p in projects[projects["language"] == lang].iterrows():
            share = (risk.loc[p["project"], ["Medium", "High"]].sum()) / risk.loc[p["project"]].sum()
            dom = SHORT_DOMAIN.get(p["domain"], p["domain"])
            rows.append(f"| {p['project']} {p['version']} | {dom} | {p['kloc']:.1f} | {n(p['functions'])} | {pct(share)} |")
    tot_share = 1 - ds["risk_share"]["Low"]
    rows.append(f"| Total | | {ds['kloc_total']:.1f} | {n(ds['n_functions'])} | {pct(tot_share)} |")
    v["table_projects"] = "\n".join(rows)

    names = {"nloc": "NLOC", "ccn": "CC", "token_count": "Tokens", "parameter_count": "PARAM",
             "length": "Length", "halstead_volume": "Halstead $V$", "mi": "MI"}
    rows = []
    for col, label in names.items():
        cells = []
        for lang in ["JavaScript", "PHP"]:
            x = df.loc[df["language"] == lang, col]
            dec = 0 if col not in ("mi",) else 1
            fmt = (lambda y: f"{y:,.{dec}f}")
            cells.append(f"{fmt(x.median())} / {fmt(x.quantile(0.9))} / {fmt(x.max())}")
        rows.append(f"| {label} | {cells[0]} | {cells[1]} |")
    v["table_desc"] = "\n".join(rows)

    # ---------------------------------------------------------------- RQ1
    fun = pd.DataFrame(cor["function"])
    lev = pd.DataFrame(cor["levels"]).set_index(["level", "pair"])
    allf = fun[fun["scope"] == "All"].set_index("metric")

    def L(level, pair, key):
        return lev.loc[(level, pair), key]
    v.update(r_fun_loc=f(L("Function", "CC vs LOC", "pearson_r")), rho_fun_loc=f(L("Function", "CC vs LOC", "spearman_rho")),
             r_file_loc=f(L("File", "CC vs LOC", "pearson_r")), rho_file_loc=f(L("File", "CC vs LOC", "spearman_rho")),
             r_proj_loc=f(L("Project", "CC vs LOC", "pearson_r")), rho_proj_loc=f(L("Project", "CC vs LOC", "spearman_rho")),
             r_fun_mi=f(L("Function", "CC vs MI", "pearson_r")), rho_fun_mi=f(L("Function", "CC vs MI", "spearman_rho")),
             r_file_mi=f(L("File", "CC vs MI", "pearson_r")), rho_file_mi=f(L("File", "CC vs MI", "spearman_rho")),
             r_proj_mi=f(L("Project", "CC vs MI", "pearson_r")),
             r_proj_mi_ci=ci(L("Project", "CC vs MI", "pearson_lo"), L("Project", "CC vs MI", "pearson_hi")),
             n_file_level=n(L("File", "CC vs LOC", "n")),
             partial_mi=f(cor["partial_spearman_cc_mi_given_size"]),
             rho_mi_nocc=f(cor["spearman_cc_vs_mi_without_cc_term"]),
             partial_nloc_tokens=f(cor["partial_spearman_cc_nloc_given_tokens"]),
             r2_best=f"{100 * cor['share_variance_cc_explained_by_best_size_metric']:.0f}",
             r2_rest=f"{100 - round(100 * cor['share_variance_cc_explained_by_best_size_metric']):.0f}",
             rho_fun_tok=f(allf.loc["Token count", "spearman_rho"]), r_fun_len=f(allf.loc["Length", "pearson_r"]),
             rho_fun_len=f(allf.loc["Length", "spearman_rho"]))
    rows = []
    for metric, label in [("NLOC", "NLOC"), ("Token count", "Tokens"), ("Length", "Length"), ("PARAM", "PARAM"),
                          ("Halstead volume", "Halstead $V$"), ("Maintainability Index", "MI")]:
        a = allf.loc[metric]
        js = fun[(fun["scope"] == "JavaScript") & (fun["metric"] == metric)].iloc[0]
        ph = fun[(fun["scope"] == "PHP") & (fun["metric"] == metric)].iloc[0]
        rows.append(f"| {label} | {f(a['pearson_r'])} | {f(a['spearman_rho'])} | {f(js['spearman_rho'])} | {f(ph['spearman_rho'])} |")
    v["table_corr"] = "\n".join(rows)
    v["max_ci_halfwidth"] = f(max((fun["pearson_hi"] - fun["pearson_lo"]).max(),
                                  (fun["spearman_hi"] - fun["spearman_lo"]).max()) / 2, 3)
    rows = []
    for level, unit in [("Function", "Function"), ("File", "File"), ("Project", "Project")]:
        for pair, label in [("CC vs LOC", "CC–NLOC"), ("CC vs MI", "CC–MI")]:
            x = lev.loc[(level, pair)]
            rows.append(f"| {unit} | {label} | {n(x['n'])} | {f(x['pearson_r'])} {ci(x['pearson_lo'], x['pearson_hi'])} | {f(x['spearman_rho'])} |")
    v["table_levels"] = "\n".join(rows)

    # ---------------------------------------------------------------- RQ2
    cv = pd.read_csv(R / "classification_cv.csv").set_index("model")
    main = ["Naive Bayes", "Decision tree", "Random forest", "SVM", "Gradient boosting", "XGBoost"]
    refs = ["Majority class", "NLOC only (depth-2 tree)", "Random forest, class-balanced"]
    cols = ["accuracy", "macro_f1", "balanced_accuracy", "mcc", "Medium_recall", "High_recall"]
    best = {c: cv.loc[main, f"{c}_mean"].idxmax() for c in cols}
    rows = ["| _Compared models_ | | | | | | |"]
    for group, models in [("main", main), ("ref", refs)]:
        if group == "ref":
            rows.append("| _Reference models_ | | | | | | |")
        for m in models:
            cells = []
            for c in cols:
                txt = f"{f(cv.loc[m, c + '_mean'])} $\\pm$ {f(cv.loc[m, c + '_std'])}"
                cells.append(f"**{txt}**" if group == "main" and best[c] == m else txt)
            rows.append(f"| {m} | " + " | ".join(cells) + " |")
    v["table_cv"] = "\n".join(rows)
    strong = ["Gradient boosting", "XGBoost", "SVM", "Random forest"]
    gb = cv.loc["Gradient boosting"]
    fr = cls["friedman"]
    v.update(best_acc=pct(cv.loc[main, "accuracy_mean"].max()),
             acc_gain=f"{100 * (cv.loc[main, 'accuracy_mean'].max() - cv.loc['Majority class', 'accuracy_mean']):.1f}",
             best_f1=f(cv.loc[main, "macro_f1_mean"].max(), 2), gb_f1=f(gb["macro_f1_mean"]), gb_f1_sd=f(gb["macro_f1_std"]),
             med_recall_min=f(cv.loc[strong, "Medium_recall_mean"].min(), 2),
             med_recall_max=f(cv.loc[strong, "Medium_recall_mean"].max(), 2),
             high_recall_min=f(cv.loc[main, "High_recall_mean"].min(), 2),
             low_recall_min=f(cv.loc[main, "Low_recall_mean"].min(), 2),
             low_recall_max=f(cv.loc[main, "Low_recall_mean"].max(), 2),
             nloc_high_prec=f(cv.loc["NLOC only (depth-2 tree)", "High_precision_mean"], 2),
             gb_high_prec=f(cv.loc["Gradient boosting", "High_precision_mean"], 2),
             high_recall_max=f(cv.loc[main, "High_recall_mean"].max(), 2),
             maj_acc=pct(cv.loc["Majority class", "accuracy_mean"]),
             nloc_acc=pct(cv.loc["NLOC only (depth-2 tree)", "accuracy_mean"]),
             nloc_med_recall=f(cv.loc["NLOC only (depth-2 tree)", "Medium_recall_mean"], 2),
             nloc_high_recall=pct(cv.loc["NLOC only (depth-2 tree)", "High_recall_mean"]),
             nb_med_recall=pct(cv.loc["Naive Bayes", "Medium_recall_mean"]),
             rfb_med_recall=pct(cv.loc["Random forest, class-balanced", "Medium_recall_mean"]),
             friedman_chi2=f"{fr['chi2']:.1f}", friedman_p=pval(fr["p_value"]), cd=f"{fr['critical_difference']:.2f}",
             n_test=n(cls["test_size"]))
    mcn = pd.read_csv(R / "mcnemar_vs_random_forest.csv").set_index("model")
    g = mcn.loc["Gradient boosting"]
    v.update(mcn_gb_counts=f"{n(g['only_second_correct'])} versus {n(g['only_first_correct'])} discordant functions",
             mcn_gb_p=pval(g["p_value"]), mcn_svm_p=f"{mcn.loc['SVM', 'p_value']:.4f}",
             mcn_xgb_p=pval(mcn.loc["XGBoost", "p_value"]))

    # ---------------------------------------------------------------- RQ3
    t = pd.DataFrame(imp["table"])
    rows = []
    for _, r in t.iterrows():
        rows.append(f"| {r['feature']} | {f(r['spearman_rho'])} ({int(r['rank_spearman_rho'])}) | "
                    f"{f(r['impurity_importance'])} ({int(r['rank_impurity_importance'])}) | "
                    f"{f(r['permutation_importance'])} $\\pm$ {f(r['permutation_sd'])} ({int(r['rank_permutation_importance'])}) |")
    v["table_imp"] = "\n".join(rows)
    tau = imp["kendall_tau"]
    v.update(tau_rho_imp=f(tau["spearman_rho_vs_impurity_importance"], 2),
             tau_rho_perm=f(tau["spearman_rho_vs_permutation_importance"], 2),
             group_drop=f(imp["grouped_size_permutation_drop"]), f1_full=f(imp["cv_macro_f1_full"]),
             f1_reduced=f(imp["cv_macro_f1_reduced_nloc_param_lang"]), f1_tokens=f(imp["cv_macro_f1_token_count_only"]),
             heldout_f1_rf=f(imp["heldout_macro_f1"]))

    # ---------------------------------------------------------------- RQ4
    a1, a2, b = tm["A1_natural"], tm["A2_balanced"], tm["B_risk"]
    ho = tm["A2_balanced_holdout"]
    xl = tm["B_cross_language_mnb"]
    gx = pd.DataFrame(gen["cross_language"]).set_index("setting")

    def af(d):
        return f"{f(d['accuracy'])} / {f(d['macro_f1'])}"
    rows = [f"| A1: CC1–10, natural | {n(a1['n'])} | {af(a1['rule_reference'])} | {af(a1['mnb_bigrams'])} | {af(a1['random_forest_metrics'])} |",
            f"| A2: CC1–10, balanced | {n(a2['n'])} | {af(a2['rule_reference'])} | {af(a2['mnb_bigrams'])} | {af(a2['random_forest_metrics'])} |",
            f"| A2 holdout (80/20) | {n(round(a2['n'] * 0.2))} | – | {af(ho)} | – |",
            f"| B: Low/Med./High | {n(b['n'])} | {af(b['rule_reference'])} | {af(b['mnb_bigrams'])} | {af(b['random_forest_metrics'])} |",
            f"| B: JS $\\rightarrow$ PHP | {n(ds['functions_by_language']['PHP'])} | – | {af(xl['JavaScript->PHP'])} | {af(gx.loc['Train JavaScript, test PHP'])} |",
            f"| B: PHP $\\rightarrow$ JS | {n(ds['functions_by_language']['JavaScript'])} | – | {af(xl['PHP->JavaScript'])} | {af(gx.loc['Train PHP, test JavaScript'])} |"]
    v["table_text"] = "\n".join(rows)
    v.update(mnb_a2_acc=pct(a2["mnb_bigrams"]["accuracy"]), mnb_a2_f1=f(a2["mnb_bigrams"]["macro_f1"]),
             mnb_ho_acc=pct(ho["accuracy"]), mnb_a1_acc=pct(a1["mnb_bigrams"]["accuracy"]),
             mnb_a1_f1=f(a1["mnb_bigrams"]["macro_f1"]), mnb_a1_cc1_recall=f(a1["mnb_per_class"]["CC01"]["recall"], 2),
             mnb_a1_within1=pct(a1["within_one_level_mnb"]), mnb_a2_within1=pct(a2["within_one_level_mnb"]),
             rf_a2_acc=pct(a2["random_forest_metrics"]["accuracy"]), rf_a1_acc=pct(a1["random_forest_metrics"]["accuracy"]),
             rule_a1_acc=pct(a1["rule_reference"]["accuracy"]), rule_a2_acc=pct(a2["rule_reference"]["accuracy"]),
             rule_b_acc=pct(b["rule_reference"]["accuracy"]), rule_b_f1=f(b["rule_reference"]["macro_f1"]),
             mnb_b_acc=pct(b["mnb_bigrams"]["accuracy"]), mnb_b_f1=f(b["mnb_bigrams"]["macro_f1"]),
             rf_b_f1=f(b["random_forest_metrics"]["macro_f1"]),
             mnb_xl_js_php=f(xl["JavaScript->PHP"]["macro_f1"], 2), mnb_xl_php_js=f(xl["PHP->JavaScript"]["macro_f1"], 2))

    # ---------------------------------------------------------------- generalisation
    rows = []
    labels = {"Within JavaScript (10-fold CV)": "Within JS (10-fold CV)", "Within PHP (10-fold CV)": "Within PHP (10-fold CV)",
              "Train JavaScript, test PHP": "Train JS, test PHP", "Train PHP, test JavaScript": "Train PHP, test JS"}
    for setting, label in labels.items():
        r = gx.loc[setting]
        rows.append(f"| {label} | {f(r['macro_f1'])} | {f(r['mcc'])} | {f(r['Medium_recall'])} | {f(r['High_recall'])} |")
    lp = pd.DataFrame(gen["lopo"])
    med = lp[["macro_f1", "mcc", "Medium_recall", "High_recall"]].median()
    rows.append(f"| Leave one project out (median) | {f(med['macro_f1'])} | {f(med['mcc'])} | {f(med['Medium_recall'])} | {f(med['High_recall'])} |")
    v["table_gen"] = "\n".join(rows)
    lo, hi = lp.loc[lp["macro_f1"].idxmin()], lp.loc[lp["macro_f1"].idxmax()]
    lar = lp.set_index("project").loc["laravel"]
    v.update(laravel_n=n(lar["n"]), laravel_high=n(lar["High_support"]))
    big = lp[lp["n"] >= 1000]
    v.update(lopo_median=f(gen["lopo_macro_f1_median"]), lopo_min=f(lo["macro_f1"]), lopo_min_proj=lo["project"],
             lopo_min_n=n(lo["n"]), lopo_max=f(hi["macro_f1"]), lopo_max_proj=hi["project"],
             lopo_big_min=f(big["macro_f1"].min()), lopo_big_max=f(big["macro_f1"].max()), lopo_big_k=str(len(big)),
             lopo_wmcc=f(gen["lopo_weighted_mcc"]), lopo_mcc_median=f(gen["lopo_mcc_median"]),
             within_js_f1=f(gx.loc["Within JavaScript (10-fold CV)", "macro_f1"]),
             within_php_f1=f(gx.loc["Within PHP (10-fold CV)", "macro_f1"]),
             xl_js_php_f1=f(gx.loc["Train JavaScript, test PHP", "macro_f1"]),
             xl_php_js_f1=f(gx.loc["Train PHP, test JavaScript", "macro_f1"]),
             rf_pooled_f1=f(cv.loc["Random forest", "macro_f1_mean"]))

    # ---------------------------------------------------------------- RQ5
    fi, ut, pr = syn["fidelity"], syn["utility"], syn["privacy"]
    ks = fi["ks_statistic"]
    rr, rs = fi["risk_share_real"], fi["risk_share_synthetic"]
    trtr, tstr = ut["train_real_test_real"], ut["train_synthetic_test_real"]
    rows = [f"| Fidelity | KS, CC / NLOC / tokens | {f(ks['ccn'])} / {f(ks['nloc'])} / {f(ks['token_count'])} |",
            f"| | KS, PARAM / length | {f(ks['parameter_count'])} / {f(ks['length'])} |",
            f"| | Largest Spearman difference | {f(fi['max_abs_spearman_difference'])} |",
            f"| | Low / Med. / High, real (%) | {pct(rr['Low'])} / {pct(rr['Medium'])} / {pct(rr['High'])} |",
            f"| | Low / Med. / High, synthetic (%) | {pct(rs['Low'])} / {pct(rs['Medium'])} / {pct(rs['High'])} |",
            f"| Utility | Macro-F1, TRTR / TSTR | {f(trtr['macro_f1'])} / {f(tstr['macro_f1'])} |",
            f"| | MCC, TRTR / TSTR | {f(trtr['mcc'])} / {f(tstr['mcc'])} |",
            f"| | Medium recall, TRTR / TSTR | {f(trtr['Medium_recall'])} / {f(tstr['Medium_recall'])} |",
            f"| Privacy | Median DCR, synth. / holdout | {f(pr['median_dcr_synthetic'])} / {f(pr['median_dcr_holdout'])} |",
            f"| | Exact matches, synth. / holdout (%) | {pct(pr['exact_match_share_synthetic'])} / {pct(pr['exact_match_share_holdout'])} |",
            f"| | Unique records, synth. / holdout (%) | {pct(pr['unique_records_reproduced_by_synthetic'])} / {pct(pr['unique_records_also_in_holdout'])} |"]
    ab = syn["ablation"]
    a1, a2 = ab["one_copula_per_language_uncalibrated"], ab["per_risk_band_uncalibrated"]
    rows += [f"| Ablation | Per language only: TSTR F1 / $\\Delta\\rho$ | {f(a1['tstr_macro_f1'])} / {f(a1['max_abs_spearman_difference'])} |",
             f"| | Uncalibrated: TSTR F1 / $\\Delta\\rho$ | {f(a2['tstr_macro_f1'])} / {f(a2['max_abs_spearman_difference'])} |"]
    v.update(abl_lang_f1=f(a1["tstr_macro_f1"]), abl_lang_med=f(a1["tstr_Medium_recall"]),
             abl_band_rho=f(a2["max_abs_spearman_difference"]))
    v["table_syn"] = "\n".join(rows)
    v.update(syn_ks_max=f(max(ks.values()), 2), syn_ks_max3=f(max(ks.values())),
             syn_trtr_f1=f(trtr["macro_f1"], 2), syn_tstr_f1=f(tstr["macro_f1"], 2),
             syn_trtr_f1_3=f(trtr["macro_f1"]), syn_tstr_f1_3=f(tstr["macro_f1"]),
             syn_trtr_mcc=f(trtr["mcc"]), syn_tstr_mcc=f(tstr["mcc"]),
             syn_rho_diff=f(fi["max_abs_spearman_difference"]),
             syn_dcr_syn=f(pr["median_dcr_synthetic"]), syn_dcr_hold=f(pr["median_dcr_holdout"]),
             syn_exact_syn=pct(pr["exact_match_share_synthetic"]), syn_exact_hold=pct(pr["exact_match_share_holdout"]),
             syn_unique_syn=pct(pr["unique_records_reproduced_by_synthetic"]),
             syn_unique_hold=pct(pr["unique_records_also_in_holdout"]), syn_n=n(syn["n_train"]),
             syn_n_unique=n(pr["unique_train_records"]))
    return v


if __name__ == "__main__":
    for k, val in compute_values().items():
        if "\n" not in val:
            print(f"{k:24s} {val}")
