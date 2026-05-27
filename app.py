# ============================================================
#  FactScan India — WhatsApp Forward Fact Checker
#  Single file | Streamlit + Groq + SerpAPI
#  Built by Aditya Joshi
# ============================================================

import streamlit as st
import requests
import json
import os
from groq import Groq
from dotenv import load_dotenv

# Load your API keys from .env file
from pathlib import Path

env_path = Path(__file__).parent / ".env"
load_dotenv(dotenv_path=env_path)
GROQ_API_KEY = os.getenv("GROQ_API_KEY")
SERPAPI_API_KEY = os.getenv("SERPAPI_API_KEY")
st.write("Groq Key Loaded:", bool(GROQ_API_KEY))
st.write("SerpAPI Key Loaded:", bool(SERPAPI_API_KEY))
# ──────────────────────────────────────────────
#  PAGE CONFIG
# ──────────────────────────────────────────────
st.set_page_config(
    page_title="FactScan India",
    page_icon="🔍",
    layout="centered"
)

# ──────────────────────────────────────────────
#  CUSTOM CSS  (clean, minimal, modern)
# ──────────────────────────────────────────────
st.markdown("""
<style>
    #MainMenu {visibility: hidden;}
    footer     {visibility: hidden;}

    .block-container { max-width: 700px; padding-top: 2rem; }

    /* Header */
    .app-title {
        font-size: 2.2rem; font-weight: 900;
        color: #0f172a; text-align: center;
        letter-spacing: -0.5px; margin-bottom: 2px;
    }
    .app-sub {
        text-align: center; color: #64748b;
        font-size: 0.95rem; margin-bottom: 1.5rem;
    }

    /* Score card */
    .score-card {
        border-radius: 14px; padding: 1.5rem;
        text-align: center; margin: 1rem 0;
        border: 2px solid transparent;
    }
    .score-number {
        font-size: 3.2rem; font-weight: 900; line-height: 1;
    }
    .verdict-label {
        font-size: 1.1rem; font-weight: 700;
        margin-top: 5px; letter-spacing: 0.05em;
    }

    /* Claim cards */
    .claim-box {
        background: #f8fafc;
        border-left: 4px solid #94a3b8;
        border-radius: 0 10px 10px 0;
        padding: 0.85rem 1rem;
        margin-bottom: 0.55rem;
    }
    .claim-quote {
        font-style: italic; color: #334155;
        font-size: 0.88rem; margin-bottom: 5px;
    }
    .claim-verdict {
        font-size: 0.8rem; font-weight: 700;
        letter-spacing: 0.06em;
    }
    .claim-explain {
        font-size: 0.84rem; color: #475569;
        margin-top: 4px; line-height: 1.5;
    }

    /* Info box */
    .how-box {
        background: #f0f9ff; border: 1px solid #bae6fd;
        border-radius: 10px; padding: 0.9rem 1.1rem;
        font-size: 0.88rem; color: #0369a1;
        margin-bottom: 1rem;
    }

    /* Footer note */
    .footer-note {
        font-size: 0.75rem; color: #94a3b8;
        text-align: center; margin-top: 1.5rem;
    }
</style>
""", unsafe_allow_html=True)

# ──────────────────────────────────────────────
#  HELPER: Verdict → color config
# ──────────────────────────────────────────────
VERDICT_STYLES = {
    "TRUE":         {"color": "#16a34a", "bg": "#dcfce7", "border": "#86efac", "emoji": "✅"},
    "MOSTLY TRUE":  {"color": "#ca8a04", "bg": "#fefce8", "border": "#fde047", "emoji": "🟡"},
    "MISLEADING":   {"color": "#ea580c", "bg": "#fff7ed", "border": "#fdba74", "emoji": "⚠️"},
    "MOSTLY FALSE": {"color": "#dc2626", "bg": "#fef2f2", "border": "#fca5a5", "emoji": "❌"},
    "FALSE":        {"color": "#dc2626", "bg": "#fef2f2", "border": "#fca5a5", "emoji": "❌"},
    "UNVERIFIED":   {"color": "#6b7280", "bg": "#f9fafb", "border": "#d1d5db", "emoji": "❓"},
}

