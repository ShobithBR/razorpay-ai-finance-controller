# MerchantShield AI

**Transaction risk scoring and investigation for merchants.** Built for the Razorpay Buildathon.

> **Simulation only.** All data is synthetic. The payment gateway, bank status and account intelligence are simulated. Risk scores are predictions that rank payments for human review. They are not confirmed fraud.

## Contents

- [What it does](#what-it-does)
- [Architecture](#architecture)
- [How a transaction moves](#how-a-transaction-moves)
- [Code architecture](#code-architecture)
- [App pages and roles](#app-pages-and-roles)
- [Model results](#model-results)
- [Run it yourself](#run-it-yourself)
- [Project layout](#project-layout)
- [Security notes](#security-notes)
- [Limitations](#limitations)

## What it does

A merchant receives far more payments than a team can check by hand, and a few risky payments look like normal ones. MerchantShield AI scores every payment from 0 to 100, ranks them, explains each score, and lets a reviewer investigate the top of the ranking within a fixed review capacity.

The system prioritises payments for human review. It does not decide that a payment is fraud. Four things are kept separate:

- Model prediction
- Risk ranking
- Review priority
- Confirmed fraud, which only a human investigation can establish

## Architecture

![Reference architecture](docs/images/architecture.png)

## How a transaction moves

![System workflow](docs/images/workflow.gif)

| Stage | What happens |
|---|---|
| 1. Transaction source | Historical CSV, uploaded CSV or simulated gateway events enter the system. |
| 2. Data validation | Required columns, missing values, duplicates and invalid amounts are checked. |
| 3. ML prediction | Logistic Regression is the scorer. Random Forest is trained as a comparison. |
| 4. Risk scoring | Model output becomes a 0-100 score and every payment is ranked. |
| 5. Risk prioritisation | Review capacity (default 10%) sets the bands. High is the top 10% by score, Medium is the next 20%, Low is the rest. |
| 6. Investigation and alerts | Analysts open cases, add notes and set status. Every action is written to an audit log. |
| 7. Merchant dashboard | Overview, reports and fraud-spike alerts. |

Bands are a relative ranking for triage. They are not fixed probabilities.

## Code architecture

![Code architecture](docs/images/code_architecture.gif)

The graph comes from scanning the project's real Python files. An arrow means one file imports another. The app's **About & Architecture** page has the same view as an interactive explorer.

## App pages and roles

**Pages:** Overview, Transaction Monitoring, AI Risk Analysis, Investigation Center (with a simulated bank-status tab), Fraud Spike Detection, Gateway Feed, Live Stream Demo, Model Performance, Reports, Settings, and About & Architecture.

| Role | Can do |
|---|---|
| Viewer | Read-only dashboards. Self-service sign-up creates this role. |
| Analyst | Reviews flagged transactions, opens cases, adds notes, updates status. |
| Admin | Everything an analyst can do, plus user and settings management. The first run creates the admin. |

## Model results

On the synthetic held-out set at 10% review capacity, the model caught 20 of 48 fraud cases (about 42%). Precision was 13.3%, against a random baseline of 3.2%.

These figures come from synthetic data. They change when the data is regenerated and say nothing about real-world performance.

## Run it yourself

Requires Python 3. On Windows use `py`. On macOS or Linux use `python3`.

### 1. Install and start

```bash
git clone <repository-url>
cd razorpay-ai-finance-controller
py -m venv .venv
source .venv/Scripts/activate        # Git Bash. PowerShell: .venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
py -m streamlit run app/app.py
```

Open the URL Streamlit prints, usually `http://localhost:8501`. On first launch, create the administrator account. After that, anyone can use the **Create account** tab to make a viewer account.

### 2. Regenerate data and model (optional)

The repo already includes `transactions.csv` and the trained model in `models/`.

```bash
py gen_data.py
py train_model.py
```

### 3. Try the signed webhook demo (optional)

Use the same secret in both terminals, and never commit it.

```bash
export MS_WEBHOOK_SECRET="choose-a-long-random-secret"
py ingest.py serve
```

```bash
export MS_WEBHOOK_SECRET="choose-a-long-random-secret"
py simulate_gateway.py 20 --bad
```

Then open **Gateway Feed** in the app.

### 4. Run the tests

```bash
py -m pip install -r requirements-dev.txt
py -m pytest -q
```

### 5. Rebuild the diagrams

```bash
py -m pip install matplotlib pillow
py tools/make_readme_gifs.py
```

## Project layout

| Path | Purpose |
|---|---|
| `app/app.py` | Streamlit dashboard and login |
| `app/arch/` | About & Architecture page and workflow definition |
| `auth.py` | Users, PBKDF2 password hashing, roles, lockout |
| `store.py` | SQLite case store and audit log |
| `engine.py` | Scoring engine |
| `ingest.py`, `gateway_api.py` | Signed webhook receiver |
| `simulate_gateway.py` | Simulated payment gateway |
| `gen_data.py`, `train_model.py` | Synthetic data and model training |
| `policy.py` | Review-capacity and band rules |
| `src/` | Risk engine, account intelligence, bank integration |
| `models/` | Trained model and metrics |
| `tools/make_readme_gifs.py` | Builds the diagram and GIFs above |
| `tests/` | Test suite |

## Security notes

- Passwords are hashed with PBKDF2-SHA256. Accounts lock for 5 minutes after 5 failed sign-ins.
- Webhooks need a valid HMAC-SHA256 signature and timestamp, and duplicate events are rejected.
- Self-service sign-up is open and creates viewer accounts only. Put the app behind real access control before any real use.

## Limitations

- All data is synthetic, so results do not show how the system would perform on real payments.
- Payment verification, reconciliation, account intelligence and bank status are simulated.
- The score is a ranking signal, not a calibrated fraud probability.
- This is a working prototype, not a production system.
