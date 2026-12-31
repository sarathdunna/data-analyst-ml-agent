# Data Analyst and ML Agent

A web app that takes a CSV or Excel file from upload to a trained, explained machine learning model and a PDF report, without writing code. I built it as my M.Tech major project.

**Live demo:** [data-analyst-ml-agent.onrender.com](https://data-analyst-ml-agent.onrender.com). Click **Try Sample Dataset** on the dashboard to explore it without uploading anything. It runs on Render's free plan, so the API sleeps when idle and the first request can take about a minute. Uploaded data resets when the server restarts.

![Dashboard](docs/screenshots/01-dashboard.png)

| Data profiling | Visualizations |
|---|---|
| ![Data profile: column types, missing values, suggested targets](docs/screenshots/02-data-profile.png) | ![Scatter plot of tenure vs total charges](docs/screenshots/03-visualizations.png) |
| **SQL agent** (read-only, DuckDB) | **ML Studio**: train, compare and explain |
| ![SQL query: churn rate by contract type](docs/screenshots/04-sql-agent.png) | ![Random Forest metrics and feature importance](docs/screenshots/05-ml-studio.png) |

## What it does

- **Profile and clean:** column types, missing values, duplicates and suggested targets, then cleaning steps such as dropping duplicates or filling missing values, with a log of every step.
- **Explore:** descriptive statistics, correlations, charts with a short written interpretation, and plain-English questions answered with SQL.
- **Train and explain:** detects whether the target is classification or regression, recommends algorithms, trains with optional tuning, and shows metrics and feature importance.
- **Predict and report:** single-row and batch predictions from a saved model, and a PDF report of the whole analysis.
- **Knowledge assistant:** answers questions such as "What is precision?" from a small local knowledge base.

Every number comes from Pandas, DuckDB or scikit-learn. The LLM is optional: with an Anthropic API key it writes the explanations and turns questions into SQL, and without one the app uses templates and keyword rules, so only the wording changes.

## Tech stack

- **Backend:** Python, FastAPI, Pydantic, Pandas, NumPy, DuckDB, scikit-learn, joblib, SQLite, reportlab.
- **Frontend:** React, Vite, TypeScript, Tailwind CSS, Recharts.
- **LLM (optional):** Anthropic Claude, behind a small provider layer in `backend/app/services/llm_provider.py`.
- **Knowledge base:** TF-IDF search over markdown notes, so it needs no GPU or embedding model.

## How it works

```
React SPA  --JSON-->  FastAPI backend  -->  SQLite (dataset and model metadata)
                                       -->  uploads/ (original and working CSVs)
                                       -->  generated/ (models as .joblib, reports as .pdf)
                                       -->  Anthropic API (optional, explanations only)
```

1. An upload is checked for type, size and corruption, saved under a safe UUID filename, converted once to a canonical "original" CSV, and recorded in SQLite.
2. Profiling, EDA, charts, questions and SQL all read the working copy, which is the original until something is cleaned.
3. Cleaning works on a copy and writes `{id}__working.csv`, so the original is never changed and you can start over.
4. Training builds a scikit-learn `Pipeline` with a `ColumnTransformer` fitted only on the training split, evaluates on the held-out split, and saves the fitted pipeline with joblib.
5. Predictions load the saved pipeline and use the stored feature list, with no retraining.

SQL runs in DuckDB directly on the DataFrame. Only single `SELECT` or `WITH` statements are accepted, and a blocklist of write and admin keywords (`DROP`, `DELETE`, `UPDATE`, `INSERT`, `ALTER`, `ATTACH`, `COPY`, `PRAGMA` and others) is checked as well. File access from SQL is blocked.

## API

The backend serves interactive docs at `http://localhost:8000/docs`. All routes are under `/api`.

| Area | Routes |
|---|---|
| Health | `GET /health` |
| Datasets | `POST /datasets/upload`, `GET /datasets`, `GET /datasets/{id}`, `GET /datasets/{id}/preview` |
| Profiling and cleaning | `GET /datasets/{id}/profile`, `POST /datasets/{id}/clean`, `GET /datasets/{id}/cleaning-log` |
| Analysis | `GET /datasets/{id}/eda`, `POST /datasets/{id}/visualize`, `GET /datasets/{id}/dashboard`, `GET /datasets/{id}/insights` |
| Questions and SQL | `POST /datasets/{id}/ask`, `POST /datasets/{id}/sql`, `POST /datasets/{id}/pandas-op` |
| Machine learning | `GET /ml/problem-type`, `GET /ml/algorithms`, `POST /ml/train`, `GET /ml/models`, `GET /ml/models/{id}` |
| Predictions | `POST /ml/models/{id}/predict`, `POST /ml/models/{id}/predict-batch`, `GET /ml/models/{id}/importance` |
| Knowledge and reports | `POST /knowledge/ask`, `POST /reports/generate` |

Errors come back as `{"detail": "<message>"}`. Input problems return a 4xx with a specific message; unexpected errors return a generic 500 and are logged on the server only.

## Run it locally

You need Python 3.11 or newer (tested with 3.12) and Node.js 18 or newer.

```bash
git clone https://github.com/sarathdunna/data-analyst-ml-agent.git
cd data-analyst-ml-agent
cp .env.example .env    # add ANTHROPIC_API_KEY here if you want AI explanations
```

The `.env` file at the project root is read by the backend:

```
ANTHROPIC_API_KEY=          # leave blank to run without AI explanations
LLM_PROVIDER=anthropic
LLM_MODEL=claude-opus-5-5
FRONTEND_URL=http://localhost:5173
BACKEND_URL=http://localhost:8000
MAX_UPLOAD_MB=25
```

Backend, on macOS or Linux:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```

On Windows PowerShell, use `python -m venv .venv` and `.venv\Scripts\Activate.ps1` for the first two steps.

Frontend, in a second terminal:

```bash
cd frontend
cp .env.example .env    # sets VITE_API_URL=http://localhost:8000
npm install
npm run dev
```

Then open http://localhost:5173.

Or run both with Docker: `cp .env.example .env` and `docker compose up --build`. The backend is on port 8000 and the frontend on 5173.

Tests: run `python -m pytest` in `backend/` with the virtual environment active. GitHub Actions runs the same tests and a frontend build on every push and pull request.

Sample data: `sample_data/` has `customer_churn_sample.csv` for classification and `sales_sample.csv` for regression. `python generate_samples.py` there makes them again.

## Deploy

**Docker on a VM:** run `docker compose up --build -d`, put nginx or Caddy in front for TLS, and point it at ports 5173 and 8000. You can also bake the API address into the frontend build with `--build-arg VITE_API_URL=https://api.yourdomain.com`.

**Render (backend) and Vercel (frontend):** this is how the live demo runs.

1. On Render, choose **New > Blueprint** and connect this repo. `render.yaml` sets up the `data-analyst-ml-agent-api` service with root `backend/`, Python 3.12 and the health check `/api/health`. It redeploys after CI passes on `main`.
2. Leave `ANTHROPIC_API_KEY` empty for a public demo, or visitors will spend your credits. Set `FRONTEND_URL` to a placeholder for now.
3. On Vercel, import the repo with root directory `frontend` and set `VITE_API_URL` to the Render URL, without a trailing slash. `frontend/vercel.json` sends every route to `index.html`, so refreshing a page works.
4. Back on Render, set `FRONTEND_URL` to the Vercel URL. Several URLs can be separated by commas.

Without the Blueprint, create a Render web service with root `backend`, build command `pip install -r requirements.txt`, start command `uvicorn app.main:app --host 0.0.0.0 --port $PORT`, and `PYTHON_VERSION=3.12.7`, because the pinned NumPy and SciPy versions have no Python 3.13 wheels.

On Render's free plan the service sleeps after about 15 minutes idle, and uploads, models and the SQLite database reset on every restart or deploy. A paid plan with a Render Disk keeps them.

| Variable | Used by | Purpose |
|---|---|---|
| `ANTHROPIC_API_KEY` | backend | Turns on LLM explanations |
| `LLM_PROVIDER` | backend | Only `anthropic` for now |
| `LLM_MODEL` | backend | Model ID, default `claude-opus-5-5` |
| `FRONTEND_URL` | backend | Allowed CORS origins |
| `BACKEND_URL` | backend | Informational only |
| `MAX_UPLOAD_MB` | backend | Upload size limit |
| `VITE_API_URL` | frontend | API address the app calls |

After deploying, check that `/api/health` returns `{"status": "ok"}`, that a small CSV uploads from the deployed frontend, and that no `.env` file is committed.

## Demo walkthrough

1. Upload `sample_data/customer_churn_sample.csv` from the dashboard, or click **Try Sample Dataset**.
2. **Data Profile:** row and column counts, missing values, target suggestions and the class imbalance in `churn`.
3. **Data Cleaning:** add "Drop duplicates" and "Fill missing (mean)", apply, and read the log.
4. **EDA and Visualizations:** statistics, the tenure and total charges correlation, a bar chart of `contract_type` and a histogram of `monthly_charges`.
5. **Ask Data and SQL Agent:** ask "average monthly charges by contract type", then edit the SQL to `DROP TABLE data` and see it rejected.
6. **ML Studio:** pick `churn` as the target, choose features and Random Forest, set a 20% test split, turn on tuning and train. The results show accuracy, precision, recall, F1, ROC-AUC, the confusion matrix and feature importance.
7. **Predictions and Reports:** predict one row by hand, upload a small CSV for batch predictions, then download the PDF report.
8. **Knowledge Assistant:** ask "What is precision?".

## Project structure

```
backend/app/
  api/         FastAPI routers
  agents/      profiling, cleaning, EDA, charts, questions, SQL, pandas, insights
  ml/          problem type, algorithm choice, preprocessing, training,
               evaluation, tuning, explainability, prediction
  analytics/   dashboard KPIs
  rag/         TF-IDF knowledge base and its markdown notes
  services/    dataset I/O, LLM provider, PDF reports
  database/    SQLite metadata
  utils/       safe filenames and SQL checks
frontend/src/
  pages/       one file per page
  components/  shared UI
  charts/      Recharts renderer
  services/    typed API client
  hooks/       dataset and toast context
sample_data/   demo CSVs and the script that makes them
```

## Limitations

- The knowledge assistant uses TF-IDF instead of an embedding model, to keep it light and runnable without a GPU.
- Without an API key, explanations fall back to fixed templates. The numbers stay the same.
- Hyperparameter search spaces are small on purpose, to suit limited compute.

## Licence

MIT. See [LICENSE](LICENSE).
