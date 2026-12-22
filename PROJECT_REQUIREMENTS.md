# Construction Predictor - Project Requirements Document

## 1. Purpose

This document describes the complete requirements and workflow for the Construction Predictor project. It explains how the system is designed, how users interact with it, and how the application processes data from input to prediction output.

> Note: The existing `README.md` and `requirements.txt` remain unchanged. This file is an additional requirements document that complements the project documentation.

## 2. Project Overview

Construction Predictor is an AI-powered web application that helps contractors and construction managers estimate project cost, forecast delays, and assess risk for construction projects. It also supports material rate lookups, live price updates, crowdsourced price reporting, and PDF report generation.

## 3. Primary Goals

- Provide accurate construction cost prediction and delay estimates
- Offer risk analysis and recommendations for construction projects
- Allow users to save and manage projects
- Support admin workflows for project completion and feedback review
- Provide regional material rates and live price tracking
- Generate professional PDF reports for predictions
- Enable training and updating machine learning models from historical data

## 4. User Roles

- **General User**: Can submit project predictions, view prediction history, and request quick estimates.
- **Project Manager**: Can create and manage construction projects, then request predictions tied to those projects.
- **Admin**: Has access to protected operations like editing and deleting projects, marking projects complete, and reviewing feedback.

## 5. Key Functional Requirements

1. Collect project input parameters including project type, location, area, workforce, timeline, material quality, complexity, and risk factors.
2. Validate all incoming user data for required fields, numeric ranges, and allowed string values.
3. Execute cost and delay prediction using trained machine learning models if available.
4. Fall back to rule-based estimation when trained ML models are missing.
5. Store prediction results and project details in a database.
6. Provide API endpoints for project management, prediction history, rates, live prices, and admin feedback.
7. Support PDF generation for prediction reports.
8. Allow administrators to mark projects complete and compare predicted values with actual outcomes.
9. Track live material prices and crowdsourced reports.
10. Enforce rate limits for API endpoints and protect sensitive admin actions.

## 6. High-Level Workflow

### 6.1 Application Setup and Startup

1. Install Python dependencies from `requirements.txt`.
2. Run the web application from `run.py`.
3. The Flask app factory in `app/__init__.py` configures:
   - Flask app settings
   - database initialization with SQLAlchemy and Flask-Migrate
   - rate limiting with Flask-Limiter
   - CORS policy
   - security headers and session lifetime
   - application routes
4. The app creates database tables automatically if needed.

### 6.2 User Project Flow

1. A user creates a project through `POST /api/projects`.
2. The server validates the project details and saves a new `Project` record in the database.
3. The user can retrieve project information using `GET /api/projects/<id>`.
4. The project details may later be updated by an admin via `PUT /api/projects/<id>`.
5. An admin can delete a project through `DELETE /api/projects/<id>`.
6. After the project completes, an admin can mark it complete using `POST /api/projects/<id>/complete`.
7. When complete, the app calculates prediction accuracy by comparing stored predicted values against actual cost and duration.

### 6.3 Prediction Flow

1. A prediction request is sent to `POST /api/predictions/predict`.
2. The app performs input validation and sanitization.
3. Default values are applied for optional fields.
4. The `CostDelayPredictor` loads trained models from `trained_models/` if available.
5. If models are present:
   - numerical, boolean, and categorical features are preprocessed
   - categorical values are label-encoded
   - features are scaled
   - cost, delay, and delay probability predictions are produced
6. If models are unavailable, the system uses a rule-based fallback estimator.
7. The app calculates a risk score, risk factors, and prediction confidence intervals.
8. Prediction results are saved in the `Prediction` table with `input_data` and outcome values.
9. The app returns a structured JSON payload containing predicted cost, delay, risk, and recommendation details.

### 6.4 Quick Estimates

- `POST /api/predictions/quick-estimate` provides a lightweight estimate without saving the prediction to the database.
- This endpoint is intended for faster, transactional usage.

### 6.5 Prediction History

- `GET /api/predictions/history` returns the most recent prediction entries.
- `GET /api/predictions/<id>` returns details for a single prediction.

### 6.6 Material Rates and Live Prices

