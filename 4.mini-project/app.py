import json
import os
import re
from collections import Counter

import pandas as pd
import streamlit as st
from dotenv import load_dotenv
from groq import Groq

load_dotenv()

st.set_page_config(page_title="Job Posting Skill Extractor", page_icon="🧭", layout="wide")
st.title("🧭 Job Posting Skill Extractor")
st.caption("Extract skills from job descriptions and discover which skills are most in demand.")

REQUIRED_COLUMNS = ["job_id", "company", "role", "location", "experience", "description"]

# Canonical skill names and accepted forms. Keep this list transparent and editable.
SYNONYMS = {
    "JavaScript": ["javascript", "js"],
    "TypeScript": ["typescript", "ts"],
    "Machine Learning": ["machine learning", "ml"],
    "Deep Learning": ["deep learning", "dl"],
    "Natural Language Processing": ["natural language processing", "nlp"],
    "Amazon Web Services": ["amazon web services", "aws"],
    "Microsoft Azure": ["microsoft azure", "azure"],
    "Cascading Style Sheets": ["cascading style sheets", "css", "css3"],
    "HyperText Markup Language": ["hypertext markup language", "html", "html5"],
    "Structured Query Language": ["structured query language", "sql"],
    "Representational State Transfer": ["representational state transfer", "rest api", "rest apis"],
    "Continuous Integration and Continuous Deployment": [
        "continuous integration and continuous deployment", "ci/cd", "continuous integration", "continuous deployment"
    ],
    "Object-Oriented Programming": ["object-oriented programming", "oop"],
    "User Interface": ["user interface", "ui"],
    "Application Programming Interface": ["application programming interface", "api", "apis"],
    "Natural Language Toolkit": ["natural language toolkit", "nltk"],
}

def normalise_skill(skill: str) -> str:
    """Return a canonical synonym label when one is defined."""
    cleaned = re.sub(r"\s+", " ", str(skill)).strip()
    low = cleaned.lower()
    for canonical, forms in SYNONYMS.items():
        if low == canonical.lower() or low in forms:
            return canonical
    return cleaned

def contains_phrase(text: str, phrase: str) -> bool:
    """Word-boundary check avoids accepting a skill as part of a larger word."""
    return re.search(r"(?<!\w)" + re.escape(phrase) + r"(?!\w)", text, flags=re.IGNORECASE) is not None

def verify_skill(skill: str, description: str) -> bool:
    """A skill must appear in the source description or via an explicitly listed synonym."""
    canonical = normalise_skill(skill)
    candidates = [skill, canonical]
    for name, forms in SYNONYMS.items():
        if canonical == name:
            candidates.extend(forms)
    # Also check aliases for a model-returned alias.
    for name, forms in SYNONYMS.items():
        if str(skill).strip().lower() in forms:
            candidates.extend([name] + forms)
    return any(contains_phrase(description, candidate) for candidate in set(candidates) if candidate)

def get_api_key():
    api_key = os.getenv("GROQ_API_KEY")

    if api_key:
        return api_key

    try:
        return st.secrets.get("GROQ_API_KEY", "")
    except Exception:
        return ""

def extract_skills(description: str, model: str, api_key: str):
    client = Groq(api_key=api_key)
    prompt = f"""
Extract only skills explicitly mentioned in the job description below.
Return valid JSON only, using this exact shape:
{{"technical_skills": ["skill"], "soft_skills": ["skill"]}}
Do not infer skills from the job title or general responsibilities.
Keep each skill concise. Do not add explanations.

JOB DESCRIPTION:
{description}
"""
    response = client.chat.completions.create(
        model=model,
        temperature=0,
        response_format={"type": "json_object"},
        messages=[
            {"role": "system", "content": "You extract evidence-based skills from job postings. Never invent skills."},
            {"role": "user", "content": prompt},
        ],
    )
    raw = response.choices[0].message.content
    parsed = json.loads(raw)
    technical = parsed.get("technical_skills", [])
    soft = parsed.get("soft_skills", [])
    if not isinstance(technical, list) or not isinstance(soft, list):
        raise ValueError("AI output must contain technical_skills and soft_skills arrays.")
    return technical, soft

def safe_list(value):
    return value if isinstance(value, list) else []

api_key = get_api_key()
model = st.sidebar.text_input("Groq model", value="llama-3.3-70b-versatile")
st.sidebar.markdown("Add `GROQ_API_KEY` to `.env` locally or Streamlit app Secrets after deployment.")
uploaded = st.file_uploader("Upload job_postings.csv", type=["csv"])
use_sample = st.checkbox("Use the included sample dataset", value=uploaded is None)

if uploaded is not None:
    try:
        df = pd.read_csv(uploaded)
    except Exception as exc:
        st.error(f"Could not read this CSV: {exc}")
        st.stop()
elif use_sample:
    df = pd.read_csv("data/job_postings.csv")
