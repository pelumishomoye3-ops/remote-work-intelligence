# Remote Work Intelligence: Employee Productivity and Workplace Experience (2020-2021)

**Programme:** AnalystLab Africa, Experience Lab Internship, Week 7
**Track:** A, Data Analytics
**Author:** Oluwapelumi Shomoye

## Purpose

This project turns two remote-working survey files (2020 and 2021) into an interactive Power BI dashboard. It helps HR teams and workplace strategy staff see how much remote working employees report, how much they would prefer, how they rate their own productivity, what gets in the way, and how employers handle hybrid work.

The two files are treated as **separate survey samples**. Response IDs are not matched across years, so nothing in this project claims that the same people changed their views.

## What is in this folder

|Folder / file|What it holds|
|-|-|
|`data\_raw/`|Original `2020\_rws.csv` and `2021\_rws.csv` (never edited)|
|`data\_clean/`|Cleaned files, `cleaning\_log.csv`, `comparable\_questions.csv`<br />\| `analysis\_results/` \| Excel tables from the Python analysis (Tasks 2 to 6) \||
|`dashboard\_data/`|The eight tables loaded into Power BI|
|`scripts/01\_data\_preparation.py`|Cleans the raw files and builds every table the dashboard uses|
|`scripts/02\_validation\_checks.py`|Independent recalculation of key figures from the raw files|
|`dashboard/remote\_work\_dashboard.pbix`|The Power BI report (5 pages)|
|`dashboard/remote\_work\_theme.json`|Colour theme (View > Themes > Browse for themes)|
|`screenshots/`|Screenshots of each dashboard page|
|`validation/`|`validation\_results.csv` and the year-filter test screenshots|
|`docs/`|Data-quality assessment, KPI definitions, executive summary|

## Tools

Python 3 with pandas and NumPy, Jupyter Notebook, and Power BI Desktop (Power Query and DAX).

## How to reproduce it

1. Put `2020\_rws.csv` and `2021\_rws.csv` in `data\_raw/`.
2. Install the libraries: `pip install pandas numpy`
3. From the project folder run: `python scripts/01\_data\_preparation.py --raw data\_raw --out .`
This writes `data\_clean/` and `dashboard\_data/`. You should see tables of 3,019 / 25,488 / 24,192 / 27,038 / 1,512 rows.
4. Run the independent checks: `python scripts/02\_validation\_checks.py --raw data\_raw --out validation`
5. Open `dashboard/remote\_work\_dashboard.pbix`. If Power BI asks for the data, point each table to the matching file in `dashboard\_data/`.

## Method in short

* **Preparation:** removed extra spaces, renamed long question columns, added `survey\_year`, standardised labels that differed between years (for example industry names), converted percentage answers to numbers, and set impossible time values (below 0 or above 24 hours a day) and ages over 90 to missing. Rows were never deleted.
* **Comparability:** only questions with the same wording and meaning are compared across years (future remote-working preference, self-reported productivity, respondent profile). Reference periods differ for reported remote time (last 3 months in 2020, this year in 2021), and the barrier questions use different formats, so those are shown separately.
* **Denominators:** every percentage uses the people who were asked and answered. Blank answers are never counted as "No" or "disagree".
* **Dashboard model:** one `respondents` table linked to three detail tables (`fact\_agreement`, `fact\_time\_allocation`, `fact\_barrier\_change\_2021`) and `policy\_2021`. The three barrier summary tables are pre-calculated and not linked to the slicers.

## Dashboard pages

1. Remote Work Overview
2. Remote Work Preferences
3. Productivity and Employee Experience
4. Remote Work Barriers
5. Employer Policies and Hybrid Work

Survey year, Metro/Regional and organisation size slicers are available on the pages where they apply.

## Assumptions

* "Less than 10%" is coded as 5% and "Rarely or never" as 0% when averages are calculated.
* Productivity is the respondent's own opinion, scored from -50 (50% less productive) to +50 (50% more productive).
* Participation means a reported remote-working share above 0%.

## Limitations

* These are self-reported survey answers, not measured productivity or company performance.
* The surveys show associations, not causes.
* The samples are not shown to be nationally representative.
* Some questions have different wording, reference periods or answer options between years, so direct year-to-year comparisons are limited.
* Several 2021 questions were only asked of some people (hybrid workers, managers, employers that require attendance), so their results describe those groups only.
* Small groups (for example Mining, Agriculture, and the 65+ age group) give unreliable averages.

## Privacy

Only grouped fields are used (age groups instead of birth years). Response IDs are survey identifiers and are not linked to any person. Gender categories with very few respondents are combined.

