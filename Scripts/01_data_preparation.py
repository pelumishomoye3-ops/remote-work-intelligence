"""
01_data_preparation.py
Week 7 - Remote Work Intelligence (Track A: Data Analytics)
Author: Oluwapelumi Shomoye

Reads the two raw survey files, cleans and standardises them, and writes:
  - data_clean/clean_2020.csv, clean_2021.csv, clean_combined_common.csv
  - data_clean/comparable_questions.csv, cleaning_log.csv
  - dashboard_data/*.csv  (the tables loaded into Power BI)

Run from the project folder:
    python scripts/01_data_preparation.py --raw data_raw --out .

Notes
  * Columns are selected by POSITION because the survey question text is very long.
  * The two surveys are treated as separate samples. Response IDs are never matched across years.
"""
import argparse
import re
from pathlib import Path

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------------------
# Column positions (0-based) -> short names
# ----------------------------------------------------------------------------------
NAMES_2020 = {
    0: "response_id", 1: "birth_year", 2: "gender", 3: "industry", 4: "industry_detailed",
    5: "occupation", 6: "occupation_detailed", 7: "org_size", 8: "manages_people", 9: "household",
    10: "job_tenure", 11: "metro_regional", 12: "remote_time_last_year", 19: "pref_time_last_year",
    20: "remote_time_last_3m", 27: "pref_time_last_3m", 28: "pref_future", 32: "productivity_remote",
    33: "wp_commute_hrs", 34: "wp_work_hrs", 35: "wp_personal_hrs", 36: "wp_caring_hrs",
    37: "rm_commute_hrs", 38: "rm_work_hrs", 39: "rm_personal_hrs", 40: "rm_caring_hrs",
    13: "org_encouraged_ly", 14: "org_prepared_ly", 15: "common_ly", 16: "easy_permission_ly",
    17: "collaborate_ly", 18: "recommend_ly",
    21: "org_encouraged_3m", 22: "org_prepared_3m", 23: "common_3m", 24: "easy_permission_3m",
    25: "collaborate_3m", 26: "recommend_3m",
}
NAMES_2021 = {
    0: "response_id", 1: "birth_year", 2: "gender", 3: "job_tenure", 4: "industry",
    5: "occupation_detailed", 6: "org_size", 7: "household", 8: "metro_regional",
    9: "remote_time_q4_2020", 10: "pref_time_q4_2020", 11: "remote_time_this_year",
    12: "pref_time_this_year", 13: "pref_future", 14: "policy_changed", 15: "hybrid_6m",
    16: "hybrid_freq", 17: "hybrid_pref_freq", 18: "policy_requires_attendance",
    19: "policy_required_share", 24: "policy_feeling", 32: "remote_good_for_employer",
    47: "paycut_interest", 48: "paycut_max", 96: "manages_people", 107: "productivity_remote",
    37: "wp_commute_hrs", 38: "wp_work_hrs", 39: "wp_caring_hrs", 40: "wp_personal_hrs", 41: "wp_sleep_hrs",
    42: "rm_commute_hrs", 43: "rm_work_hrs", 44: "rm_caring_hrs", 45: "rm_personal_hrs", 46: "rm_sleep_hrs",
    20: "policy_suits_me", 21: "choose_how_much", 22: "choose_days", 23: "manager_discretion",
    25: "org_encouraged_6m", 26: "org_prepared_6m", 27: "common_6m", 28: "easy_permission_6m",
    29: "collaborate_6m", 30: "reduces_promotion", 31: "more_breaks", 33: "most_supportive",
    93: "feel_better_remote", 94: "more_active_remote", 95: "feel_better_see_colleagues",
}

INDUSTRY_MAP = {
    "Accommodation and Food Services": "Accommodation and Food",
    "Administrative and Support Services": "Administrative and Support",
    "Arts and Recreation Services": "Arts and Recreation",
    "Electricity, Gas, Water and Waste Services": "Electricity, Gas, Water and Waste",
    "Financial and Insurance Services": "Financial and Insurance",
    "Professional, Scientific and Technical Services": "Professional, Scientific and Technical",
    "Rental, Hiring and Real Estate Services": "Rental, Hiring and Real Estate",
}
BAND_ORDER = ["None (0%)", "Under half (1-49%)", "Half (50%)", "Majority (over 50%)"]
ACTIVITIES = {"commute": "Preparing for work and commuting", "work": "Working",
              "personal": "Personal and family time", "caring": "Caring and domestic responsibilities"}


