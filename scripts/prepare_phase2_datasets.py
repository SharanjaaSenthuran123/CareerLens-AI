"""Reproducible Phase 2 occupational reference dataset preparation script.

Collects, cleans, and structures official reference data from:
1. ESCO (European Commission REST API, selectedVersion=v1.2.1)
2. O*NET 31.1 Database (December 2026 CSV Release, CC BY 4.0)

Important:
- Strictly prepares occupational reference data (NOT student records or ML labels).
- Does NOT integrate into the Streamlit application (`app.py`, `pages/`, `modules/`, `gemini/`).
- Preserves official source identifiers and keeps ESCO vs. O*NET semantics distinct.
- Uses no fabricated relationships or synthetic records.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import sys
import time
import zipfile
from collections import defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import requests

REPO_ROOT = Path(__file__).resolve().parent.parent
DATA_RAW = REPO_ROOT / "data" / "raw"
DATA_REF = REPO_ROOT / "data" / "reference"
DATA_PROC = REPO_ROOT / "data" / "processed"

ESCO_API_BASE = "https://ec.europa.eu/esco/api"
ESCO_SELECTED_VERSION = "v1.2.1"
ESCO_DOWNLOAD_PAGE = "https://esco.ec.europa.eu/en/use-esco/download"
ESCO_LICENCE_REF = "Commission Decision 2011/833/EU (https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX:32011D0833)"

ONET_VERSION = "O*NET 31.1"
ONET_RELEASE = "December 2026 Release"
ONET_ZIP_URL = "https://www.onetcenter.org/dl_files/database/db_31_1_csv.zip"
ONET_DATABASE_PAGE = "https://www.onetcenter.org/database.html"
ONET_LICENCE_URL = "https://www.onetcenter.org/license_db.html"
ONET_DICTIONARY_URL = "https://www.onetcenter.org/dictionary/31.1/csv/"

DEFAULT_SCRATCH_ZIP = Path(
    r"C:\Users\shara\.gemini\antigravity\brain\f7978f42-0f1a-44c9-8fc9-14650c9e8b69\scratch\downloads\db_31_1_csv.zip"
)
DEFAULT_SKILL_CACHE = Path(
    r"C:\Users\shara\.gemini\antigravity\brain\f7978f42-0f1a-44c9-8fc9-14650c9e8b69\scratch\downloads\esco_skill_cache.json"
)

# Evidence-based mappings verified against official ESCO & O*NET 31.1 descriptions and alternate titles.
CAREER_MAPPINGS: list[dict[str, str]] = [
    # 1. Data Scientist
    {
        "careerlens_category": "Data Scientist",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/258e46f9-0075-4a2e-adae-1ff0477e0f30",
        "source_occupation_label": "data scientist",
        "mapping_type": "Direct match",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official occupation label, description, and alternative labels",
        "justification": "Official ESCO occupation title is 'data scientist' (ISCO 2511.4); description covers finding/merging rich data sources, consistency, visualisation, mathematical modelling, and presenting insights.",
        "manual_mapping": "Yes",
        "limitations": "ESCO treats data scientist as a broad research-aligned occupation; specific tool stacks vary across industries.",
    },
    {
        "careerlens_category": "Data Scientist",
        "source": "O*NET",
        "source_occupation_id": "15-2051.00",
        "source_occupation_label": "Data Scientists",
        "mapping_type": "Direct match",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official O*NET-SOC title and description",
        "justification": "Official O*NET 31.1 occupation title is 'Data Scientists'; description covers data mining, modelling, NLP, machine learning, visualization, and reporting from large datasets.",
        "manual_mapping": "Yes",
        "limitations": "U.S. SOC occupational profile; combines generalist analytics and ML duties.",
    },
    # 2. Machine Learning Engineer
    {
        "careerlens_category": "Machine Learning Engineer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/35553663-deab-4d9a-bf22-15c1625d28e8",
        "source_occupation_label": "artificial intelligence engineer",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official alternative labels and description",
        "justification": "ESCO does not publish a separate 'machine learning engineer' occupation; 'artificial intelligence engineer' (2511.11) explicitly lists 'machine learning engineer' and 'machine learning systems designer' as official alternative labels.",
        "manual_mapping": "Yes",
        "limitations": "Broader AI engineering scope than ML-only roles; also overlaps with CareerLens category 'AI / NLP Engineer'.",
    },
    {
        "careerlens_category": "Machine Learning Engineer",
        "source": "O*NET",
        "source_occupation_id": "15-1221.00",
        "source_occupation_label": "Computer and Information Research Scientists",
        "mapping_type": "Related occupation",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of O*NET 31.1 job_titles.csv and occupation description",
        "justification": "O*NET 31.1 has no standalone 'Machine Learning Engineers' SOC code; official job_titles.csv maps 'Machine Learning Engineer' and 'Machine Learning Software Engineer' primarily to 15-1221.00.",
        "manual_mapping": "Yes",
        "limitations": "Parent occupation is significantly broader and research-focused (fundamental CS theory/design); skill ratings reflect the entire parent occupation, not ML engineers alone.",
    },
    # 3. Computer Vision Engineer
    {
        "careerlens_category": "Computer Vision Engineer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/1c5a45b9-440e-4726-b565-16a952abd341",
        "source_occupation_label": "computer vision engineer",
        "mapping_type": "Direct match",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official occupation label and description",
        "justification": "Official ESCO occupation title is 'computer vision engineer' (2511.2); description covers researching, designing, developing, and training AI/ML algorithms to understand digital images.",
        "manual_mapping": "Yes",
        "limitations": "Covers applied CV engineering broadly without separating research vs. embedded deployment tracks.",
    },
    {
        "careerlens_category": "Computer Vision Engineer",
        "source": "O*NET",
        "source_occupation_id": "15-1221.00",
        "source_occupation_label": "Computer and Information Research Scientists",
        "mapping_type": "Related occupation",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of O*NET 31.1 job_titles.csv and occupation description",
        "justification": "O*NET 31.1 has no standalone 'Computer Vision Engineers' occupation; official job_titles.csv maps 'Computer Vision Scientist' to 15-1221.00 (while a hardware-oriented 'Computer Vision Engineer' title appears under 17-2061.00).",
        "manual_mapping": "Yes",
        "limitations": "No direct O*NET equivalent exists; 15-1221.00 is a broad parent research occupation shared with ML Engineer and AI / NLP Engineer.",
    },
    # 4. Data Analyst
    {
        "careerlens_category": "Data Analyst",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/d3edb8f8-3a06-47a0-8fb9-9b212c006aa2",
        "source_occupation_label": "data analyst",
        "mapping_type": "Direct match",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official occupation label and description",
        "justification": "Official ESCO occupation title is 'data analyst' (2511.3); description covers importing, inspecting, cleaning, transforming, validating, modelling, and interpreting data for business goals.",
        "manual_mapping": "Yes",
        "limitations": "Includes some sector-specific alt labels (e.g., battery data analyst); core duties match general data analysis.",
    },
    {
        "careerlens_category": "Data Analyst",
        "source": "O*NET",
        "source_occupation_id": "15-2051.01",
        "source_occupation_label": "Business Intelligence Analysts",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of official O*NET 31.1 SOC descriptions",
        "justification": "O*NET 31.1 does not define a standalone general 'Data Analysts' occupation; 15-2051.01 focuses on querying data repositories, identifying patterns/trends, and generating periodic intelligence reports.",
        "manual_mapping": "Yes",
        "limitations": "Tilted toward financial/market BI reporting rather than all general/product data analysis roles.",
    },
    # 5. Software Engineer
    {
        "careerlens_category": "Software Engineer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/f2b15a0e-e65a-438a-affb-29b9d50b77d1",
        "source_occupation_label": "software developer",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official ESCO occupation description and search ranking",
        "justification": "ESCO represents general software engineering under 'software developer' (2512.4), covering implementing/programming software systems from specifications and designs.",
        "manual_mapping": "Yes",
        "limitations": "Title uses 'developer' rather than 'engineer'; excludes some specialized hardware/embedded niches.",
    },
    {
        "careerlens_category": "Software Engineer",
        "source": "O*NET",
        "source_occupation_id": "15-1252.00",
        "source_occupation_label": "Software Developers",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official O*NET 31.1 job_titles.csv and description",
        "justification": "O*NET 31.1 description covers researching, designing, and developing software using CS/engineering/math principles; job_titles.csv explicitly includes 'Computer Software Engineer' and 'Computer Systems Software Engineer'.",
        "manual_mapping": "Yes",
        "limitations": "O*NET merges software developers and software engineers under one SOC code (and includes DevOps Engineer as an alternate title).",
    },
    # 6. Full-Stack Web Developer
    {
        "careerlens_category": "Full-Stack Web Developer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/c40a2919-48a9-40ea-b506-1f34f693496d",
        "source_occupation_label": "web developer",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official ESCO occupation label and description",
        "justification": "ESCO does not split web developers into front-end, back-end, and full-stack; 'web developer' (2513.5) covers developing, implementing, documenting, and troubleshooting web-accessible software.",
        "manual_mapping": "Yes",
        "limitations": "Covers general web development broadly rather than strictly full-stack architectures.",
    },
    {
        "careerlens_category": "Full-Stack Web Developer",
        "source": "O*NET",
        "source_occupation_id": "15-1254.00",
        "source_occupation_label": "Web Developers",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official O*NET 31.1 job_titles.csv and description",
        "justification": "O*NET 31.1 description covers both interactive web interfaces and server-side code/application databases; job_titles.csv explicitly lists 'Full Stack Web Developer' and 'Full Stack Developer'.",
        "manual_mapping": "Yes",
        "limitations": "Includes front-end-only and back-end-only web developer profiles alongside full-stack roles.",
    },
    # 7. Cloud / DevOps Engineer
    {
        "careerlens_category": "Cloud / DevOps Engineer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/cc867bee-ab5c-427f-9244-f7a204d9574b",
        "source_occupation_label": "cloud DevOps engineer",
        "mapping_type": "Direct match",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official ESCO occupation label, alt labels, and description",
        "justification": "Official ESCO occupation title is 'cloud DevOps engineer' (2512.7); covers continuous delivery, repositories, build/test automation, deployment, and cloud infrastructure.",
        "manual_mapping": "Yes",
        "limitations": "Combines cloud and DevOps closely; complementary infrastructure design duties appear in 'cloud engineer'.",
    },
    {
        "careerlens_category": "Cloud / DevOps Engineer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/349ee6f6-c295-4c38-9b98-48765b55280e",
        "source_occupation_label": "cloud engineer",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official ESCO occupation description and alt labels",
        "justification": "Official ESCO 'cloud engineer' (2512.1) covers designing, planning, managing, migrating, and debugging cloud-based systems and applications.",
        "manual_mapping": "Yes",
        "limitations": "Emphasizes cloud architecture/migration alongside CI/CD; paired with 'cloud DevOps engineer'.",
    },
    {
        "careerlens_category": "Cloud / DevOps Engineer",
        "source": "O*NET",
        "source_occupation_id": "15-1299.08",
        "source_occupation_label": "Computer Systems Engineers/Architects",
        "mapping_type": "Related occupation",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of O*NET 31.1 job_titles.csv and occupation code list",
        "justification": "O*NET 31.1 has no standalone Cloud or DevOps Engineer SOC code; official job_titles.csv maps 'Cloud Engineer' to 15-1299.08 (among other broader roles).",
        "manual_mapping": "Yes",
        "limitations": "Broader systems engineering/architecture occupation; does not isolate cloud/DevOps skill ratings.",
    },
    {
        "careerlens_category": "Cloud / DevOps Engineer",
        "source": "O*NET",
        "source_occupation_id": "15-1252.00",
        "source_occupation_label": "Software Developers",
        "mapping_type": "Related occupation",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of O*NET 31.1 job_titles.csv",
        "justification": "O*NET 31.1 job_titles.csv explicitly maps 'DevOps Engineer (Development Operations Engineer)', 'DevOps Developer', and 'DevOps Architect' to 15-1252.00.",
        "manual_mapping": "Yes",
        "limitations": "Shared parent occupation with Software Engineer; DevOps-specific duties are diluted across general software development.",
    },
    # 8. Cybersecurity Analyst
    {
        "careerlens_category": "Cybersecurity Analyst",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/0ce5a9f4-e00a-4bbe-b255-3c63407167a4",
        "source_occupation_label": "cyber incident responder",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official ESCO occupation description and alt labels",
        "justification": "Official ESCO 'cyber incident responder' (2529.7) lists 'security operations center analyst' and 'cyber defender' as alt labels; covers monitoring, assessing, analyzing, and mitigating cyber incidents.",
        "manual_mapping": "Yes",
        "limitations": "Focused slightly more on incident response/SOC duties than broader governance or compliance.",
    },
    {
        "careerlens_category": "Cybersecurity Analyst",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/7754d570-9519-48c2-b1c9-8e165f8bca0f",
        "source_occupation_label": "cybersecurity risk manager",
        "mapping_type": "Related occupation",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of official ESCO occupation description and alt labels",
        "justification": "Lists 'cybersecurity specialist' and 'information security risk analyst' as alt labels; covers identifying, assessing, reporting, and mitigating cybersecurity risks.",
        "manual_mapping": "Yes",
        "limitations": "More governance/risk-management oriented than hands-on entry-level analyst work.",
    },
    {
        "careerlens_category": "Cybersecurity Analyst",
        "source": "O*NET",
        "source_occupation_id": "15-1212.00",
        "source_occupation_label": "Information Security Analysts",
        "mapping_type": "Direct match",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official O*NET 31.1 title and description",
        "justification": "Description covers planning, implementing, upgrading, monitoring security measures, assessing vulnerabilities/risks, and responding to breaches.",
        "manual_mapping": "Yes",
        "limitations": "Penetration testing (15-1299.04) and digital forensics (15-1299.06) are separate O*NET occupations.",
    },
    # 9. UI/UX Designer
    {
        "careerlens_category": "UI/UX Designer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/96e20037-0a25-4bf6-a25e-808d1605d890",
        "source_occupation_label": "user interface designer",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official ESCO occupation label, alt labels, and description",
        "justification": "Official alt label includes 'UI designer'; description covers layout, graphics, and dialogue design for applications and systems.",
        "manual_mapping": "Yes",
        "limitations": "Covers the UI side of UI/UX; paired with 'user experience analyst' to cover UX/usability duties.",
    },
    {
        "careerlens_category": "UI/UX Designer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/faed411a-f920-4100-86a8-b877928b429c",
        "source_occupation_label": "user experience analyst",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of official ESCO occupation label, alt labels, and description",
        "justification": "Covers assessing user interaction/experience, usability analysis, and proposing interface improvements; paired with 'user interface designer'.",
        "manual_mapping": "Yes",
        "limitations": "Analytical/usability focus rather than visual prototyping alone.",
    },
    {
        "careerlens_category": "UI/UX Designer",
        "source": "O*NET",
        "source_occupation_id": "15-1255.00",
        "source_occupation_label": "Web and Digital Interface Designers",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official O*NET 31.1 job_titles.csv and description",
        "justification": "Description covers HCI, digital interface design, usability/accessibility testing, and layouts; job_titles.csv explicitly includes 'UX Designer', 'UI Architect', and 'UX Architect'.",
        "manual_mapping": "Yes",
        "limitations": "Includes web marketing/SEO and website content duties not central to all product UI/UX roles.",
    },
    # 10. AI / NLP Engineer
    {
        "careerlens_category": "AI / NLP Engineer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/35553663-deab-4d9a-bf22-15c1625d28e8",
        "source_occupation_label": "artificial intelligence engineer",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "High",
        "mapping_method": "Manual review of official ESCO occupation label and description",
        "justification": "Covers AI engineering methods, cognitive/knowledge-based systems, problem solving, and decision-making software.",
        "manual_mapping": "Yes",
        "limitations": "Shared mapping with 'Machine Learning Engineer'; does not exclusively isolate NLP.",
    },
    {
        "careerlens_category": "AI / NLP Engineer",
        "source": "ESCO",
        "source_occupation_id": "http://data.europa.eu/esco/occupation/4874fa37-0cd1-4a68-aed8-a838851f242d",
        "source_occupation_label": "language engineer",
        "mapping_type": "Close occupational equivalent",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of official ESCO occupation description and alt labels",
        "justification": "Explicitly works in computer science and natural language processing (text parsing, translation systems, language technology engineering).",
        "manual_mapping": "Yes",
        "limitations": "Description leans heavily toward machine translation and computational linguistics rather than modern general LLM application engineering.",
    },
    {
        "careerlens_category": "AI / NLP Engineer",
        "source": "O*NET",
        "source_occupation_id": "15-1221.00",
        "source_occupation_label": "Computer and Information Research Scientists",
        "mapping_type": "Related occupation",
        "mapping_confidence": "Medium",
        "mapping_method": "Manual review of O*NET 31.1 job_titles.csv",
        "justification": "O*NET 31.1 job_titles.csv explicitly maps both 'AI Engineer (Artificial Intelligence Engineer)' and 'NLP Engineer (Natural Language Processing Engineer)' to 15-1221.00.",
        "manual_mapping": "Yes",
        "limitations": "Shared broad parent occupation with Machine Learning Engineer and Computer Vision Engineer; skill ratings are not NLP-specific.",
    },
]


def write_csv(path: Path, fieldnames: list[str], rows: list[dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def ensure_onet_zip(zip_path: Path) -> Path:
    if zip_path.is_file():
        return zip_path
    zip_path.parent.mkdir(parents=True, exist_ok=True)
    print(f"Downloading official O*NET archive: {ONET_ZIP_URL}")
    with requests.get(ONET_ZIP_URL, stream=True, timeout=120) as r:
        r.raise_for_status()
        with open(zip_path, "wb") as f:
            for chunk in r.iter_content(chunk_size=1024 * 256):
                if chunk:
                    f.write(chunk)
    return zip_path


def read_zip_csv(zf: zipfile.ZipFile, filename: str) -> list[dict[str, str]]:
    with zf.open(f"db_31_1_csv/{filename}") as raw:
        text = raw.read().decode("utf-8-sig")
        return list(csv.DictReader(io.StringIO(text)))


def fetch_esco_data(
    esco_uris: list[str],
    cache_path: Path,
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    session = requests.Session()
    session.headers.update({"Accept": "application/json", "User-Agent": "CareerLens-AI-Phase2-Research/1.0"})

    skill_cache: dict[str, dict[str, str]] = {}
    if cache_path.is_file():
        try:
            skill_cache = json.loads(cache_path.read_text(encoding="utf-8"))
        except Exception:
            skill_cache = {}

    occ_rows: list[dict[str, str]] = []
    occ_by_uri: dict[str, dict[str, str]] = {}
    rel_rows: list[dict[str, str]] = []
    seen_rel: set[tuple[str, str]] = set()
    needed_skill_uris: dict[str, str] = {}

    print(f"\nFetching {len(esco_uris)} official ESCO occupations ({ESCO_SELECTED_VERSION})...")
    for uri in esco_uris:
        resp = session.get(
            f"{ESCO_API_BASE}/resource/occupation",
            params={"uri": uri, "language": "en", "selectedVersion": ESCO_SELECTED_VERSION},
            timeout=30,
        )
        resp.raise_for_status()
        d = resp.json()

        pref_label = d.get("title") or (d.get("preferredLabel") or {}).get("en", "")
        desc = (d.get("description") or {}).get("en", {}).get("literal", "")
        alt_labels = (d.get("alternativeLabel") or {}).get("en", [])
        isco_code = d.get("code", "")
        status = d.get("status", "")

        occ_record = {
            "occupation_uri": uri,
            "preferred_label": pref_label,
            "isco_code": isco_code,
            "status": status,
            "description": desc,
            "alternative_labels": " | ".join(alt_labels),
            "source_version": f"ESCO {ESCO_SELECTED_VERSION} (API)",
        }
        occ_rows.append(occ_record)
        occ_by_uri[uri] = occ_record

        links = d.get("_links", {})
        for rel_key, rel_type in (("hasEssentialSkill", "essential"), ("hasOptionalSkill", "optional")):
            for item in links.get(rel_key, []):
                s_uri = item.get("uri", "")
                if not s_uri:
                    continue
                needed_skill_uris[s_uri] = item.get("title", "")
                pair = (uri, s_uri)
                if pair not in seen_rel:
                    seen_rel.add(pair)
                    rel_rows.append(
                        {
                            "occupation_uri": uri,
                            "skill_uri": s_uri,
                            "relationship_type": rel_type,
                            "source_version": f"ESCO {ESCO_SELECTED_VERSION} (API)",
                        }
                    )
        print(f"  OK {pref_label} ({len(links.get('hasEssentialSkill', []))} essential, {len(links.get('hasOptionalSkill', []))} optional)")
        time.sleep(0.05)

    missing_skills = [u for u in sorted(needed_skill_uris) if u not in skill_cache]
    print(f"\nFetching metadata for {len(missing_skills)} unique ESCO skills (cached: {len(needed_skill_uris) - len(missing_skills)})...")
    for idx, s_uri in enumerate(missing_skills, start=1):
        try:
            r = session.get(
                f"{ESCO_API_BASE}/resource/skill",
                params={"uri": s_uri, "language": "en", "selectedVersion": ESCO_SELECTED_VERSION},
                timeout=25,
            )
            r.raise_for_status()
            sd = r.json()
            skill_type_raw = sd.get("skillType", "")
            # Normalize human-readable ESCO skillType URI suffix while keeping raw URI too.
            skill_type_uri = skill_type_raw if isinstance(skill_type_raw, str) else ""
            if not skill_type_uri and isinstance(sd.get("_links", {}).get("hasSkillType"), list):
                st_links = sd["_links"]["hasSkillType"]
                if st_links:
                    skill_type_uri = st_links[0].get("uri", "")
            st_title = ""
            if isinstance(sd.get("_links", {}).get("hasSkillType"), list) and sd["_links"]["hasSkillType"]:
                st_title = sd["_links"]["hasSkillType"][0].get("title", "")
            if not st_title:
                if "knowledge" in skill_type_uri.lower():
                    st_title = "knowledge"
                elif "skill-competence" in skill_type_uri.lower() or "skill" in skill_type_uri.lower():
                    st_title = "skill/competence"

            reuse_level = ""
            if isinstance(sd.get("reuseLevel"), str):
                reuse_level = sd["reuseLevel"]
            elif isinstance(sd.get("_links", {}).get("hasReuseLevel"), list) and sd["_links"]["hasReuseLevel"]:
                reuse_level = sd["_links"]["hasReuseLevel"][0].get("title", "")

            skill_cache[s_uri] = {
                "skill_uri": s_uri,
                "preferred_label": sd.get("title") or (sd.get("preferredLabel") or {}).get("en", needed_skill_uris[s_uri]),
                "description": (sd.get("description") or {}).get("en", {}).get("literal", ""),
                "skill_type": st_title,
                "skill_type_uri": skill_type_uri,
                "reuse_level": reuse_level,
                "source_version": f"ESCO {ESCO_SELECTED_VERSION} (API)",
            }
        except Exception as exc:
            print(f"  WARN failed skill {s_uri}: {exc}", file=sys.stderr)
            skill_cache[s_uri] = {
                "skill_uri": s_uri,
                "preferred_label": needed_skill_uris[s_uri],
                "description": "",
                "skill_type": "",
                "skill_type_uri": "",
                "reuse_level": "",
                "source_version": f"ESCO {ESCO_SELECTED_VERSION} (API)",
            }
        if idx % 50 == 0 or idx == len(missing_skills):
            print(f"  Fetched {idx}/{len(missing_skills)} ESCO skills...")
            cache_path.parent.mkdir(parents=True, exist_ok=True)
            cache_path.write_text(json.dumps(skill_cache, ensure_ascii=False), encoding="utf-8")
        time.sleep(0.03)

    skill_rows = [skill_cache[u] for u in sorted(needed_skill_uris)]
    skill_by_uri = {r["skill_uri"]: r for r in skill_rows}
    return occ_rows, skill_rows, rel_rows, occ_by_uri, skill_by_uri


def extract_onet_data(
    zip_path: Path,
    onet_codes: list[str],
) -> tuple[list[dict[str, str]], list[dict[str, str]], list[dict[str, str]], dict[str, dict[str, str]], dict[str, dict[str, str]]]:
    code_set = set(onet_codes)
    print(f"\nExtracting official O*NET 31.1 records for {len(code_set)} SOC codes...")

    with zipfile.ZipFile(zip_path, "r") as zf:
        occ_data = read_zip_csv(zf, "occupation_data.csv")
        content_ref = read_zip_csv(zf, "content_model_reference.csv")
        job_titles = read_zip_csv(zf, "job_titles.csv")
        ess_skills = read_zip_csv(zf, "essential_skills.csv")
        trans_skills = read_zip_csv(zf, "transferable_skills.csv")
        knowledge = read_zip_csv(zf, "knowledge.csv")
        abilities = read_zip_csv(zf, "abilities.csv")
        sw_skills = read_zip_csv(zf, "software_skills.csv")

    desc_by_element = {r["Element ID"]: r["Description"] for r in content_ref}
    alt_titles_by_code: dict[str, list[str]] = defaultdict(list)
    seen_alt: dict[str, set[str]] = defaultdict(set)
    for r in job_titles:
        c = r["O*NET-SOC Code"]
        if c in code_set:
            jt = r["Job Title"].strip()
            if jt and jt not in seen_alt[c]:
                seen_alt[c].add(jt)
                alt_titles_by_code[c].append(jt)

    occ_rows: list[dict[str, str]] = []
    occ_by_code: dict[str, dict[str, str]] = {}
    for r in occ_data:
        c = r["O*NET-SOC Code"]
        if c in code_set:
            rec = {
                "onet_soc_code": c,
                "title": r["Title"],
                "description": r["Description"],
                "alternate_titles": " | ".join(alt_titles_by_code[c][:40]),
                "source_version": ONET_VERSION,
            }
            occ_rows.append(rec)
            occ_by_code[c] = rec
    occ_rows.sort(key=lambda x: x["onet_soc_code"])

    skill_by_id: dict[str, dict[str, str]] = {}
    rel_map: dict[tuple[str, str], dict[str, str]] = {}

    rated_sources = [
        ("essential_skill", ess_skills),
        ("transferable_skill", trans_skills),
        ("knowledge", knowledge),
        ("ability", abilities),
    ]
    for skill_type, rows in rated_sources:
        for r in rows:
            c = r["O*NET-SOC Code"]
            if c not in code_set:
                continue
            if r.get("Recommend Suppress") == "Y" or r.get("Not Relevant") == "Y":
                continue
            el_id = r["Element ID"]
            el_name = r["Element Name"]
            scale_id = r["Scale ID"]
            val = r["Data Value"]

            if el_id not in skill_by_id:
                skill_by_id[el_id] = {
                    "skill_id": el_id,
                    "source_element_id": el_id,
                    "element_name": el_name,
                    "description": desc_by_element.get(el_id, ""),
                    "skill_type": skill_type,
                    "workplace_example": "",
                    "source_version": ONET_VERSION,
                }

            key = (c, el_id)
            if key not in rel_map:
                rel_map[key] = {
                    "onet_soc_code": c,
                    "skill_id": el_id,
                    "source_element_id": el_id,
                    "skill_type": skill_type,
                    "relationship_type": f"onet_{skill_type}",
                    "importance": "",
                    "level": "",
                    "hot_technology": "",
                    "in_demand": "",
                    "date": r.get("Date", ""),
                    "domain_source": r.get("Domain Source", ""),
                    "source_version": ONET_VERSION,
                }
            if scale_id == "IM":
                rel_map[key]["importance"] = val
            elif scale_id == "LV":
                rel_map[key]["level"] = val

    # Software skills (technology examples linked to O*NET Element IDs).
    for r in sw_skills:
        c = r["O*NET-SOC Code"]
        if c not in code_set:
            continue
        el_id = r["Element ID"]
        el_name = r["Element Name"]
        example = (r.get("Workplace Example") or "").strip()
        if not example:
            continue
        # Preserve official Element ID verbatim while keeping each distinct software tool uniquely keyed.
        sw_skill_id = f"{el_id}::{example}"
        if sw_skill_id not in skill_by_id:
            skill_by_id[sw_skill_id] = {
                "skill_id": sw_skill_id,
                "source_element_id": el_id,
                "element_name": example,
                "description": f"{el_name}. {desc_by_element.get(el_id, '')}".strip(),
                "skill_type": "software_skill",
                "workplace_example": example,
                "source_version": ONET_VERSION,
            }
        key = (c, sw_skill_id)
        if key not in rel_map:
            rel_map[key] = {
                "onet_soc_code": c,
                "skill_id": sw_skill_id,
                "source_element_id": el_id,
                "skill_type": "software_skill",
                "relationship_type": "onet_software_skill",
                "importance": "",
                "level": "",
                "hot_technology": r.get("Hot Technology", ""),
                "in_demand": r.get("In Demand", ""),
                "date": "",
                "domain_source": "O*NET Software Skills",
                "source_version": ONET_VERSION,
            }

    skill_rows = [skill_by_id[k] for k in sorted(skill_by_id)]
    rel_rows = [rel_map[k] for k in sorted(rel_map)]
    print(f"  O*NET occupations: {len(occ_rows)}, unique skills/elements: {len(skill_rows)}, relations: {len(rel_rows)}")
    return occ_rows, skill_rows, rel_rows, occ_by_code, skill_by_id


def build_unified_profiles(
    mappings: list[dict[str, str]],
    esco_occs: dict[str, dict[str, str]],
    esco_skills: dict[str, dict[str, str]],
    esco_rels: list[dict[str, str]],
    onet_occs: dict[str, dict[str, str]],
    onet_skills: dict[str, dict[str, str]],
    onet_rels: list[dict[str, str]],
) -> list[dict[str, str]]:
    esco_rels_by_occ: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in esco_rels:
        esco_rels_by_occ[r["occupation_uri"]].append(r)

    onet_rels_by_occ: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in onet_rels:
        onet_rels_by_occ[r["onet_soc_code"]].append(r)

    profiles: list[dict[str, str]] = []
    seen_keys: set[tuple[str, str, str, str]] = set()

    for m in mappings:
        cat = m["careerlens_category"]
        src = m["source"]
        occ_id = m["source_occupation_id"]

        if src == "ESCO":
            occ = esco_occs.get(occ_id, {})
            for rel in esco_rels_by_occ.get(occ_id, []):
                s_uri = rel["skill_uri"]
                sk = esco_skills.get(s_uri, {})
                dedup_key = (cat, "ESCO", occ_id, s_uri)
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)
                profiles.append(
                    {
                        "careerlens_category": cat,
                        "source_system": "ESCO",
                        "source_version": f"ESCO {ESCO_SELECTED_VERSION} (API)",
                        "occupation_id": occ_id,
                        "occupation_label": occ.get("preferred_label", m["source_occupation_label"]),
                        "occupation_description": occ.get("description", ""),
                        "skill_id": s_uri,
                        "skill_label": sk.get("preferred_label", ""),
                        "skill_description": sk.get("description", ""),
                        "skill_type": sk.get("skill_type", ""),
                        "relationship_type": rel["relationship_type"],
                        "relationship_strength": "",
                        "importance": "",
                        "level": "",
                        "hot_technology": "",
                        "in_demand": "",
                        "mapping_type": m["mapping_type"],
                        "mapping_confidence": m["mapping_confidence"],
                        "manual_mapping": m["manual_mapping"],
                        "evidence_source": f"ESCO API {ESCO_API_BASE}/resource/occupation",
                    }
                )
        elif src == "O*NET":
            occ = onet_occs.get(occ_id, {})
            for rel in onet_rels_by_occ.get(occ_id, []):
                s_id = rel["skill_id"]
                sk = onet_skills.get(s_id, {})
                dedup_key = (cat, "O*NET", occ_id, s_id)
                if dedup_key in seen_keys:
                    continue
                seen_keys.add(dedup_key)
                profiles.append(
                    {
                        "careerlens_category": cat,
                        "source_system": "O*NET",
                        "source_version": ONET_VERSION,
                        "occupation_id": occ_id,
                        "occupation_label": occ.get("title", m["source_occupation_label"]),
                        "occupation_description": occ.get("description", ""),
                        "skill_id": s_id,
                        "skill_label": sk.get("element_name", ""),
                        "skill_description": sk.get("description", ""),
                        "skill_type": sk.get("skill_type", ""),
                        "relationship_type": rel["relationship_type"],
                        "relationship_strength": "",
                        "importance": rel["importance"],
                        "level": rel["level"],
                        "hot_technology": rel["hot_technology"],
                        "in_demand": rel["in_demand"],
                        "mapping_type": m["mapping_type"],
                        "mapping_confidence": m["mapping_confidence"],
                        "manual_mapping": m["manual_mapping"],
                        "evidence_source": f"O*NET 31.1 CSV ({rel['skill_type']})",
                    }
                )

    return profiles


def main() -> None:
    parser = argparse.ArgumentParser(description="Prepare CareerLens AI Phase 2 occupational reference datasets.")
    parser.add_argument("--onet-zip", type=Path, default=DEFAULT_SCRATCH_ZIP)
    parser.add_argument("--esco-cache", type=Path, default=DEFAULT_SKILL_CACHE)
    args = parser.parse_args()

    download_date = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    onet_zip = ensure_onet_zip(args.onet_zip)
    onet_sha256 = sha256_file(onet_zip)

    esco_uris = sorted({m["source_occupation_id"] for m in CAREER_MAPPINGS if m["source"] == "ESCO"})
    onet_codes = sorted({m["source_occupation_id"] for m in CAREER_MAPPINGS if m["source"] == "O*NET"})

    esco_occ_rows, esco_skill_rows, esco_rel_rows, esco_occ_map, esco_skill_map = fetch_esco_data(
        esco_uris=esco_uris,
        cache_path=args.esco_cache,
    )
    onet_occ_rows, onet_skill_rows, onet_rel_rows, onet_occ_map, onet_skill_map = extract_onet_data(
        zip_path=onet_zip,
        onet_codes=onet_codes,
    )

    # Save raw standardized extracts
    write_csv(
        DATA_RAW / "esco_occupations.csv",
        ["occupation_uri", "preferred_label", "isco_code", "status", "description", "alternative_labels", "source_version"],
        esco_occ_rows,
    )
    write_csv(
        DATA_RAW / "esco_skills.csv",
        ["skill_uri", "preferred_label", "description", "skill_type", "skill_type_uri", "reuse_level", "source_version"],
        esco_skill_rows,
    )
    write_csv(
        DATA_RAW / "esco_occupation_skill_relations.csv",
        ["occupation_uri", "skill_uri", "relationship_type", "source_version"],
        esco_rel_rows,
    )

    write_csv(
        DATA_RAW / "onet_occupations.csv",
        ["onet_soc_code", "title", "description", "alternate_titles", "source_version"],
        onet_occ_rows,
    )
    write_csv(
        DATA_RAW / "onet_skills.csv",
        ["skill_id", "source_element_id", "element_name", "description", "skill_type", "workplace_example", "source_version"],
        onet_skill_rows,
    )
    write_csv(
        DATA_RAW / "onet_occupation_skill_relations.csv",
        [
            "onet_soc_code",
            "skill_id",
            "source_element_id",
            "skill_type",
            "relationship_type",
            "importance",
            "level",
            "hot_technology",
            "in_demand",
            "date",
            "domain_source",
            "source_version",
        ],
        onet_rel_rows,
    )

    # Save reference career mapping
    write_csv(
        DATA_REF / "career_mapping.csv",
        [
            "careerlens_category",
            "source",
            "source_occupation_id",
            "source_occupation_label",
            "mapping_type",
            "mapping_confidence",
            "mapping_method",
            "justification",
            "manual_mapping",
            "limitations",
        ],
        CAREER_MAPPINGS,
    )

    # Save unified processed profile table
    unified_rows = build_unified_profiles(
        mappings=CAREER_MAPPINGS,
        esco_occs=esco_occ_map,
        esco_skills=esco_skill_map,
        esco_rels=esco_rel_rows,
        onet_occs=onet_occ_map,
        onet_skills=onet_skill_map,
        onet_rels=onet_rel_rows,
    )
    write_csv(
        DATA_PROC / "occupation_skill_profiles.csv",
        [
            "careerlens_category",
            "source_system",
            "source_version",
            "occupation_id",
            "occupation_label",
            "occupation_description",
            "skill_id",
            "skill_label",
            "skill_description",
            "skill_type",
            "relationship_type",
            "relationship_strength",
            "importance",
            "level",
            "hot_technology",
            "in_demand",
            "mapping_type",
            "mapping_confidence",
            "manual_mapping",
            "evidence_source",
        ],
        unified_rows,
    )

    manifest = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "download_date": download_date,
        "dataset_nature": "Official occupational reference dataset (NOT student records or supervised ML labels)",
        "sources": {
            "ESCO": {
                "name": "European Skills, Competences, Qualifications and Occupations (ESCO)",
                "api_base": ESCO_API_BASE,
                "download_page": ESCO_DOWNLOAD_PAGE,
                "selected_version": ESCO_SELECTED_VERSION,
                "licence": ESCO_LICENCE_REF,
                "attribution_requirement": "This service uses the ESCO classification of the European Commission.",
                "counts": {
                    "occupations": len(esco_occ_rows),
                    "unique_skills": len(esco_skill_rows),
                    "occupation_skill_relations": len(esco_rel_rows),
                },
            },
            "O*NET": {
                "name": "O*NET Database",
                "version": ONET_VERSION,
                "release": ONET_RELEASE,
                "download_url": ONET_ZIP_URL,
                "database_page": ONET_DATABASE_PAGE,
                "dictionary_url": ONET_DICTIONARY_URL,
                "licence": f"Creative Commons Attribution 4.0 International (CC BY 4.0) — {ONET_LICENCE_URL}",
                "archive_filename": onet_zip.name,
                "archive_size_bytes": onet_zip.stat().st_size,
                "archive_sha256": onet_sha256,
                "source_csv_files_used": [
                    "occupation_data.csv",
                    "content_model_reference.csv",
                    "job_titles.csv",
                    "essential_skills.csv",
                    "transferable_skills.csv",
                    "knowledge.csv",
                    "abilities.csv",
                    "software_skills.csv",
                ],
                "counts": {
                    "occupations": len(onet_occ_rows),
                    "unique_skills_and_elements": len(onet_skill_rows),
                    "occupation_skill_relations": len(onet_rel_rows),
                },
            },
        },
        "outputs": {
            "career_mapping_rows": len(CAREER_MAPPINGS),
            "occupation_skill_profile_rows": len(unified_rows),
        },
    }
    DATA_REF.mkdir(parents=True, exist_ok=True)
    (DATA_REF / "source_manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")

    print("\n=== PHASE 2 DATASET PREPARATION COMPLETE ===")
    print(f"ESCO: {len(esco_occ_rows)} occupations, {len(esco_skill_rows)} skills, {len(esco_rel_rows)} relations")
    print(f"O*NET: {len(onet_occ_rows)} occupations, {len(onet_skill_rows)} skills/elements, {len(onet_rel_rows)} relations")
    print(f"career_mapping.csv: {len(CAREER_MAPPINGS)} rows")
    print(f"occupation_skill_profiles.csv: {len(unified_rows)} rows")


if __name__ == "__main__":
    main()
