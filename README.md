# AgriRisk

AgriRisk is a decision-support project combining agricultural data analysis, machine-learning outputs, retrieval from government documents, and LLM-generated explanations. The backend foundation provides health, prediction, retrieval, and recommendation API contracts. Prediction, retrieval, and recommendation routes require real configured artifacts and return service-unavailable errors until those are prepared; they never provide mock results.

## Alignment with the project proposal

The proposal describes an integrated Hybrid RAG and LLM assistant for crop-insurance underwriting and claim verification. The application includes user and administrator accounts, claim submission and review, APY historical context, dense-plus-keyword policy retrieval, and grounded reports for administrator review. Report generation requires the local PDF index and a backend `GROQ_API_KEY`.

Some proposal capabilities remain partial or unavailable and must not be presented as completed:

- The APY dataset has production/yield outcomes, not insurance loss or claim labels. Its ML artifact is production context, not crop-risk prediction.
- NASA POWER weather summaries can be requested by place and state through Open-Meteo geocoding. Administrator reports attempt to attach weather for the claim's district/state and a 15-day period centered on the incident date; a lookup failure is recorded as unavailable and does not block report generation.
- Claim and policy inputs are persisted locally in SQLite for review; no PostgreSQL integration is configured.
- Login and registration use a local SQLite account/session database at `backend/storage/auth.sqlite3`. It stores account identity, role, salted password hashes, account timestamps, and session token hashes/expirations. Submitted claim inputs are stored separately in `backend/storage/claims.sqlite3` for administrator review.
- The implementation uses FAISS plus BM25-style lexical scoring with reciprocal-rank fusion, rather than ChromaDB. Its production-estimation baseline is a scikit-learn Random Forest rather than the proposal's suggested XGBoost. These are implementation choices, not the named tools in the proposal.
- The assessment amount is a deterministic illustration from user-entered policy inputs and verification flags. It is not an official eligibility decision or claim settlement.

Weather place resolution depends on Open-Meteo and NASA POWER availability. Groq reports additionally require a configured API key. A supervised crop-risk model requires a correctly labeled insurance-loss dataset.

## Architecture

```text
AgriRisk/
|-- datasets/                 Existing agricultural source datasets (APY.csv)
|-- documents/                Existing source PDFs for retrieval
|-- frontend/                 React + Vite + Tailwind user interface
|   |-- src/components/       Reusable UI components
|   `-- src/services/         Frontend API client functions
|-- backend/
|   |-- app/main.py           FastAPI application, CORS, and error handlers
|   |-- app/api/routes/       Health, prediction, retrieval, recommendation routes
|   |-- app/core/             Runtime configuration and shared settings
|   |-- app/schemas/          Request and response contracts
|   |-- app/services/         Use-case orchestration across capabilities
|   |-- app/ml/               APY analysis, training, and inference code
|   |-- app/rag/              PDF loading, chunking, embeddings, retrieval
|   |-- app/llm/              Groq client and grounded prompt construction
|   |-- scripts/              Explicit data preparation and indexing commands
|   `-- storage/vector_index/ Generated local vector index (not source data)
|-- models/                   Persisted trained model artifacts (joblib)
```

### Responsibilities and connections

- **Frontend to backend:** React calls FastAPI JSON endpoints over HTTP. During local development, Vite proxies `/api` to `http://127.0.0.1:8001`; the browser does not call Groq directly.
- **ML to backend:** ML code lives behind backend services. It reads the real APY dataset, performs validated analysis or loads a trained artifact from `models/`, then returns typed results to API routes. APY has crop, location, year, season, area, production, and yield fields, but no explicit loss/claim/risk target. A risk classifier must wait for an appropriate labeled dataset; yield analysis or forecasting is a separate, testable first ML task.
- **RAG to backend:** An explicit ingestion script reads the existing PDFs, extracts text, chunks it with source/page metadata, embeds chunks, and persists a local FAISS index. At request time, the retriever merges dense semantic and BM25 lexical rankings using reciprocal-rank fusion, then returns relevant passages with citations. Source PDFs remain unchanged.
- **LLM and RAG:** An administrator opens a submitted claim to generate its policy report. The backend sends Groq the question, retrieved passages, claim context, and optional weather summary. The prompt requires evidence-based answers and distinguishes missing evidence from supported facts. `GROQ_API_KEY` is loaded server-side from `backend/.env`, which is excluded from version control; it is never placed in Vite variables or returned to the client.

