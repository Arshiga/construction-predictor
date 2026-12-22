# AI-Powered Construction & Rate-Contract Tender Prediction Platform

A production-ready SaaS web application for Indian contractors to estimate **construction projects** (ML cost/delay + CPWD/PWD SOR BOQ) and analyze **transport / dairy milk distribution rate-contract tenders** (Tamil/English PDF + read-only Excel BOQ + e-Procurement Portal).

## Key Capabilities

- **Construction Cost & Delay Predictor (`CostDelayPredictor`):** XGBoost point + 10th/90th percentile quantile bounds, Gradient Boosting delay days, Random Forest delay probability, and risk analysis.
- **Government Tender BOQ Estimator (`GovtCostEstimator`):** Deterministic CPWD/PWD SOR BOQ calculations for buildings, roads, and drains with PDF export.
- **Transport & Rate-Contract Tender Analyzer (`TransportRatePredictor` + `auditor.py`):**
  - Read-only Excel BOQ parser (`.xlsx`/`.xlsm`/`.xls`) that never modifies macro templates and flags hidden tax columns.
  - Bilingual Tamil + English PDF & Portal metadata extractor.
  - Cross-source Contradiction & Compliance Auditor + ready-to-submit Pre-Bid clarification questions.
  - Bottom-up OPEX break-even engine with strict missing-input guardrails, working-capital lockup summary, and `HistoricalTransportAward` ML-readiness wrapper.
- **Multi-Tenant Accounts & Security:** Session-based user auth (`/api/auth/*`), per-user project/prediction/tender isolation, admin-protected rate/award mutations, rate limiting, and legal pages (`/terms`, `/privacy`, `/disclaimer`).
- **Database & Migrations:** SQLAlchemy + Alembic (`Flask-Migrate`) supporting PostgreSQL in production and SQLite locally.

## Quick Start (Local Development)

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Apply database migrations:**
   ```bash
   FLASK_APP=run:app flask db upgrade
   ```
3. **Train construction ML models (if `trained_models/` is empty):**
   ```bash
   python train_models.py
   ```
4. **Run the application:**
   ```bash
   python run.py
   ```
   Open `http://localhost:5000`.

## Environment & Deployment

Configure production secrets using `.env.example`:
- `FLASK_ENV=production`
- `SECRET_KEY` (required in production)
- `DATABASE_URL` (PostgreSQL URI)
- `REDIS_URL` (shared rate-limit storage)
- `ALLOWED_ORIGINS` (comma-separated origins)
- `ADMIN_PASSWORD` or `ADMIN_PASSWORD_HASH`
- `BILLING_ENABLED=false` (Free Beta; Razorpay placeholders ready for Phase 4)

Deploy via `Dockerfile` or `render.yaml` (`bash build.sh` + `gunicorn run:app --config gunicorn_config.py`).

## Testing

```bash
python -m pytest -v
```

Includes `tests/test_predictor.py` (ML pipeline, auth, multi-tenancy, DB-backed rates, legal pages) and `tests/test_transport_tender.py` (DomainRouter, implied department rate sensitivity, missing-input refusal, bottom-up OPEX, working capital, read-only BOQ & Tamil/English discrepancy audit).
