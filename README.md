<div align="center">

# 🛡 MerchantShield AI

**AI-Powered Transaction Risk Scoring and Investigation Platform**

*Helps merchants decide which payments a person should check first. It does not declare fraud.*

</div>

Razorpay AI Buildathon, Track 02 submission. Built in Python with pandas, scikit-learn and Streamlit. It includes a scoring engine, a Streamlit application, an architecture explorer built from the repository's own source, a signed webhook receiver, and a case-management store with an audit log.

> **Prototype notice.** All data is synthetic. The payment gateway, bank checks and account intelligence are simulated. No real bank or payment provider is connected. Scores rank payments for human review. They are not confirmed fraud.

## Table of contents

[Overview](#overview) · [Key features](#key-features) · [Demo video](#demo-video) · [Application screenshots](#application-screenshots) · [System architecture](#system-architecture) · [Transaction workflow](#transaction-workflow) · [Internal architecture](#internal-architecture) · [Risk scoring methodology](#risk-scoring-methodology) · [Explainability](#explainability) · [Investigation workflow](#investigation-workflow) · [Gateway ingestion](#gateway-ingestion) · [Fraud spike detection](#fraud-spike-detection) · [Model evaluation](#model-evaluation) · [Installation](#installation) · [Running the application](#running-the-application) · [Running tests](#running-tests) · [Sample dataset](#sample-dataset) · [Security considerations](#security-considerations) · [Limitations](#limitations) · [Future improvements](#future-improvements) · [Project structure](#project-structure)

## Overview

A merchant receives thousands of payments a day. A small number are fraudulent, and they look very much like the legitimate ones. Nobody can review every payment by hand, and a review team has limited time. A system that raises an alert on every unusual payment either floods the team or misses real cases.

> [!IMPORTANT]
> MerchantShield AI is built around one rule: the system prioritises, a human decides. It never labels a payment as fraud. It scores every payment, ranks them, explains the factors behind each score, and lets a reviewer work the top of the queue within the review capacity the merchant chooses.

What this project explores:

- **Ranking over labelling.** The useful question is "which payments should a person check first?", not "is this fraud?".
- **Review capacity.** Risk bands (High / Medium / Low) depend on how many payments the merchant can actually review.
- **Explainable scores.** Each transaction shows which factors raised or lowered its risk.
- **Investigation with an audit trail.** Cases, reviewer notes, status changes and actions are stored and logged.
- **Honest evaluation.** The model is tested on later (chronological) data and compared with a random baseline, and the limits of synthetic data are stated.

## Key features

| Capability | What it does | Status |
|---|---|---|
| Ingestion | Reads historical CSV, uploaded CSV and simulated gateway events | Implemented |
| Input validation | Checks required columns, missing values, duplicates and invalid amounts | Implemented |
| ML risk prediction | Logistic Regression scorer with a Random Forest comparison | Implemented |
| Risk score and ranking | 0-100 score, all transactions ranked | Implemented |
| Review-capacity bands | High / Medium / Low depend on the chosen review capacity | Implemented |
| Per-transaction explanation | Factors that raised or lowered the score | Implemented |
| Investigation | Cases, reviewer notes, status updates | Implemented |
| Audit log | Actions recorded in SQLite | Implemented |
| Fraud spike detection | Rolling-baseline alert on the share of high-risk payments | Implemented |
| Signed webhook receiver | HMAC-SHA256 signature, timestamp check, duplicate protection | Implemented (events are simulated) |
| Live stream demo | Synthetic events scored in real time in the app | Implemented |
| Role-based access | Viewer, analyst, admin. Self-service sign-up creates viewers | Implemented (prototype) |
| Architecture explorer | Workflow, code graph, example walkthrough, model validation | Implemented |
| Payment verification and reconciliation | Checks a payment against a bank record | Simulated |
| Account intelligence | Account-risk signals | Simulated |
| Bank / account status | Active, Blocked by bank, Blocked by account holder, Temporarily frozen. Demo only, does not change the score | Simulated |
| Live payment gateway | Real provider connection | Not implemented |

## Demo video

🎬 Walkthrough of every page, role-based login and the live demo.

[![Watch the demo](docs/images/video-thumbnail.png)](VIDEO_LINK_HERE)

## Application screenshots

| | |
|---|---|
| **Login**<br>![Login](docs/images/screenshots/login.png) | **Create account**<br>![Create account](docs/images/screenshots/create-account.png) |
| **Overview (admin)**<br>![Overview (admin)](docs/images/screenshots/overview-admin.png) | **Overview (viewer)**<br>![Overview (viewer)](docs/images/screenshots/overview-viewer.png) |
| **Transaction monitoring**<br>![Transaction monitoring](docs/images/screenshots/monitoring.png) | **AI risk analysis**<br>![AI risk analysis](docs/images/screenshots/risk-analysis.png) |
| **Fraud spike detection**<br>![Fraud spike detection](docs/images/screenshots/spike.png) | **Gateway feed**<br>![Gateway feed](docs/images/screenshots/gateway.png) |
| **Live stream demo**<br>![Live stream demo](docs/images/screenshots/live-stream.png) | **Model performance**<br>![Model performance](docs/images/screenshots/model-performance.png) |
| **Model validation and trust**<br>![Model validation and trust](docs/images/screenshots/model-validation.png) | **Reports**<br>![Reports](docs/images/screenshots/reports.png) |
| **Settings**<br>![Settings](docs/images/screenshots/settings.png) | **About & Architecture**<br>![About & Architecture](docs/images/screenshots/about.png) |
| **Code architecture page**<br>![Code architecture page](docs/images/screenshots/code-architecture-page.png) | **System workflow page**<br>![System workflow page](docs/images/screenshots/workflow-page.png) |

## System architecture

![Reference architecture](docs/images/architecture.png)

The About & Architecture page shows the same seven stages as an interactive graph.

## Transaction workflow

![System workflow](docs/images/workflow.gif)

| Stage | What happens |
|---|---|
| 1. Transaction source | Historical CSV, uploaded CSV or simulated gateway events enter. |
| 2. Data validation | Columns, missing values, duplicates and invalid amounts are checked. |
| 3. ML prediction | Logistic Regression scores each payment. |
| 4. Risk scoring | Output becomes a 0-100 score and a ranking. |
| 5. Risk prioritisation | Review capacity decides High, Medium and Low. |
| 6. Investigation and alerts | Cases, notes, status, spike alerts and the audit log. |
| 7. Merchant dashboard | Overview, reports and alerts. |

The Walkthrough on the About & Architecture page follows one synthetic transaction end to end: validation, model score, risk band, the factors behind the score, the simulated bank status, and the recommended review action. The bank status is shown for context and never changes the model score.

## Internal architecture

![Code architecture](docs/images/code_architecture.gif)

The graph is generated by scanning the repository's real Python files. An arrow means one file imports another.

| File | Responsibility |
|---|---|
| `app/app.py` | Streamlit application, sidebar navigation and pages |
| `app/engine.py` | Data loading, validation, model training, scoring, explanation and evaluation |
| `app/store.py` | SQLite storage for cases, notes, events and audit log |
| `app/bank_status.py` | Simulated bank / account-holder status check |
| `app/about_architecture.py` | About & Architecture page |
| `app/arch/` | Repository scanner, workflow definition and graph viewer |
| `auth.py` | Users, roles and sign-in |
| `gen_data.py` | Synthetic data generator |
| `train_model.py` | Model training |
| `policy.py` | Review-capacity and band rules |
| `ingest.py` | Signed webhook receiver |
| `gateway_api.py` | Optional FastAPI receiver |
| `simulate_gateway.py` | Simulated payment gateway |
| `src/` | Risk engine, simulated bank integration and account intelligence modules |
| `tests/` | Automated tests |

Dependencies: see `requirements.txt` and `requirements-dev.txt`. FastAPI and uvicorn are optional and only needed for `gateway_api.py`.

## Risk scoring methodology

1. **Validate** the input and clean it.
2. **Predict.** Logistic Regression estimates how likely each payment is to look like a risky case.
3. **Score.** The prediction becomes a 0-100 risk score.
4. **Rank.** All payments are sorted from highest to lowest score.
5. **Band.** The merchant sets a review capacity, for example 10%. The top of the ranking becomes High, then Medium, then Low. The same score can fall in a different band if capacity changes.

Four ideas are kept apart:

| Term | Meaning |
|---|---|
| Model prediction | The raw output of the model |
| Risk ranking | The position of a payment among all payments |
| Review priority | Which payments a person should look at first, given capacity |
| Confirmed fraud | Established only by a human investigation. Never decided by the system |

A risk score is a ranking signal. It is not a calibrated probability of fraud.

## Explainability

Each transaction shows the factors that raised or lowered its score, so a reviewer can see why it ranked where it did. The AI Risk Analysis page shows the transaction's details, its risk score and band, the contributing factors and the recommended review priority.

## Investigation workflow

A flagged transaction becomes a case. The reviewer reads the details and contributing factors, adds a note, and updates the case status. Every action is written to the audit log in SQLite, with who did it and when.

## Gateway ingestion

Events come from `simulate_gateway.py`, not from a real provider. Each event passes through five checks and steps before it appears on the Gateway Feed page:

1. HMAC-SHA256 signature check.
2. Timestamp validation.
3. Duplicate protection.
4. Event processing.
5. Risk scoring.

The shared secret is read from the `MS_WEBHOOK_SECRET` environment variable and is never stored in the repository. Events that fail the signature or timestamp check, or that repeat an earlier event, are rejected.

## Fraud spike detection

The Fraud Spike Detection page compares the share of high-risk payments in recent data with a rolling baseline and raises an alert when the share rises well above it. An alert means the pattern is unusual and worth a look. It does not prove an attack, and a small or noisy window can cause false alerts.

## Model evaluation

The model is trained on earlier payments and tested on later ones (a chronological split). Logistic Regression is compared with Random Forest using precision, recall, F1, PR-AUC and a confusion matrix. A review-capacity view answers a practical question: if the team can only review the top N% of payments, how many risky cases land in that slice?

| Measure | Synthetic held-out test set |
|---|---|
| Review capacity | 10% |
| Fraud cases caught | 20 of 48 (about 42%) |
| Precision in reviewed slice | 13.3% |
| Random baseline precision | 3.2% |

The full figures are saved in `models/metrics.json` and shown on the Model Performance page.

> [!WARNING]
> These results measure ranking quality on synthetic data generated by this project. They show the system works as designed on those patterns. They do not show how it would perform on real payments, and they change when the data is regenerated.

Review-capacity metrics matter because a team cannot act on every alert. What counts is how much risk sits in the slice a person can actually check.

## Installation

Requires Python 3 and Git.

**Windows (Git Bash)**

```bash
git clone <repository-url>
cd razorpay-ai-finance-controller
py -m venv .venv
source .venv/Scripts/activate
py -m pip install -r requirements.txt
```

**Windows (PowerShell)**

```powershell
git clone <repository-url>
cd razorpay-ai-finance-controller
py -m venv .venv
.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
```

**macOS / Linux**

```bash
git clone <repository-url>
cd razorpay-ai-finance-controller
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install -r requirements.txt
```

The repository includes `transactions.csv` and the trained model in `models/`. To regenerate them:

```bash
py gen_data.py
py train_model.py
```

## Running the application

```bash
py -m streamlit run app/app.py
```

Always run from the project root. Starting from inside `app/` causes a "transactions.csv was not found" error. Open `http://localhost:8501`. On first run, create the administrator account, then sign in. Anyone can later use the **Create account** tab to make a viewer account.

### Simulated gateway (optional)

Use two terminals in the project root with the virtual environment active. Both terminals must use the same secret.

```bash
# Terminal 1
export MS_WEBHOOK_SECRET="choose-a-long-random-secret"
py ingest.py serve
```

```bash
# Terminal 2
export MS_WEBHOOK_SECRET="choose-a-long-random-secret"
py simulate_gateway.py 20 --bad
```

Open the Gateway Feed page and refresh. For the optional FastAPI receiver: `py -m pip install fastapi uvicorn`, then `py -m uvicorn gateway_api:app --port 8000`.

## Running tests

```bash
py -m pip install -r requirements-dev.txt
py -m pytest tests
```

Passing tests show the software behaves as intended. They do not prove real-world fraud detection accuracy.

To rebuild the diagram and GIFs in this README:

```bash
py -m pip install matplotlib pillow
py tools/make_readme_gifs.py
```

## Sample dataset

`transactions.csv` is generated by `gen_data.py`. It contains synthetic payments only, with no real financial or personal data. For a larger set, run `py gen_data.py 20000`.

## Security considerations

- Webhook events are signed with HMAC-SHA256, checked for age, and de-duplicated.
- Passwords are hashed with PBKDF2-SHA256, and accounts lock for 5 minutes after 5 failed sign-ins.
- Access is role-based: viewer (read-only), analyst, admin.
- Self-service sign-up is open and creates viewer accounts only.
- The login is a prototype: no HTTPS, no multi-factor authentication, no password reset.
- Use only synthetic or properly anonymised data. Never commit secrets, `.env` files or the database.
- This is not production-grade security.

## Limitations

- Training and evaluation data are synthetic, with no real-world validation.
- Bank checks, account intelligence and the payment gateway are simulated.
- No live payment gateway integration.
- The model can produce false positives and false negatives.
- Results depend on the distribution of the generated data.
- Prototype login without HTTPS, MFA or password reset.

## Future improvements

- Real payment provider integration.
- Evaluation on real, consented data.
- Model drift monitoring and continuous evaluation.
- Richer explainability.
- Production-grade authentication and secure deployment.

## Project structure

```text
.
|-- app/
|   |-- app.py                  Streamlit application
|   |-- engine.py               Scoring, model, explanation, evaluation
|   |-- store.py                SQLite cases, notes, audit log
|   |-- bank_status.py          Simulated bank status
|   |-- about_architecture.py   About & Architecture page
|   `-- arch/                   Scanner, workflow, graph viewer
|-- src/                        Risk engine, bank integration, account intelligence
|-- models/                     Trained model and metrics
|-- tests/                      Automated tests
|-- tools/                      Diagram and GIF builder
|-- docs/images/                Architecture diagram, GIFs, screenshots
|-- .streamlit/                 Streamlit config
|-- auth.py  gen_data.py  train_model.py  policy.py
|-- ingest.py  gateway_api.py  simulate_gateway.py
|-- transactions.csv
|-- requirements.txt  requirements-dev.txt  README.md
```
