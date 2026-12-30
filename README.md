# CareerLens-AI
AI-Powered Career Prediction and Guidance System


---

# CareerLens AI – Intelligent Career Prediction & Guidance Platform

**Tagline:** *Discover Your Potential. Shape Your Future.*

## Project Overview

CareerLens AI is a modular Python and Streamlit university application designed to support students exploring computing and technology careers. It combines structured career assessment, a scikit-learn machine learning pipeline, Computer Vision / OCR CV parsing, transparent NLP skill-gap matching, and Google Gemini guidance inside a unified dashboard.

## Problem Statement

Students frequently struggle to evaluate how their current academic background, technical skills, and CV experience align with target career paths—and how to turn identified skill gaps into a realistic learning plan. Existing tools are often fragmented, opaque, or rely on generic advice disconnected from the student's actual profile.

## Project Objectives

- Provide a structured career assessment form validated and prepared for ML classification.
- Extract and clean text from PDF, JPG, JPEG, and PNG resumes using PyMuPDF, OpenCV, and pytesseract.
- Perform transparent, explainable skill normalization and gap comparison against reference career profiles.
- Implement a reusable scikit-learn ML module (`RandomForestClassifier` with optional `DecisionTreeClassifier` comparison) kept strictly separate from generative AI explanations.
- Integrate the official Google Gemini SDK (`google-genai`) for explanations, skill-gap advice, personalized roadmaps, and Q&A without hardcoding keys or assuming unverified model names.
- Handle missing optional components (trained ML model, Tesseract OCR, Gemini API key) gracefully without fabricating outputs.

## Main Features

1. **Dashboard Home (`app.py`):** Modern navy, royal blue, and purple AI SaaS interface with live readiness status for ML, OCR, and Gemini.
2. **Career Assessment (`pages/1_Career_Assessment.py`):** Collects education level, field of study, technical skills, programming languages, areas of interest, problem-solving/communication ratings, and preferred careers, with input validation and ML prediction readiness checks.
3. **CV Analysis (`pages/2_CV_Analysis.py`):** Validates PDF/JPG/JPEG/PNG uploads, extracts selectable PDF text with PyMuPDF, detects scanned PDFs, preprocesses images with OpenCV, runs pytesseract OCR when Tesseract is available, previews cleaned text, and detects skills.
4. **Skill Gap Analysis (`pages/3_Skill_Gap_Analysis.py`):** Combines assessment, CV, and manual skills, normalizes aliases, compares against curated reference career checklists with interactive Plotly charts, and provides rule-based + optional Gemini recommendations.
5. **Personalised Career Roadmap (`pages/4_Career_Roadmap.py`):** Uses Google Gemini and session context to generate structured short-, medium-, and long-term goals, recommended technologies, project ideas, milestones, skill recommendations, and interactive Q&A.

## Technology Stack

- **Frontend / Web App:** Streamlit, Custom CSS, Plotly, Matplotlib
- **Data & ML:** Pandas, NumPy, scikit-learn, Joblib
- **Computer Vision & Document Parsing:** PyMuPDF (`pymupdf`), OpenCV (`opencv-python`), Pillow, pytesseract
- **Generative AI:** Google Gemini via official `google-genai` SDK
- **Configuration:** `python-dotenv`

## System Architecture

```text
Streamlit UI (app.py + pages/)
   ├── Career Assessment  ──► modules/career_predictor.py  ──► models/career_model.joblib
   ├── CV Analysis        ──► modules/cv_analyzer.py       ──► PyMuPDF / OpenCV / Tesseract
   ├── Skill Gap Analysis ──► modules/skill_matcher.py     ──► Taxonomy & Reference Profiles
   └── Career Roadmap     ──► gemini/roadmap_ai.py         ──► gemini/gemini_client.py (google-genai)
                          └── gemini/career_assistant.py
```

ML classification and Gemini-generated explanations are intentionally separated: Gemini explains results and offers guidance, while career prediction relies strictly on a trained scikit-learn classifier saved via Joblib.

## Project Folder Structure

```text
CareerLens-AI/
│
├── app.py
├── requirements.txt
├── README.md
├── .gitignore
├── .env.example
│
├── data/
│   └── README.md
│
├── models/
│   └── README.md
│
├── notebooks/
│   └── README.md
│
├── modules/
│   ├── __init__.py
│   ├── career_predictor.py
│   ├── cv_analyzer.py
│   └── skill_matcher.py
│
├── gemini/
│   ├── __init__.py
│   ├── gemini_client.py
│   ├── career_assistant.py
│   └── roadmap_ai.py
│
├── pages/
│   ├── 1_Career_Assessment.py
│   ├── 2_CV_Analysis.py
│   ├── 3_Skill_Gap_Analysis.py
│   └── 4_Career_Roadmap.py
│
└── assets/
    ├── README.md
    └── styles.css
```

## Installation Instructions

### 1. Python Environment Setup (Windows PowerShell)

Use Python 3.11 or later. From inside the `CareerLens-AI` repository folder:

```powershell
python --version
python -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks script execution, run:

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned
```

### 2. Dependency Installation

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Optional: Tesseract OCR Installation (Windows)

`pytesseract` is a Python wrapper; it requires the separate Tesseract OCR engine to read image CVs (JPG/JPEG/PNG) and scanned PDFs:

```powershell
winget install --id UB-Mannheim.TesseractOCR
```

Alternatively, install from the UB-Mannheim Windows builds page and either add `C:\Program Files\Tesseract-OCR` to your system `PATH` or set `TESSERACT_CMD` in `.env`. Text-selectable PDFs work without Tesseract via PyMuPDF.

### 4. Gemini API Configuration

Copy `.env.example` to `.env`:

```powershell
Copy-Item .env.example .env
```

Edit `.env` and supply real credentials available to your account:

```env
GEMINI_API_KEY=your_api_key_here
GEMINI_MODEL=your_available_model_name
```

Never commit `.env` to version control (it is listed in `.gitignore`).

## How to Run the Application

```powershell
.\venv\Scripts\Activate.ps1
streamlit run app.py
```

The application starts cleanly even if `GEMINI_API_KEY`, Tesseract OCR, or a trained ML model is not yet configured.

## Dataset Requirements

- Place a real, documented student career outcome dataset inside `data/` (do not confuse occupational skill matrices with labelled student outcome records).
- Document source, license, features, and target label definitions in `data/README.md`.
- Train and persist the model to `models/career_model.joblib` using `modules/career_predictor.py`.
- If synthetic data is ever used for development testing, explicitly set `is_synthetic=True` so the UI clearly labels predictions as illustrative only.

## Current Limitations

- **ML Model:** No dataset or trained model artifact (`models/career_model.joblib`) is included yet; the Career Assessment page validates and prepares inputs without fabricating predictions.
- **Tesseract OCR:** Must be installed separately on Windows for image and scanned-PDF OCR.
- **Skill Matching:** Uses a transparent, curated taxonomy and reference role checklists; uncommon or domain-specific skills outside the taxonomy should be added manually.
- **Gemini AI:** Requires a valid `GEMINI_API_KEY` and an accessible `GEMINI_MODEL` in `.env`.