- `GET /api/rates/summary` returns region-specific material rate summaries.
- `GET /api/rates/materials`, `GET /api/rates/materials/<material_id>`, and labor endpoints provide detailed rate data.
- `GET /api/rates/regions` and `GET /api/rates/categories` provide market metadata.
- `GET /api/rates/live` returns live price information from cached or fetched sources.
- `GET /api/rates/live/history/<material_id>` returns historical pricing for a material.
- `GET /api/rates/live/alerts` returns price change alerts based on configurable thresholds.
- `POST /api/rates/crowdsourced/report` receives user-submitted material price reports.

### 6.7 Admin Workflows

1. Admin logs in using the password stored in `ADMIN_PASSWORD` environment variable.
2. After authentication, admin access is granted to protected routes.
3. Admin can view feedback and prediction statistics through `/admin/api/feedbacks` and related endpoints.
4. Admin can manage projects, mark completion, and delete records.

### 6.8 PDF Report Generation

- The PDF generator produces a professional report using `reportlab`.
- The service renders project details, cost summary, delay analysis, risk assessment, and recommendations into a PDF document.
- This output can be used for client proposals and executive summaries.

### 6.9 Model Training Workflow

1. Training is executed by running `python train_models.py`.
2. Training loads historical data from `data/sample_data.csv`.
3. Data preprocessing includes label encoding of categorical features and conversion of boolean values.
4. The script trains multiple models:
   - XGBoost regressor for cost prediction
   - Gradient Boosting regressor for delay prediction
   - Random Forest classifier for delay probability
5. The trained models and preprocessing artifacts are saved to `trained_models/`.
6. The live application loads these models automatically when available.

## 7. Data Model

### 7.1 Project Data

Required fields:
- `name`
- `project_type`
- `location`
- `total_area_sqft`
- `num_workers`
- `planned_duration_days`

Optional fields:
- `num_floors`
- `material_quality`
- `complexity_level`
- `has_basement`
- `weather_risk_zone`
- `contractor_experience_years`
- `actual_cost`
- `actual_duration_days`

### 7.2 Prediction Data

The prediction model stores:
- complete input snapshot as JSON
- predicted cost
- predicted delay
- delay probability
- risk score
- lower/upper bounds for cost and delay
- list of identified risk factors

### 7.3 Material Rate Data

Material rate records contain:
- material ID and name
- category and unit
- regional rates and brand rate details
- historical price data
- alert thresholds for price movement

### 7.4 Crowdsourced Price Reports

Reports include:
- reporter city and region
- material name and category
- reported price and unit
- optional brand and notes
- verification flag

## 8. Technical Architecture

- **Flask** as the application framework
- **Flask-SQLAlchemy** for database access
- **Flask-Migrate** for schema changes
- **Flask-Limiter** for rate limiting
- **Flask-CORS** for cross-origin requests
- **pandas / NumPy / scikit-learn / XGBoost** for model training and prediction
- **joblib** to serialize models and data transformers
- **reportlab** for PDF generation
- **BeautifulSoup / requests** for live price fetching and scraping
- **SQLite** as the local database backend

## 9. Security and Non-Functional Requirements

- Input validation protects against invalid or malformed data.
- Rate limiting prevents abuse of prediction and reporting endpoints.
- Admin-only endpoints require authentication using a configurable password.
- Security headers are added to responses.
- Cross-origin resource sharing is restricted in production with origin configuration.
- Session timeout is enforced for logged-in admin sessions.

## 10. Deployment Notes

- Run `python run.py` to start the web application.
- Set `ADMIN_PASSWORD` before enabling admin features.
- If live price or rate data is unavailable, cached data is used where possible.
- Ensure `trained_models/` contains the required serialized models for AI predictions.
- Use `python train_models.py` to refresh training models from historical data.

## 11. Glossary

- **Prediction**: A single model output estimating cost and delay for a project.
- **Project**: A stored construction planning record with input parameters.
- **Risk Score**: Numeric score (0-100) representing potential project risk.
- **Live Prices**: Market price data fetched or cached for construction materials.
- **Crowdsourced Report**: A user-submitted material price report.

## 12. Document Version

- Version: 2.0
- Updated: 2026-12-22
- Changelog: Added multi-tenant user accounts, database-backed material/labor rates, Alembic migrations, legal/disclaimer pages, Free Beta Razorpay-ready user schema, and the Transport Rate-Contract Tender module (`DomainRouter`, read-only Excel BOQ & Tamil/English PDF parsers, Contradiction Auditor, bottom-up OPEX engine, and `HistoricalTransportAward` ML-readiness).