# ----------------------------------------------------------------------------------
# Helper functions
# ----------------------------------------------------------------------------------
def to_pct(x):
    """Convert a percentage-style answer to a number (0-100). 'Less than 10%' is coded 5."""
    if pd.isna(x):
        return np.nan
    m = re.match(r"^(\d+)%", x)
    if m:
        return float(m.group(1))
    if x.startswith("Less than 10%"):
        return 5.0
    if x.startswith("Rarely or never") or "not" in x.lower():
        return 0.0
    return np.nan


def band(x):
    if pd.isna(x):
        return np.nan
    if x == 0:
        return "None (0%)"
    if x < 50:
        return "Under half (1-49%)"
    if x == 50:
        return "Half (50%)"
    return "Majority (over 50%)"


def productivity_score(x):
    """-50 .. +50 : self-reported productivity when working remotely vs at the workplace."""
    if pd.isna(x):
        return np.nan
    if "same" in x:
        return 0
    n = int(re.search(r"(\d+)%", x).group(1))
    return n if "more" in x else -n


def maxdiff(d, pairs):
    """Share of times each barrier was chosen as most / least significant, out of the times it was shown."""
    most, least, den_m, den_l = {}, {}, {}, {}
    for mi, li in pairs:
        for idx, cnt, den in ((mi, most, den_m), (li, least, den_l)):
            s = d.iloc[:, idx].dropna()
            n = len(s)
            for item in s.unique():
                den[item] = den.get(item, 0) + n
            for item, k in s.value_counts().items():
                cnt[item] = cnt.get(item, 0) + k
    t = pd.DataFrame({"most_count": pd.Series(most), "least_count": pd.Series(least),
                      "most_den": pd.Series(den_m), "least_den": pd.Series(den_l)}).fillna(0)
    t["most_%"] = (t["most_count"] / t["most_den"] * 100).round(1)
    t["least_%"] = (t["least_count"] / t["least_den"] * 100).round(1)
    t["net_%"] = (t["most_%"] - t["least_%"]).round(1)
    out = t[["most_count", "least_count", "most_%", "least_%", "net_%"]].sort_values("net_%", ascending=False)
    return out.reset_index().rename(columns={"index": "barrier"})