### Claim review flow

1. A user submits crop, policy, and loss details from the claim form. AgriRisk calculates an indicative assessment and creates a claim record.
2. The administrator review queue checks for new submissions every 15 seconds. Opening a claim retrieves relevant policy passages and generates a grounded report through the configured LLM provider.
3. The administrator reviews submitted details, assessment, report, and citations, then records an accept/reject decision with a written basis.
4. The user’s My Claims page checks for updates every 15 seconds and displays the decision message.

The generated report supports human review and never makes the claim decision. Claims are stored in a local SQLite database at `backend/storage/claims.sqlite3`; claim submission therefore persists the user-provided details for review. APY and weather remain contextual and do not prove eligibility or physical loss. The report requires an indexed policy corpus and `GROQ_API_KEY`.

## Run the starter

Backend (from `backend/`):

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8001
```

Frontend (from `frontend/`):

```powershell
npm install
npm run dev
```

The API exposes public `GET /health`, `GET /api/health`, and `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, and `POST /api/auth/logout`. Assessment, dashboard, weather, prediction, retrieval, risk-context, and recommendation routes require a valid session. The weather endpoint accepts a place name, state, and date range; the backend resolves it through Open-Meteo before requesting NASA POWER data. Prediction requires a trained artifact; retrieval and recommendations require an indexed PDF corpus, and recommendations also require `GROQ_API_KEY`. Until their prerequisites are in place, these routes return structured service errors instead of fabricated results.

Copy `backend/.env.example` to `backend/.env` and set `GROQ_API_KEY`; `GROQ_MODEL` defaults to `openai/gpt-oss-120b`. These settings are read only by the backend and never returned by the API. Never commit `.env` or put provider secrets in frontend environment variables. The backend entry point is `app.main:app` because the existing `backend/app/` package precludes a same-level `backend/app.py` file on Windows.

Create a user account from the sign-in screen using a password of at least 12 characters. Accounts register as users. To grant administrator access to an existing account, run from `backend/`:

```powershell
python -m app.services.manage_admin admin@example.com
```

To create a new administrator directly, use the interactive command below. It prompts for the full name and password in the terminal; the password is not an argument and is not echoed:

```powershell
python -m app.services.manage_admin --create admin@example.com
```

With either path, sign in at the normal AgriRisk login page. Admin routes are role-protected by the backend. Authenticated routes use an HTTP-only, same-site session cookie. Account and claim SQLite databases are local and excluded from version control. The dashboard offers optional historical weather summaries through NASA POWER using a place name and state. Admin claim reports independently resolve the submitted district/state and fetch weather around the incident date. Attached weather is context only and is not treated as field-level peril evidence or proof of eligibility. Claim data is retained locally as claim records so administrators can review it and return a decision.

## Data and model safeguards

- Keep `datasets/APY.csv` and the PDFs in `documents/` as input assets; generated indexes and model artifacts belong elsewhere.
- The APY file contains 345,336 rows and 8 columns. The observed categorical cardinalities are 37 states, 707 district names, 55 crop values, and 6 seasons. `Production` is missing in 4,948 rows and `Crop` in 9; the analysis command reports full unique categorical values, dtypes, duplicates, and statistics from the file at runtime.
- The baseline target is `Production`, a numeric outcome present in the source. `Yield` matches rounded `Production / Area` for 333,028 of 340,388 comparable records, so it is excluded as a production-model feature to avoid target leakage. Candidate features are existing fields only: `State`, `District`, `Crop`, `Crop_Year`, `Season`, and `Area`.
- The file supports exploratory production prediction and descriptive yield analysis, but not supervised crop-risk prediction: it has no explicit loss, claim, damage, or hazard outcome. Do not present a production estimate as an insurance-risk score.
- Missing target rows are excluded from fitting; missing input values are imputed inside the training pipeline. Text categories are one-hot encoded inside that same pipeline. A grouped split keeps State/District/Crop combinations together across train and test; this estimates generalization to held-out combinations, not future-year forecasting.
- Store reproducible training/indexing steps in `backend/scripts/` and evaluate models before enabling predictions.
- XGBoost can be added after baseline scikit-learn models show it is useful; it is intentionally not a required initial dependency.

From `backend/`, run `python -m app.ml.train --analyze-only` for the dataset report. Run `python -m app.ml.train` to fit/evaluate the baseline and write `models/apy_production_model.joblib`.