def get_style(verdict: str) -> dict:
    return VERDICT_STYLES.get(verdict.upper().strip(), VERDICT_STYLES["UNVERIFIED"])

# ──────────────────────────────────────────────
#  STEP 1: Extract claims using Groq
# ──────────────────────────────────────────────
def extract_claims(message: str) -> list:
    """Ask Groq to pull out the key factual claims from the WhatsApp message."""
    client = Groq(api_key=GROQ_API_KEY)

    prompt = f"""You are a fact-checking assistant for India.

Read this WhatsApp forward carefully and extract up to 4 key factual claims that can be verified online.

WhatsApp Message:
\"\"\"{message}\"\"\"

Rules:
- Return ONLY a JSON array of strings
- Maximum 4 claims
- Each claim must be a single checkable fact
- No explanation, no markdown, no extra text

Example output:
["The government announced free electricity for BPL families", "The scheme starts from January 2025"]

Return ONLY the JSON array:"""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1
    )

    raw = response.choices[0].message.content.strip()

    # Clean up if model adds markdown
    if "```" in raw:
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        claims = json.loads(raw)
        return claims[:4]  # max 4
    except Exception:
        # fallback: treat whole message as one claim
        return [message[:250]]

# ──────────────────────────────────────────────
#  STEP 2: Search each claim using SerpAPI
# ──────────────────────────────────────────────
def search_claim(claim: str) -> str:
    """Search the web for evidence about a claim using SerpAPI."""
    try:
        params = {
            "q": f"India fact check: {claim}",
            "api_key": SERPAPI_API_KEY,
            "num": 4,           # top 4 results
            "hl": "en",
            "gl": "in"          # India region
        }
        response = requests.get("https://serpapi.com/search", params=params, timeout=10)
        data = response.json()

        snippets = []
        # Pull snippets from organic results
        for r in data.get("organic_results", [])[:4]:
            title   = r.get("title", "")
            snippet = r.get("snippet", "")
            if snippet:
                snippets.append(f"{title}: {snippet}")

        if snippets:
            return " | ".join(snippets)
        else:
            return "No relevant search results found."

    except Exception as e:
        return f"Search failed: {str(e)}"

# ──────────────────────────────────────────────
#  STEP 3: Final analysis using Groq
# ──────────────────────────────────────────────
def analyze(original_message: str, claims_and_evidence: list) -> dict:
    """Ask Groq to analyze all evidence and return a final fact-check result."""
    client = Groq(api_key=GROQ_API_KEY)

    # Build the evidence block
    evidence_text = ""
    for i, item in enumerate(claims_and_evidence, 1):
        evidence_text += f"\nClaim {i}: {item['claim']}\nEvidence: {item['evidence']}\n"

    prompt = f"""You are an expert Indian fact-checker.

Analyze this WhatsApp forward based on the evidence found from web searches.

ORIGINAL MESSAGE:
\"\"\"{original_message}\"\"\"

EVIDENCE FOUND:
{evidence_text}

Return ONLY a valid JSON object in this exact format (no markdown, no explanation):
{{
  "credibility_score": <integer from 0 to 100>,
  "overall_verdict": "<one of: TRUE | MOSTLY TRUE | MISLEADING | MOSTLY FALSE | FALSE | UNVERIFIED>",
  "summary": "<2-3 sentences in plain English explaining your overall assessment>",
  "claim_analysis": [
    {{
      "claim": "<the claim text>",
      "verdict": "<TRUE | FALSE | MISLEADING | UNVERIFIED>",
      "explanation": "<1-2 sentences citing the evidence>"
    }}
  ]
}}

Scoring guide:
85-100 = Verified true
65-84  = Mostly accurate
45-64  = Misleading or mixed
20-44  = Mostly false
0-19   = Completely false / dangerous misinformation

Return ONLY the JSON. Nothing else."""

    response = client.chat.completions.create(
        model="llama-3.1-8b-instant",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.1
    )

    raw = response.choices[0].message.content.strip()

    # Clean markdown if present
    if "```" in raw:
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except Exception:
        return {
            "credibility_score": 50,
            "overall_verdict": "UNVERIFIED",
            "summary": "Analysis could not be completed. Please try again.",
            "claim_analysis": []
        }

