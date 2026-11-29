"""
Top skills by role - corrected version (distinct postings, word-boundary matching).

Why this exists
---------------
The first pipeline (normalize_skills.py -> analyze_top_skills.py / analyze_skills_by_role.py)
had three issues that inflated the headline numbers:
  1. Counts were ROWS in the skills table, not distinct postings. A posting listing both
     "sql" and "postgresql" was counted twice, so "sql (9300 postings)" was really
     9,300 rows. Distinct postings: about 5,600 (46% of 12,217).
  2. Normalization used substring matching ("ml" matched html, xml, yaml, mlops;
     "sql" matched nosql).
  3. Role tables used exact titles only (e.g. "data engineer"), so "senior data engineer"
     was excluded and role samples were tiny (150 / 128 / 49 postings).

This script fixes all three:
  - word-boundary alias rules (nosql is NOT sql; mlops/xml/html are NOT machine learning)
  - one count per (posting, skill)
  - roles = postings whose cleaned title CONTAINS the role phrase

Usage (from the project root):   python src/skills_by_role_v2.py
Output: data/top_skills_by_role_v2.csv  (role, skill, postings, role_postings, pct_of_role)
"""
import re
import pandas as pd

JOBS = "data/job_postings_cleaned.csv"
SKILLS = "data/job_skills_normalized.csv"   # only the raw `skill` column is used
OUT = "data/top_skills_by_role_v2.csv"
TOP_N = 10

# (label, regex applied to the lower-cased raw skill). First match wins.
RULES = [
    ("SQL", r"(?<![a-z])(?<!no)(sql|mysql|postgres(ql)?|sqlite|t-?sql|pl/?sql|mssql)(?![a-z])"),
    ("Python", r"(?<![a-z])python ?3?( programming)?(?![a-z])"),
    ("Machine learning", r"machine learning|(?<![a-z])ml(?![a-z])"),
    ("Data engineering", r"data engineering|data pipelines?|(?<![a-z])etls?(?![a-z])"),
    ("AWS", r"(?<![a-z])(aws|amazon web services)(?![a-z])"),
    ("Azure", r"(?<![a-z])(azure|microsoft azure)(?![a-z])"),
    ("GCP", r"(?<![a-z])(gcp|google cloud)(?![a-z])"),
    ("Spark", r"(?<![a-z])(spark|pyspark|apache spark)(?![a-z])"),
    ("Data analysis", r"^data analy(sis|tics)$"),
    ("Data visualization", r"^data visuali[sz]ation$"),
    ("Communication", r"^communication( skills)?$"),
    ("Power BI", r"power ?bi"),
    ("Tableau", r"tableau"),
    ("Excel", r"(?<![a-z])excel(?![a-z])"),
    ("Statistics", r"^statistic(s|al analysis|al modeling)?$"),
    ("R", r"^r$"),
    ("Java", r"^java$"),
    ("Docker", r"^docker$"),
    ("Snowflake", r"snowflake"),
    ("TensorFlow", r"tensorflow"),
    ("PyTorch", r"pytorch"),
    ("Deep learning", r"deep learning"),
    ("NLP", r"^nlp$|natural language processing"),
    ("Project management", r"^project management$"),
    ("Data modeling", r"^data model(l)?ing$"),
    ("Data warehousing", r"^data warehous(e|ing)$"),
]
COMPILED = [(label, re.compile(rx)) for label, rx in RULES]

# Display names for skills that are kept as listed (no alias rule)
DISPLAY = {
    "nosql": "NoSQL", "scikitlearn": "Scikit-learn", "numpy": "NumPy", "pandas": "Pandas",
    "scala": "Scala", "hadoop": "Hadoop", "kafka": "Kafka", "redshift": "Redshift",
    "cloud computing": "Cloud computing", "data science": "Data science",
    "data mining": "Data mining", "data management": "Data management",
    "problem solving": "Problem solving", "analytical skills": "Analytical skills",
    "business intelligence": "Business intelligence", "reporting": "Reporting",
    "teamwork": "Teamwork", "data governance": "Data governance",
    "computer science": "Computer science", "artificial intelligence": "Artificial intelligence",
    "mathematics": "Mathematics", "data preparation": "Data preparation", "etl": "ETL",
}

ROLES = {
    "Data analyst": "data analyst",
    "Data scientist": "data scientist",
    "Data engineer": "data engineer",
    "Machine learning engineer": "machine learning engineer",
}


def canonical(raw: str) -> str:
    for label, rx in COMPILED:
        if rx.search(raw):
            return label
    return DISPLAY.get(raw, raw[:1].upper() + raw[1:])


def main() -> None:
    jobs = pd.read_csv(JOBS)
    jobs.columns = jobs.columns.str.strip()
    skills = pd.read_csv(SKILLS, usecols=["job_link", "skill"]).dropna()
    skills["raw"] = skills["skill"].str.lower().str.strip()
    mapping = {s: canonical(s) for s in skills["raw"].unique()}
    skills["skill_canonical"] = skills["raw"].map(mapping)

    # one row per (posting, skill)
    distinct = skills.drop_duplicates(["job_link", "skill_canonical"])

    titles = jobs.set_index("job_link")["job_title_clean"].str.lower()
    out_rows = []
    groups = {"All postings": set(jobs["job_link"])}
    for role, phrase in ROLES.items():
        groups[role] = set(titles[titles.str.contains(phrase, regex=False)].index)

    for role, links in groups.items():
        n = len(links)
        top = distinct[distinct["job_link"].isin(links)]["skill_canonical"].value_counts().head(TOP_N)
        for skill, count in top.items():
            out_rows.append({"role": role, "skill": skill, "postings": int(count),
                             "role_postings": n, "pct_of_role": round(100 * count / n, 1)})
        print(f"\n{role} ({n} postings)")
        for skill, count in top.items():
            print(f"  {skill:22s} {count:6d}  {100 * count / n:5.1f}%")

    pd.DataFrame(out_rows).to_csv(OUT, index=False)
    print(f"\nSaved {OUT}")


if __name__ == "__main__":
    main()