# ----------------------------------------------------------------------------------
# Main steps
# ----------------------------------------------------------------------------------
def load_and_clean(raw_dir):
    d20 = pd.read_csv(raw_dir / "2020_rws.csv")
    d21 = pd.read_csv(raw_dir / "2021_rws.csv")
    print("Loaded:", d20.shape, d21.shape)

    for d in (d20, d21):                                   # remove extra and trailing spaces
        d.columns = d.columns.str.replace(r"\s+", " ", regex=True).str.strip()
        for c in d.select_dtypes(include=["object", "string"]).columns:
            d[c] = d[c].str.replace(r"\s+", " ", regex=True).str.strip()

    d20 = d20.rename(columns={d20.columns[i]: n for i, n in NAMES_2020.items()})
    d21 = d21.rename(columns={d21.columns[i]: n for i, n in NAMES_2021.items()})
    d20["survey_year"], d21["survey_year"] = 2020, 2021

    print("Duplicate Response IDs  2020:", int(d20["response_id"].duplicated().sum()),
          " 2021:", int(d21["response_id"].duplicated().sum()))

    # standardise labels so the two years can be compared
    d20["industry"] = d20["industry"].replace(INDUSTRY_MAP)
    d20["org_size"] = d20["org_size"].replace({"I am the only employee": "Sole trader / only employee"})
    d21["org_size"] = d21["org_size"].replace({"I am a sole trader/owner-operator": "Sole trader / only employee"})
    for d in (d20, d21):
        d["gender"] = d["gender"].replace({"Rather not say": "Prefer not to say",
                                           "I would rather not say": "Prefer not to say"})
    d21["occupation"] = (d21["occupation_detailed"].str.split(" - ").str[0]
                         .str.replace(r" workers$", "", regex=True))

    # percentage answers -> numbers
    cols20 = ["remote_time_last_year", "pref_time_last_year", "remote_time_last_3m", "pref_time_last_3m", "pref_future"]
    cols21 = ["remote_time_q4_2020", "pref_time_q4_2020", "remote_time_this_year", "pref_time_this_year",
              "pref_future", "hybrid_freq", "hybrid_pref_freq", "policy_required_share"]
    for d, cols in ((d20, cols20), (d21, cols21)):
        for c in cols:
            d[c + "_pct"] = d[c].apply(to_pct)
        d["pref_future_band"] = d["pref_future_pct"].apply(band)

    # self-reported productivity
    for d in (d20, d21):
        d["productivity_score"] = d["productivity_remote"].apply(productivity_score)
        d["productivity_group"] = pd.cut(d["productivity_score"], [-100, -1, 0, 100],
                                         labels=["Less productive", "About the same", "More productive"])

    # age groups (ages above 90 treated as entry errors)
    for d in (d20, d21):
        d["age"] = d["survey_year"] - d["birth_year"]
        d.loc[(d["age"] < 18) | (d["age"] > 90), "age"] = np.nan
        d["age_group"] = pd.cut(d["age"], [17, 24, 34, 44, 54, 64, 90],
                                labels=["18-24", "25-34", "35-44", "45-54", "55-64", "65+"])

    # time allocation: impossible values -> missing (rows are kept)
    for d in (d20, d21):
        for c in [c for c in d.columns if c.endswith("_hrs")]:
            d.loc[(d[c] < 0) | (d[c] > 24), c] = np.nan
        for prefix in ["wp_", "rm_"]:
            cols = [c for c in d.columns if c.startswith(prefix) and c.endswith("_hrs")]
            d.loc[d[cols].sum(axis=1) > 24.01, cols] = np.nan

    for d, y in ((d20, 2020), (d21, 2021)):
        d["respondent_key"] = f"{y}-" + d["response_id"].astype(str)   # key inside one year only
    return d20, d21


def make_documentation_tables():
    comparable = pd.DataFrame([
        ["Future preference (COVID cured)", "pref_future", "pref_future", "Yes", "Same wording"],
        ["Self-reported remote productivity", "productivity_remote", "productivity_remote", "Yes", "Same wording; self-reported"],
        ["Demographics and job profile", "age_group, gender, industry, occupation, org_size, household, metro_regional, manages_people", "same", "Yes", "After label standardising"],
        ["Daily hours (4 shared activities)", "wp_/rm_ hours", "wp_/rm_ hours", "With caution", "2021 also has sleep and adds to 24 hours"],
        ["Agreement statements (support, collaboration)", "*_3m", "*_6m", "With caution", "Reference period 3 months vs 6 months"],
        ["Remote time reported", "remote_time_last_year / last_3m", "remote_time_q4_2020 / this_year", "No", "Different reference periods"],
        ["Barriers", "most/least significant (best-worst)", "improved/worsened", "No", "Different question formats"],
        ["Employer policy, hybrid, pay cut, managers", "not asked", "2021 columns", "2021 only", "No 2020 equivalent"],
    ], columns=["Topic", "2020 column", "2021 column", "Comparable?", "Note"])
    log = pd.DataFrame({
        "decision": [
            "Added survey_year to both datasets",
            "Removed extra and trailing spaces from column names and answers",
            "Renamed key columns to short names (by position)",
            "Checked duplicate Response IDs inside each file (none found); IDs not matched across years",
            "Standardised industry, organisation size and gender labels across years",
            "Derived broad occupation for 2021 from the detailed occupation",
            "Converted percentage answers to numbers ('Less than 10%' = 5, 'Rarely or never' = 0)",
            "Created self-reported productivity score and group",
            "Created age groups; ages above 90 set to missing",
            "Set impossible daily hours to missing; rows with a daily total above 24 hours set to missing",
            "Left missing values as missing; percentages use the respondents who were asked"],
        "reason": [
            "Needed to tell the surveys apart",
            "Prevents identical answers being counted as different",
            "Question text is too long to use in code and Power BI",
            "Required data-quality check",
            "Labels meant the same thing but were written differently",
            "Only the detailed version existed in 2021",
            "Needed numbers for averages and comparison",
            "Productivity is self-reported, not measured output",
            "Privacy and easier filtering",
            "Prevents impossible values affecting averages",
            "Avoids counting missing answers as negative responses"]})
    return comparable, log


