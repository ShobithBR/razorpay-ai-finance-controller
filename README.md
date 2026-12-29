<div align="center">

# 🛡 MerchantShield AI

**AI Risk Manager: stop the merchant losing money to payment fraud**

*A defense-only detector that ranks payments for human review. It does not declare fraud.*

</div>

Razorpay AI Buildathon, Track: **AI Risk Manager**. MerchantShield AI targets one class of loss, fraudulent card payments. It scores every payment, ranks them within the merchant's review capacity, explains each score, and measures precision and recall on a chronological held-out test set. It also detects fraud spikes on a live feed. Built in Python with pandas, scikit-learn and Streamlit.

> **Prototype notice.** All data is synthetic. The payment gateway, bank checks and account intelligence are simulated. No real bank or payment provider is connected. Scores rank payments for human review. They are not confirmed fraud.

## Table of contents

[Overview](#overview) · [Key features](#key-features) · [Demo video](#demo-video) · [Application screenshots](#application-screenshots) · [System architecture](#system-architecture) · [Transaction workflow](#transaction-workflow) · [Internal architecture](#internal-architecture) · [Risk scoring methodology](#risk-scoring-methodology) · [Explainability](#explainability) · [Investigation workflow](#investigation-workflow) · [Gateway ingestion](#gateway-ingestion) · [Fraud spike detection](#fraud-spike-detection) · [Model evaluation](#model-evaluation) · [Installation](#installation) · [Running the application](#running-the-application) · [Running tests](#running-tests) · [Sample dataset](#sample-dataset) · [Security considerations](#security-considerations) · [Limitations](#limitations) · [Future improvements](#future-improvements) · [Project structure](#project-structure)

## Overview

AI-enabled fraud is hitting Indian payments while returns and chargebacks quietly eat merchant margin. A merchant receives thousands of payments a day. A small number are fraudulent, and they look very much like the legitimate ones. Nobody can review every payment by hand, and a review team has limited time. A system that raises an alert on every unusual payment either floods the team or misses real cases.

> [!IMPORTANT]
> MerchantShield AI is built around one rule: the system prioritises, a human decides. It never labels a payment as fraud. It scores every payment, ranks them, explains the factors behind each score, and lets a reviewer work the top of the queue within the review capacity the merchant chooses.

### How it meets the track brief

| Track requirement | How this project responds |
|---|---|
| A working detector for one class of loss | A fraud-risk scorer (Logistic Regression) with a fraud-spike detector on the live feed. |
| Measured precision and recall on a held-out test set | Chronological split: trained on earlier payments, tested on later ones. Precision, recall, F1 and PR-AUC are reported. |
| Honest metrics including false-positive cost | Chronological held-out tests on two simulated datasets. On the 5,000-payment demo set at 10% review capacity, 20 of 48 fraud cases are caught, with 130 false positives (Rs 308,164 of genuine value flagged). On the larger offline test (555,719 payments, 2,145 fraud), precision is 77.8% and recall is 71.4%, with about 436 legitimate payments flagged, roughly 1 in 5 of those reviewed. |
| Defense only | The system only scores, ranks and explains. It never blocks a payment or acts on an account, and a human makes every decision. |
| Example direction | Fraud-spike detector. |

What this project explores:

- **Ranking over labelling.** The useful question is "which payments should a person check first?", not "is this fraud?".
- **Review capacity.** Risk bands (High / Medium / Low) depend on how many payments the merchant can actually review.
- **Explainable scores.** Each transaction shows which factors raised or lowered its risk.
- **Investigation with an audit trail.** Cases, reviewer notes, status changes and actions are stored and logged.
- **Honest evaluation.** The model is tested on later data and compared with a random baseline, and the limits of synthetic data are stated.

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

Each screenshot shows a page of the app, the files that implement it, and a short explanation of how they work.

### Access and roles

**Login.** Sign-in tab. Accounts lock for 5 minutes after 5 failed attempts.

![Login](docs/images/screenshots/login.png)

*Implemented in:* `app/app.py` (login page), `auth.py` (password hashing, lockout)

*How it works:* `auth.py` stores each user with a PBKDF2-SHA256 hash, never the password itself. On sign-in, `app/app.py` passes the entered password to `auth.py`, which hashes and compares it. After 5 failures it refuses further attempts for 5 minutes. A success puts the user and role into the Streamlit session.

**Create account.** Self-service sign-up. New accounts always receive the read-only viewer role.

![Create account](docs/images/screenshots/create-account.png)

*Implemented in:* `app/app.py` (sign-up tab), `auth.py` (user creation, roles)

*How it works:* The sign-up tab in `app/app.py` collects a username and password and calls `auth.py` to create the user. The role is fixed to viewer in code, so a sign-up cannot grant itself analyst or admin access. Only an admin can raise a role.

**Overview, admin.** Admin view of the dashboard, with the full sidebar and management pages.

![Overview, admin](docs/images/screenshots/overview-admin.png)

*Implemented in:* `app/app.py` (pages), `auth.py` (role checks)

*How it works:* `app/app.py` reads the signed-in user's role from the session and builds the sidebar from it. Admins see every page, including settings and user management. `auth.py` supplies the role the page checks.

**Overview, viewer.** Viewer view of the same dashboard. It is read-only, with no case actions.

![Overview, viewer](docs/images/screenshots/overview-viewer.png)

*Implemented in:* `app/app.py`, `auth.py` (role checks)

*How it works:* The same pages render with write actions hidden. `app/app.py` checks the role before showing buttons that open or update cases, so a viewer can read results but not change them.

### Monitoring and risk scoring

**Transaction monitoring.** Every payment with its risk score, ranked, and filtered by risk band.

![Transaction monitoring](docs/images/screenshots/monitoring.png)

*Implemented in:* `app/app.py` (page), `app/engine.py` (scoring, ranking), `policy.py` (review-capacity bands)

*How it works:* `app/engine.py` loads `transactions.csv`, validates it, and has the trained model score every payment from 0 to 100. The payments are sorted from highest to lowest. `policy.py` applies the review capacity to that ranking to label each row High, Medium or Low, and `app/app.py` displays and filters the result.

**AI risk analysis.** One payment's score, band and the factors that raised or lowered it.

![AI risk analysis](docs/images/screenshots/risk-analysis.png)

*Implemented in:* `app/engine.py` (model scoring, explanation), `app/app.py` (page)

*How it works:* For the selected payment, `app/engine.py` works out which input factors pushed the score up or down and returns them with the score. `app/app.py` shows them next to the band, so a reviewer can see why the payment ranked where it did.

**Fraud spike detection.** Compares the share of high-risk payments with a rolling baseline and raises an alert on a jump.

![Fraud spike detection](docs/images/screenshots/spike.png)

*Implemented in:* `app/app.py` (page), `app/engine.py` (scores)

*How it works:* Using the scores from `app/engine.py`, the page works out the share of High-risk payments in each recent window. It compares that share with a rolling baseline and raises an alert when the share rises well above it. An alert flags an unusual pattern. It does not prove an attack.

### Live data

**Gateway feed.** Signed events from the simulated gateway, with rejected events shown separately.

![Gateway feed](docs/images/screenshots/gateway.png)

*Implemented in:* `simulate_gateway.py` (event sender), `ingest.py` (signature, timestamp and duplicate checks), `gateway_api.py` (optional FastAPI receiver), `app/app.py` (page)

*How it works:* `simulate_gateway.py` builds synthetic payment events and signs each with HMAC-SHA256 using the `MS_WEBHOOK_SECRET` secret. `ingest.py` receives them and rejects any event with a bad signature, an old timestamp or a repeated id. Accepted events are scored and stored in SQLite. An event is flagged ALERT when its score reaches the review cutoff of the held-out data at 10% capacity. Then `app/app.py` lists them on the page. `gateway_api.py` offers the same receiver through FastAPI.

**Live stream demo.** Synthetic events scored in real time inside the app.

![Live stream demo](docs/images/screenshots/live-stream.png)

*Implemented in:* `app/app.py` (page), `app/engine.py` (scoring)

*How it works:* The page keeps generating synthetic payments and passes each one to the scorer in `app/engine.py`. The score and band appear as soon as they are computed, which shows the model working on a stream.

### Model quality

**Model performance.** Precision, recall, review-capacity results and the comparison with a random baseline.

![Model performance](docs/images/screenshots/model-performance.png)

**Implemented in:** `app/engine.py` (training, evaluation), `app/app.py` (page)

*How it works:* `app/engine.py` trains Logistic Regression and a Random Forest on the earliest 70% of the demo payments and tests them on the latest 30%. The page shows how many risky cases fall in the top slice the team can review, against a random baseline. The offline gradient-boosting results are in the Model evaluation section.

**Model validation and trust.** The chronological split, the limits of synthetic data, and what the score does and does not mean.

![Model validation and trust](docs/images/screenshots/model-validation.png)

*Implemented in:* `app/engine.py` (evaluation), `app/app.py` (page)

*How it works:* The page uses the evaluation in `app/engine.py` to show that the test data comes after the training data. It states that the data is synthetic and that a score ranks payments for review. It is not a calibrated probability of fraud.

### Reports and settings

**Reports.** Downloadable summaries of scored payments and results.

![Reports](docs/images/screenshots/reports.png)

*Implemented in:* `app/app.py` (page)

*How it works:* The page builds tables from the current scored data and offers them as downloads, so results can be shared outside the app.

**Settings.** Review capacity and other controls, available by role.

![Settings](docs/images/screenshots/settings.png)

*Implemented in:* `app/app.py` (page), `policy.py` (band rules)

*How it works:* The page lets an authorised user change the review capacity. `policy.py` turns that number into the cut-offs for High, Medium and Low, so the same scores get new bands.

### Architecture explorer

**About & Architecture.** Entry point to the interactive architecture views.

![About & Architecture](docs/images/screenshots/about.png)

*Implemented in:* `app/about_architecture.py`, `app/arch/`

*How it works:* `app/about_architecture.py` renders the page and loads the views built in `app/arch/`. The graphs come from the repository itself, so they follow the code as it changes.

**System workflow.** The seven processing stages as an interactive graph.

![System workflow](docs/images/screenshots/workflow-page.png)

*Implemented in:* `app/arch/` (workflow definition, graph viewer)

*How it works:* `app/arch/` holds the definition of the seven stages and a viewer that draws them as connected nodes. Selecting a node shows what happens at that stage.

**Code architecture.** File and import graph built by scanning the repository's own Python files.

![Code architecture](docs/images/screenshots/code-architecture-page.png)

*Implemented in:* `app/arch/` (repository scanner, graph viewer)

*How it works:* The scanner in `app/arch/` reads the project's `.py` files, finds which files import which, and groups them by role. The viewer draws files as nodes and imports as arrows.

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
| `src/risk_engine/` | `model.py` loads the saved gradient-boosting model. `scoring.py` combines the model score with the simulated bank and account signals into `assess` and `explain` |
| `src/bank_integration/` | Simulated bank adapter and payment verification, also used by the Investigation Centre in `app/app.py` |
| `src/account_intelligence/` | Simulated account-risk signals |
| `src/api.py` | Risk API that serves the gradient-boosting model with the bank and account checks |
| `demo_day3.py`, `demo_day4.py` | Command-line demos of the risk engine |
| `tests/` | Automated tests |

Dependencies: see `requirements.txt` and `requirements-dev.txt`. FastAPI and uvicorn power `gateway_api.py` and `src/api.py`.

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

There are two evaluations, on two different datasets. The Streamlit app trains Logistic Regression and Random Forest on the 5,000-payment demo set (`app/engine.py`). A separate offline script, `train_model.py`, trains a gradient-boosting model on a larger simulated dataset. That model is loaded by `src/risk_engine/model.py` and used by the risk API in `src/api.py`. The Streamlit pages do not use it.

Both evaluations train on earlier payments and test on later ones (a chronological split). A review-capacity view answers a practical question: if the team can only review the top N% of payments, how many risky cases land in that slice?

### In-app demo set (5,000 payments)

The Model Performance page evaluates on `transactions.csv`. The first 3,500 payments (70%) train the models and the latest 1,500 test them. The test set holds 48 fraud cases. Logistic Regression is compared with Random Forest using precision, recall, F1, PR-AUC and a confusion matrix.

| Measure at 10% review capacity | Result |
|---|---|
| Fraud cases caught | 20 of 48 (41.7% recall) |
| Precision | 13.3%, against a random baseline of 3.2% |
| False positives | 130 legitimate payments (Rs 308,164 in genuine value flagged) |
| False negatives | 28 fraud cases missed (Rs 92,937 in fraud value missed) |
| PR-AUC (Logistic Regression) | 0.157, about five times the 0.032 baseline |

### Larger offline evaluation

`train_model.py` trains a scikit-learn `HistGradientBoostingClassifier` on a public simulated card-fraud dataset, the Kaggle "Credit Card Transactions Fraud Detection Dataset" (`fraudTrain.csv` and `fraudTest.csv`, generated with the Sparkov simulator, 2019 to 2020). It is simulated US card data, not Indian payment data. The training file is sorted by time, the last 20% is held out for validation, and the decision threshold is chosen on that validation slice to maximise F1. The separate, later test file is used once for the numbers below. Results are saved in `models/metrics.json`.

| Measure | Result |
|---|---|
| Test payments | 555,719 (2,145 fraud, 0.39%) |
| ROC-AUC | 0.920 |
| PR-AUC | 0.694 (no-skill baseline about 0.004) |
| Decision threshold | 0.375, chosen on validation data |
| Precision / recall at that threshold | 77.8% / 71.4% |
| Payments flagged | 1,968 |
| False positives | about 436 legitimate payments (0.08% of legitimate payments) |
| Recall in the top 1% of scores | 81.7% |

To reproduce it, download the two CSV files from the dataset's Kaggle page (check the licence there), put them in a `data/` folder in the project root, and run `py train_model.py`. The `data/` folder is not committed because the files are about 500 MB.

> [!WARNING]
> Both evaluations use simulated data. They measure ranking quality on patterns generated by a simulator, not on real payments, and the demo-set numbers change when the data is regenerated. The two datasets differ, so their numbers are not directly comparable.

False positives matter because every flagged legitimate payment costs reviewer time and may annoy a good customer. Review-capacity metrics matter because a team cannot act on every alert. What counts is how much risk sits in the slice a person can actually check.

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

The repository includes `transactions.csv` and the trained model in `models/`. To regenerate them (`train_model.py` needs the Kaggle files described under Model evaluation):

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

### Risk API (optional)

`src/api.py` is a FastAPI service that scores one payment with the gradient-boosting model in `models/fraud_model.joblib` and combines the score with simulated bank and account scenarios. The model file must be loaded with the same scikit-learn version that trained it. If loading fails, retrain with `py train_model.py`.

```bash
py -m pip install fastapi uvicorn
py -m uvicorn src.api:app --port 8001
```

- `GET /health` returns the model threshold, the valid `category` values, and the available simulated bank and account scenarios.
- `POST /assess` takes a payment and returns an assessment with an explanation. Required fields are `transaction_id`, `amt`, `trans_date_trans_time`, `dob`, `lat`, `long`, `merch_lat`, `merch_long`, `city_pop` and `category`. `bank_scenario` and `account_scenario` are optional and default to `MATCH` and `CLEAN`.
- Interactive docs are at `http://127.0.0.1:8001/docs`.

Example: a payment where the simulated bank reports a different amount and the simulated account signal is high risk.

```bash
curl -s -X POST http://127.0.0.1:8001/assess -H "Content-Type: application/json" -d '{"transaction_id":"T1","amt":249.5,"trans_date_trans_time":"2020-08-01 02:14:00","dob":"1985-04-12","lat":40.7,"long":-74.0,"merch_lat":41.2,"merch_long":-73.5,"city_pop":8000000,"category":"shopping_net","bank_scenario":"AMOUNT_MISMATCH","account_scenario":"HIGH"}'
```

Abridged response:

```json
{
  "assessment": {
    "transaction_id": "T1",
    "score": 75.2,
    "priority": "HIGH",
    "fraud_probability": 0.0023,
    "components": {"M": 0.3, "V": 94.0, "A": 80.0},
    "reason_codes": [
      ["AMOUNT_MISMATCH", "Merchant reports INR 249.50, provider reports INR 24.95"],
      ["ACCOUNT_RISK_HIGH", "Provider reports high account risk"]
    ],
    "recommended_action": "Manual investigation. Preserve evidence and verify the source records. Any adverse decision needs human approval.",
    "uses_simulated_inputs": true
  }
}
```

The score combines the model's fraud probability (M, weight 50%), bank verification risk (V, 30%) and account risk (A, 20%). Here the model sees little risk, and the review priority comes from the simulated bank and account signals. The response also includes a plain-text `explanation`.

Bank verification and account signals are simulated scenarios, not live provider connections.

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