else:
    st.info("Upload a CSV or select the included sample dataset.")
    st.stop()

if df.empty:
    st.error("The uploaded CSV is empty.")
    st.stop()

missing = [column for column in REQUIRED_COLUMNS if column not in df.columns]
if missing:
    st.error("Missing required columns: " + ", ".join(missing))
    st.caption("Required columns: " + ", ".join(REQUIRED_COLUMNS))
    st.stop()

df = df[REQUIRED_COLUMNS].copy()
df["description"] = df["description"].fillna("").astype(str)
df["role"] = df["role"].fillna("").astype(str)
st.subheader("Dataset preview")
st.write(f"{len(df)} job postings loaded.")
st.dataframe(df.head(10), use_container_width=True)

if "results" not in st.session_state:
    st.session_state.results = None

if st.button("🚀 Extract skills", type="primary", disabled=not api_key):
    if not api_key:
        st.error("Groq API key is missing. Add GROQ_API_KEY to `.env` or Streamlit Secrets.")
    else:
        records = []
        dropped_total = 0
        progress = st.progress(0)
        status = st.empty()
        for index, row in df.iterrows():
            status.write(f"Extracting {index + 1} of {len(df)}: {row['role']}")
            if not row["description"].strip():
                records.append({
                    "job_id": row["job_id"], "role": row["role"], "company": row["company"],
                    "technical_skills": [], "soft_skills": [], "all_skills": []
                })
                progress.progress((len(records)) / len(df))
                continue
            try:
                technical, soft = extract_skills(row["description"], model, api_key)
                original = [(str(s).strip(), "Technical") for s in safe_list(technical)]
                original += [(str(s).strip(), "Soft") for s in safe_list(soft)]
                accepted = []
                for skill, category in original:
                    if not skill:
                        continue
                    if verify_skill(skill, row["description"]):
                        accepted.append((normalise_skill(skill), category))
                    else:
                        dropped_total += 1
                # De-duplicate while preserving first category.
                seen = set()
                clean = []
                for skill, category in accepted:
                    key = skill.lower()
                    if key not in seen:
                        clean.append((skill, category)); seen.add(key)
                records.append({
                    "job_id": row["job_id"], "role": row["role"], "company": row["company"],
                    "technical_skills": [s for s,c in clean if c == "Technical"],
                    "soft_skills": [s for s,c in clean if c == "Soft"],
                    "all_skills": [s for s,c in clean],
                })
            except Exception as exc:
                st.warning(f"Could not process {row['job_id']}: {exc}")
                records.append({
                    "job_id": row["job_id"], "role": row["role"], "company": row["company"],
                    "technical_skills": [], "soft_skills": [], "all_skills": []
                })
            progress.progress(len(records) / len(df))
        st.session_state.results = {"records": records, "dropped": dropped_total}
        status.success("Extraction finished.")

result = st.session_state.results
if result:
    records = result["records"]
    st.subheader("Extraction results")
    st.metric("Skills dropped by source verification", result["dropped"])
    flattened = []
    for record in records:
        for skill in record["technical_skills"]:
            flattened.append({"job_id": record["job_id"], "role": record["role"], "company": record["company"], "skill": skill, "category": "Technical"})
        for skill in record["soft_skills"]:
            flattened.append({"job_id": record["job_id"], "role": record["role"], "company": record["company"], "skill": skill, "category": "Soft"})
    skills_df = pd.DataFrame(flattened, columns=["job_id", "role", "company", "skill", "category"])
    if skills_df.empty:
        st.warning("No verified skills were extracted. Check the API response and descriptions.")
    else:
        selected_role = st.selectbox("Select a role", sorted([r for r in df["role"].unique() if r]))
        role_skills = skills_df[skills_df["role"] == selected_role]
        counts = role_skills.groupby("skill")["job_id"].nunique().sort_values(ascending=False).head(10)
        left, right = st.columns([2, 1])
        with left:
            st.markdown(f"**Top 10 skills for {selected_role}**")
            st.bar_chart(counts)
        with right:
            st.markdown("**Role summary**")
            total_jobs = df[df["role"] == selected_role]["job_id"].nunique()
            st.write(f"{total_jobs} job postings were analysed for this role.")
            if len(counts):
                st.write("Most frequently mentioned verified skills:")
                st.write(", ".join([f"{name} ({count})" for name, count in counts.items()]))
        st.markdown("**Extracted skills table**")
        st.dataframe(skills_df, use_container_width=True)
        st.download_button(
            "⬇️ Download extracted skills CSV",
            data=skills_df.to_csv(index=False).encode("utf-8"),
            file_name="extracted_skills.csv",
            mime="text/csv",
        )
else:
    st.info("Add your Groq API key, then click **Extract skills** to run the AI workflow.")

st.divider()
st.caption("Counts and charts are computed with pandas. The AI extracts candidates; Python verifies each skill against its source description.")
