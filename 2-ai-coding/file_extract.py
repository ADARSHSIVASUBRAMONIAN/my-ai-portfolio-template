"""Invoice extractor: Groq + Streamlit (run locally).
Run:  streamlit run file_extract.py
"""
import json
import os
import re
from pathlib import Path

import streamlit as st
from groq import Groq

BASE = Path(__file__).parent
LOG_FILE = BASE / "log.md"
SAMPLES = BASE / "sample_invoices"
# Groq retired llama-3.3-70b-versatile (Aug 2026). Override with env var GROQ_MODEL if needed.
MODELS = [m for m in [os.getenv("GROQ_MODEL"), "openai/gpt-oss-20b", "openai/gpt-oss-120b"] if m]

PROMPT = """Extract these fields from the invoice email and reply with JSON only:
{"name": "<person billed / customer name>",
 "company_name": "<company issuing or receiving the invoice>",
 "payment": "<total billing amount with currency symbol>"}"""


def extract(text: str, api_key: str) -> dict:
    client = Groq(api_key=api_key)
    last_err = None
    for model in MODELS:
        try:
            resp = client.chat.completions.create(
                model=model,
                messages=[
                    {"role": "system", "content": PROMPT},
                    {"role": "user", "content": text},
                ],
                temperature=0,
            )
            raw = resp.choices[0].message.content or ""
            match = re.search(r"\{.*\}", raw, re.DOTALL)
            return json.loads(match.group(0))
        except Exception as e:  # try next model (e.g. model_not_found)
            last_err = e
    raise last_err


def append_log(row: dict) -> None:
    if not LOG_FILE.exists():
        LOG_FILE.write_text(
            "# Invoice Log\n\n| NAME | COMPANY NAME | PAYMENT |\n|------|--------------|---------|\n",
            encoding="utf-8",
        )
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(f"| {row.get('name','')} | {row.get('company_name','')} | {row.get('payment','')} |\n")


st.set_page_config(page_title="Invoice Extractor", page_icon="🧾")
st.title("🧾 Invoice Extractor (Groq + Streamlit)")

api_key = st.sidebar.text_input("GROQ API key", value=os.getenv("GROQ_API_KEY", ""), type="password")

source = st.radio("Input", ["Sample invoices", "Upload file", "Paste text"], horizontal=True)
text = ""
if source == "Sample invoices":
    files = sorted(SAMPLES.glob("*.txt"))
    choice = st.selectbox("Pick a sample", files, format_func=lambda p: p.name)
    if choice:
        text = choice.read_text(encoding="utf-8")
elif source == "Upload file":
    up = st.file_uploader("Upload .txt / .eml", type=["txt", "eml"])
    if up:
        text = up.read().decode("utf-8", errors="ignore")
else:
    text = st.text_area("Paste invoice mail", height=200)

if text:
    st.text_area("Mail content", text, height=220, disabled=True)

if st.button("Extract & log", disabled=not text):
    if not api_key:
        st.error("Enter your GROQ API key in the sidebar.")
    else:
        try:
            data = extract(text, api_key)
            st.success("Extracted")
            st.json(data)
            append_log(data)
        except Exception as e:
            st.error(f"Failed: {e}")

if source == "Sample invoices" and st.button("Extract ALL 5 samples & log"):
    if not api_key:
        st.error("Enter your GROQ API key in the sidebar.")
    else:
        for f in sorted(SAMPLES.glob("*.txt")):
            try:
                data = extract(f.read_text(encoding="utf-8"), api_key)
                append_log(data)
                st.write(f"{f.name}: {data}")
            except Exception as e:
                st.error(f"{f.name} failed: {e}")
        st.success(f"Saved to {LOG_FILE}")

st.subheader("log.md")
if LOG_FILE.exists():
    st.markdown(LOG_FILE.read_text(encoding="utf-8"))
    st.caption(f"File location: {LOG_FILE}")