def export_dashboard_tables(d20, d21, dash):
    dash.mkdir(parents=True, exist_ok=True)
    r20, r21 = d20.copy(), d21.copy()
    r20["reported_remote_pct"], r20["preferred_same_period_pct"], r20["reported_period"] = \
        r20["remote_time_last_3m_pct"], r20["pref_time_last_3m_pct"], "Last 3 months"
    r21["reported_remote_pct"], r21["preferred_same_period_pct"], r21["reported_period"] = \
        r21["remote_time_this_year_pct"], r21["pref_time_this_year_pct"], "This year (2021)"
    cols = ["respondent_key", "survey_year", "response_id", "age_group", "gender", "industry", "occupation",
            "org_size", "household", "metro_regional", "manages_people", "pref_future_pct", "pref_future_band",
            "productivity_remote", "productivity_score", "productivity_group",
            "reported_remote_pct", "preferred_same_period_pct", "reported_period"]
    resp = pd.concat([r20[cols], r21[cols]], ignore_index=True)
    resp["gender"] = resp["gender"].replace({"Other": "Prefer not to say / Other",
                                             "Prefer not to say": "Prefer not to say / Other"})
    resp["reported_band"] = resp["reported_remote_pct"].apply(band)

    def flex(r):
        if pd.isna(r.reported_remote_pct) or pd.isna(r.preferred_same_period_pct):
            return np.nan
        if r.preferred_same_period_pct > r.reported_remote_pct:
            return "Prefer more"
        return "Same" if r.preferred_same_period_pct == r.reported_remote_pct else "Prefer less"
    resp["flexibility"] = resp.apply(flex, axis=1)
    resp.to_csv(dash / "respondents.csv", index=False)

    labels = {"org_encouraged": "Organisation encouraged remote working", "org_prepared": "Organisation was well prepared",
              "common": "Common for people to work remotely", "easy_permission": "Easy to get permission",
              "collaborate": "Could easily collaborate remotely", "recommend": "Would recommend remote working",
              "policy_suits_me": "Employer's remote policy suits me", "feel_better_remote": "Feel better on remote days",
              "more_active_remote": "More active on remote days",
              "feel_better_see_colleagues": "Feel better seeing colleagues in person",
              "more_breaks": "Take more regular breaks remotely",
              "reduces_promotion": "Remote working reduces chances of promotion"}
    parts = []
    for k in ["org_encouraged", "org_prepared", "common", "easy_permission", "collaborate", "recommend"]:
        parts.append(d20[["respondent_key", "survey_year"]].assign(statement=labels[k], period="Last 3 months", answer=d20[k + "_3m"]))
    for k in ["org_encouraged", "org_prepared", "common", "easy_permission", "collaborate"]:
        parts.append(d21[["respondent_key", "survey_year"]].assign(statement=labels[k], period="Last 6 months", answer=d21[k + "_6m"]))
    for k in ["policy_suits_me", "feel_better_remote", "more_active_remote", "feel_better_see_colleagues",
              "more_breaks", "reduces_promotion"]:
        parts.append(d21[["respondent_key", "survey_year"]].assign(statement=labels[k], period="2021 only", answer=d21[k]))
    agr = pd.concat(parts, ignore_index=True).dropna(subset=["answer"])       # blanks are not counted
    agr["agreement_group"] = agr["answer"].map({"Strongly agree": "Agree", "Somewhat agree": "Agree",
        "Neither agree nor disagree": "Neutral", "Somewhat disagree": "Disagree", "Strongly disagree": "Disagree"})
    agr.to_csv(dash / "fact_agreement.csv", index=False)

    rows = []
    for i in range(49, 65):
        c = d21.columns[i]
        rows.append(d21[["respondent_key"]].assign(barrier=c.split(" - ")[-1].strip(), answer=d21[c]))
    iw = pd.concat(rows, ignore_index=True)
    iw["change_group"] = iw["answer"].map({"Significantly improved": "Improved", "Somewhat improved": "Improved",
        "Stayed about the same": "Stayed the same", "Somewhat worsened": "Worsened",
        "Significantly worsened": "Worsened", "Not a barrier for me": "Not a barrier"})
    iw.to_csv(dash / "fact_barrier_change_2021.csv", index=False)

    tp = []
    for d in (d20, d21):
        for day_type, prefix in (("Workplace day", "wp_"), ("Remote day", "rm_")):
            for key, label in ACTIVITIES.items():
                tp.append(d[["respondent_key", "survey_year"]].assign(day_type=day_type, activity=label, hours=d[f"{prefix}{key}_hrs"]))
    for day_type, prefix in (("Workplace day", "wp_"), ("Remote day", "rm_")):
        tp.append(d21[["respondent_key", "survey_year"]].assign(day_type=day_type, activity="Sleep (2021 only)", hours=d21[f"{prefix}sleep_hrs"]))
    tim = pd.concat(tp, ignore_index=True).dropna(subset=["hours"])
    tim.to_csv(dash / "fact_time_allocation.csv", index=False)

    pol = d21[["respondent_key", "policy_changed", "hybrid_6m", "hybrid_freq_pct", "hybrid_pref_freq_pct",
               "policy_requires_attendance", "policy_required_share_pct", "policy_feeling", "remote_good_for_employer"]]
    pol.to_csv(dash / "policy_2021.csv", index=False)

    pairs2020 = [(41 + 2 * k, 42 + 2 * k) for k in range(10)]
    pairs2021 = [(65 + 2 * k, 66 + 2 * k) for k in range(14)]
    b20 = maxdiff(d20, pairs2020); b20["survey_year"] = 2020
    b21 = maxdiff(d21, pairs2021); b21["survey_year"] = 2021
    b20.to_csv(dash / "barrier_ranking_2020.csv", index=False)
    b21.to_csv(dash / "colleague_barriers_2021.csv", index=False)
    grp = []
    for col in ["metro_regional", "org_size", "age_group"]:
        for g in d20[col].dropna().unique():
            sub = d20[d20[col] == g]
            t = maxdiff(sub, pairs2020)
            t["group_type"], t["group"], t["respondents"] = col, g, len(sub)
            grp.append(t)
    pd.concat(grp, ignore_index=True).to_csv(dash / "barrier_by_group_2020.csv", index=False)
    print("Dashboard tables:", resp.shape, agr.shape, iw.shape, tim.shape, pol.shape)
    return resp


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw", default="data_raw", help="folder holding 2020_rws.csv and 2021_rws.csv")
    ap.add_argument("--out", default=".", help="project folder for data_clean and dashboard_data")
    a = ap.parse_args()
    raw, out = Path(a.raw), Path(a.out)
    clean = out / "data_clean"
    clean.mkdir(parents=True, exist_ok=True)

    d20, d21 = load_and_clean(raw)
    d20.to_csv(clean / "clean_2020.csv", index=False)
    d21.to_csv(clean / "clean_2021.csv", index=False)
    comparable, log = make_documentation_tables()
    comparable.to_csv(clean / "comparable_questions.csv", index=False)
    log.to_csv(clean / "cleaning_log.csv", index=False)
    resp = export_dashboard_tables(d20, d21, out / "dashboard_data")
    resp.to_csv(clean / "clean_combined_common.csv", index=False)
    print("Done. Files written to", out.resolve())


if __name__ == "__main__":
    main()
