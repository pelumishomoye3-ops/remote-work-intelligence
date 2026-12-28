"""
02_validation_checks.py
Week 7 - Remote Work Intelligence (Track A: Data Analytics)
Author: Oluwapelumi Shomoye

Independent validation. This script does NOT use the cleaned files or the functions in
01_data_preparation.py. It reads the two RAW survey files again, recalculates key figures
with its own simple code, and compares them with the values shown on the Power BI dashboard.

Run from the project folder:
    python scripts/02_validation_checks.py --raw data_raw --out validation

Output: validation/validation_results.csv (also printed on screen)
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

TOL = 0.15   # allowed difference when comparing rounded percentages


def tidy(df):
    df.columns = df.columns.str.replace(r"\s+", " ", regex=True).str.strip()
    for c in df.select_dtypes(include=["object", "string"]).columns:
        df[c] = df[c].str.replace(r"\s+", " ", regex=True).str.strip()
    return df


def pct_value(x):
    if pd.isna(x):
        return np.nan
    m = re.match(r"^(\d+)%", x)
    if m:
        return float(m.group(1))
    if x.startswith("Less than 10%"):
        return 5.0
    return 0.0 if (x.startswith("Rarely or never") or "not" in x.lower()) else np.nan


def share(mask, base):
    """percentage of True values in mask among the rows in base (a boolean Series)."""
    return round(mask[base].mean() * 100, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data_raw")
    ap.add_argument("--out", default="validation")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)

    a20 = tidy(pd.read_csv(Path(a.raw) / "2020_rws.csv"))
    a21 = tidy(pd.read_csv(Path(a.raw) / "2021_rws.csv"))
    c20, c21 = a20.columns, a21.columns
    rows = []

    def add(kpi, year, denominator, python_value, powerbi_value=None, unit="%"):
        rows.append({"KPI": kpi, "Year": year, "Denominator (who is counted)": denominator,
                     "Python value": python_value, "Power BI value": powerbi_value, "Unit": unit})

    # 1. respondent counts ------------------------------------------------------------
    add("Total survey respondents", "2020+2021", "All rows in both files", len(a20) + len(a21), 3019, "count")
    add("Respondents 2020", 2020, "All rows", len(a20), 1507, "count")
    add("Respondents 2021", 2021, "All rows", len(a21), 1512, "count")

    # 2. remote-working participation (reported period differs by year) --------------------
    p20 = a20[c20[20]].apply(pct_value)                  # last 3 months
    p21 = a21[c21[11]].apply(pct_value)                  # this year
    add("Remote participation (reported time above 0%)", 2020, "Answered, last 3 months", share(p20 > 0, p20.notna()), 97.9)
    add("Remote participation (reported time above 0%)", 2021, "Answered, this year", share(p21 > 0, p21.notna()), 90.3)

    # 3. future preference bands (denominator = people who answered) -------------------------
    f20, f21 = a20[c20[28]].apply(pct_value), a21[c21[13]].apply(pct_value)
    bands = {"None (0%)": lambda s: s == 0, "Under half (1-49%)": lambda s: (s > 0) & (s < 50),
             "Half (50%)": lambda s: s == 50, "Majority (over 50%)": lambda s: s > 50}
    pbi = {"None (0%)": (None, None), "Under half (1-49%)": (31.7, 32.3),
           "Half (50%)": (22.2, 18.5), "Majority (over 50%)": (39.7, 42.0)}
    for name, fn in bands.items():
        add(f"Future preference: {name}", 2020, "Answered the question", share(fn(f20), f20.notna()), pbi[name][0])
        add(f"Future preference: {name}", 2021, "Answered the question", share(fn(f21), f21.notna()), pbi[name][1])
    add("Answered future-preference question", 2020, "Non-blank answers", int(f20.notna().sum()), None, "count")
    add("Answered future-preference question", 2021, "Non-blank answers", int(f21.notna().sum()), None, "count")

    # 4. wanting more remote time than reported (same period) --------------------------------
    r20, q20 = a20[c20[20]].apply(pct_value), a20[c20[27]].apply(pct_value)
    r21, q21 = a21[c21[11]].apply(pct_value), a21[c21[12]].apply(pct_value)
    ok20, ok21 = r20.notna() & q20.notna(), r21.notna() & q21.notna()
    add("Prefer more remote time than reported", 2020, "Both answers present (last 3 months)", share(q20 > r20, ok20))
    add("Prefer more remote time than reported", 2021, "Both answers present (this year)", share(q21 > r21, ok21))

    # 5. self-reported productivity ------------------------------------------------------------
    def prod(s):
        def f(x):
            if pd.isna(x):
                return np.nan
            if "same" in x:
                return 0
            n = int(re.search(r"(\d+)%", x).group(1))
            return n if "more" in x else -n
        return s.apply(f)
    s20, s21 = prod(a20[c20[32]]), prod(a21[c21[107]])
    for label, fn, v20, v21 in (("More productive", lambda s: s > 0, 53.5, 63.9),
                                ("About the same", lambda s: s == 0, 29.0, 21.8),
                                ("Less productive", lambda s: s < 0, 17.5, 14.3)):
        add(f"Self-reported productivity: {label}", 2020, "Answered", share(fn(s20), s20.notna()), v20)
        add(f"Self-reported productivity: {label}", 2021, "Answered", share(fn(s21), s21.notna()), v21)

    # 6. agreement statements (denominator = people who answered that statement) ----------------
    agree = ["Strongly agree", "Somewhat agree"]
    stmts = [("Organisation encouraged remote working", 21, 25, 76.4, 62.8),
             ("Organisation was well prepared", 22, 26, 76.6, 69.1),
             ("Common for people to work remotely", 23, 27, 76.5, 67.1),
             ("Easy to get permission", 24, 28, 80.5, 69.4),
             ("Could easily collaborate remotely", 25, 29, 77.3, 69.8)]
    for name, i20, i21, v20, v21 in stmts:
        x, y = a20[c20[i20]].dropna(), a21[c21[i21]].dropna()
        add(f"Agree: {name}", 2020, "Answered (last 3 months)", round(x.isin(agree).mean() * 100, 1), v20)
        add(f"Agree: {name}", 2021, "Answered (last 6 months)", round(y.isin(agree).mean() * 100, 1), v21)
    x = a20[c20[26]].dropna()
    add("Agree: Would recommend remote working", 2020, "Answered (last 3 months)", round(x.isin(agree).mean() * 100, 1), 75.3)
    for name, idx, v in (("Employer's remote policy suits me", 20, 68.5), ("Feel better on remote days", 93, 59.5),
                         ("More active on remote days", 94, 56.9)):
        y = a21[c21[idx]].dropna()
        add(f"Agree: {name}", 2021, "Answered", round(y.isin(agree).mean() * 100, 1), v)

    # 7. employer policy and hybrid (2021 only; check each denominator) ------------------------------
    pc = a21[c21[14]]
    add("Employer changed remote policy: Yes", 2021, "All 2021 respondents", round((pc == "Yes").mean() * 100, 1), 72.9)
    att = a21[c21[18]]
    add("Employer requires workplace attendance: Yes", 2021, "All 2021 respondents", round((att == "Yes").mean() * 100, 1), 50.4)
    add("Employer requires workplace attendance: No", 2021, "All 2021 respondents", round((att == "No").mean() * 100, 1), 36.5)
    add("Employer requires workplace attendance: Unsure", 2021, "All 2021 respondents", round((att == "Unsure").mean() * 100, 1), 13.1)
    hy = a21[c21[15]]
    add("Worked partly remote, partly at workplace: Yes", 2021, "All 2021 respondents", round((hy == "Yes").mean() * 100, 1), None)
    add("Hybrid questions answered (frequency)", 2021, "Only those who said Yes to hybrid", int(a21[c21[16]].notna().sum()), None, "count")
    add("Attendance-share question answered", 2021, "Only those whose employer requires attendance", int(a21[c21[19]].notna().sum()), None, "count")
    hf, hp = a21[c21[16]].apply(pct_value), a21[c21[17]].apply(pct_value)
    add("Hybrid frequency: Under half (1-49%)", 2021, "Hybrid workers who answered", share((hf > 0) & (hf < 50), hf.notna()), 65.5)
    add("Hybrid frequency: Half (50%)", 2021, "Hybrid workers who answered", share(hf == 50, hf.notna()), 14.5)
    add("Hybrid frequency: Majority (over 50%)", 2021, "Hybrid workers who answered", share(hf > 50, hf.notna()), 20.0)
    add("Preferred hybrid frequency: Under half (1-49%)", 2021, "Hybrid workers who answered", share((hp > 0) & (hp < 50), hp.notna()), 55.7)
    add("Preferred hybrid frequency: Half (50%)", 2021, "Hybrid workers who answered", share(hp == 50, hp.notna()), 20.0)
    add("Preferred hybrid frequency: Majority (over 50%)", 2021, "Hybrid workers who answered", share(hp > 50, hp.notna()), 24.3)
    pf = a21[c21[24]].dropna()
    for lab, v in (("Strongly Positive", 35.6), ("Somewhat Positive", 33.9), ("Neither positive nor negative", 19.6),
                   ("Somewhat Negative", 7.1), ("Strongly Negative", 3.7)):
        add(f"Feeling about employer's policy: {lab}", 2021, "All who answered", round((pf == lab).mean() * 100, 1), v)

    # 8. remote-day hours (impossible values removed: below 0 or above 24) ---------------------------
    for year, df, idx, pbi_commute, pbi_work in ((2020, a20, (37, 38), 0.6, 7.8), (2021, a21, (42, 43), 1.2, 8.1)):
        for lab, i, v in (("commuting and preparing", idx[0], pbi_commute), ("working", idx[1], pbi_work)):
            h = pd.to_numeric(df.iloc[:, i], errors="coerce")
            h = h[(h >= 0) & (h <= 24)]
            add(f"Average remote-day hours: {lab}", year, "Valid answers only (0 to 24 hours)", round(h.mean(), 1), v, "hours")

    # 9. barriers (2020 best-worst questions) ------------------------------------------------------------
    def barrier_share(df, pairs, item, col_pos):
        hit = shown = 0
        for p in pairs:
            s = df.iloc[:, p[col_pos]].dropna()
            if item in set(s.unique()):
                shown += len(s)
                hit += int((s == item).sum())
        return round(hit / shown * 100, 1)
    pairs = [(41 + 2 * k, 42 + 2 * k) for k in range(10)]
    add("Barrier chosen most significant: Lack of motivation", 2020, "Times shown", barrier_share(a20, pairs, "Lack of motivation", 0), 36.7)
    add("Barrier chosen most significant: Feeling left out and/or isolated", 2020, "Times shown",
        barrier_share(a20, pairs, "Feeling left out and/or isolated", 0), 25.9)
    add("Barrier chosen least significant: Lack of motivation", 2020, "Times shown", barrier_share(a20, pairs, "Lack of motivation", 1), 39.9)
    add("Barrier chosen least significant: Caring responsibilities", 2020, "Times shown",
        barrier_share(a20, pairs, "Caring responsibilities", 1), 27.0)

    res = pd.DataFrame(rows)
    res["Difference"] = (res["Python value"] - res["Power BI value"]).round(2)
    res["Result"] = np.where(res["Power BI value"].isna(), "Python only (no dashboard value)",
                             np.where(res["Difference"].abs() <= TOL, "MATCH", "CHECK"))
    res.to_csv(out / "validation_results.csv", index=False)
    pd.set_option("display.width", 250, "display.max_colwidth", 60, "display.max_rows", 200)
    print(res[["KPI", "Year", "Python value", "Power BI value", "Result"]].to_string(index=False))
    print("\nMATCH:", int((res["Result"] == "MATCH").sum()), " CHECK:", int((res["Result"] == "CHECK").sum()),
          " Python only:", int(res["Result"].str.startswith("Python").sum()))


if __name__ == "__main__":
    main()