# ──────────────────────────────────────────────
#  MAIN PIPELINE: Runs all 3 steps together
# ──────────────────────────────────────────────
def run_fact_check(message: str) -> dict:
    # Step 1: Extract claims
    claims = extract_claims(message)

    # Step 2: Search each claim
    claims_and_evidence = []
    for claim in claims:
        evidence = search_claim(claim)
        claims_and_evidence.append({"claim": claim, "evidence": evidence})

    # Step 3: Analyze
    result = analyze(message, claims_and_evidence)
    return result

# ──────────────────────────────────────────────
#  STREAMLIT UI
# ──────────────────────────────────────────────
def main():

    # Header
    st.markdown('<div class="app-title">🔍 FactScan India</div>', unsafe_allow_html=True)
    st.markdown('<div class="app-sub">AI-powered fact checker for WhatsApp forwards & viral messages</div>', unsafe_allow_html=True)

    # Info box
    st.markdown("""
    <div class="how-box">
        💡 <strong>How it works:</strong>
        Paste any WhatsApp forward → AI extracts key claims →
        searches live Indian news sources → gives you a credibility score
        with a claim-by-claim breakdown.
    </div>
    """, unsafe_allow_html=True)

    # Input box
    user_message = st.text_area(
        label="Paste your WhatsApp forward here 👇",
        placeholder='Example: "BREAKING: Government to give ₹5000 to all Aadhar card holders. Share this to 10 groups to register..."',
        height=150,
        key="message_input"
    )

    # Check button
    col1, col2, col3 = st.columns([1, 2, 1])
    with col2:
        check_btn = st.button("🔍 Check This Forward", use_container_width=True, type="primary")

    # Run fact check on button click
    if check_btn:

        # Validation
        if not user_message.strip():
            st.warning("⚠️ Please paste a WhatsApp message first.")
            return

        if len(user_message.strip()) < 20:
            st.warning("⚠️ Message is too short. Please paste the full forward.")
            return

        if not GROQ_API_KEY or not SERPAPI_API_KEY:
            st.error("❌ API keys missing! Please check your .env file.")
            return

        # Run the pipeline
        with st.spinner("🔎 Searching web and analyzing claims... (~15 seconds)"):
            result = run_fact_check(user_message.strip())

        # ── Display Results ──
        st.divider()

        score   = result.get("credibility_score", 50)
        verdict = result.get("overall_verdict", "UNVERIFIED")
        summary = result.get("summary", "")
        claims  = result.get("claim_analysis", [])

        # Score card
        cfg = get_style(verdict)
        st.markdown(f"""
        <div class="score-card" style="background:{cfg['bg']}; border-color:{cfg['border']};">
            <div class="score-number" style="color:{cfg['color']};">
                {score}<span style="font-size:1.4rem;">/100</span>
            </div>
            <div class="verdict-label" style="color:{cfg['color']};">
                {cfg['emoji']}&nbsp; {verdict}
            </div>
        </div>
        """, unsafe_allow_html=True)

        # Summary
        st.markdown("#### 📋 Overall Assessment")
        st.info(summary)

        # Claim breakdown
        if claims:
            st.markdown("#### 🔎 Claim-by-Claim Breakdown")
            for item in claims:
                c_verdict = item.get("verdict", "UNVERIFIED").upper()
                c_cfg     = get_style(c_verdict)
                c_claim   = item.get("claim", "")
                c_explain = item.get("explanation", "")
                st.markdown(f"""
                <div class="claim-box" style="border-left-color:{c_cfg['color']};">
                    <div class="claim-quote">"{c_claim}"</div>
                    <div class="claim-verdict" style="color:{c_cfg['color']};">
                        {c_cfg['emoji']} {c_verdict}
                    </div>
                    <div class="claim-explain">{c_explain}</div>
                </div>
                """, unsafe_allow_html=True)

        # Footer disclaimer
        st.markdown("""
        <div class="footer-note">
            ⚠️ FactScan India uses AI + live web search for analysis.
            Always cross-check with official sources.
            This is not professional journalism.
        </div>
        """, unsafe_allow_html=True)

# Run the app
if __name__ == "__main__":
    main()