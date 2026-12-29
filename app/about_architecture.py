"""About & Architecture for MerchantShield AI.
Called from app.py. It reuses the objects app.py already built (engine, store, model bundle), so no model logic is duplicated."""
import time
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

try:
    from app.bank_status import check_account
except ImportError:
    from bank_status import check_account

try:
    from app.arch.scanner import scan_project
    from app.arch.workflow import STAGES, build_workflow
    from app.arch.viewer import build_html
except ImportError:  # running with app/ as the base folder
    from arch.scanner import scan_project
    from arch.workflow import STAGES, build_workflow
    from arch.viewer import build_html

ROOT = Path(__file__).resolve().parent.parent  # project root: scanned for the code graph
RED, AMBER, GREEN, BLUE, GREY = "#EF4444", "#F59E0B", "#22C55E", "#3B82F6", "#6B7280"
STATUS_COL = {"implemented": GREEN, "simulated": AMBER, "planned": GREY}

CSS = """
<style>
.ms-hero{display:flex;gap:18px;align-items:center;padding:22px;border-radius:16px;background:linear-gradient(135deg,#0F1B33,#0B1220);border:1px solid #1F2B46}
.ms-hero h1{margin:0;font-size:32px;color:#F9FAFB}.ms-hero p{margin:4px 0 0;color:#9CA3AF;font-size:16px}
.ms-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(190px,1fr));gap:14px;margin:14px 0}
.ms-card{background:#111A2E;border:1px solid #1F2B46;border-radius:14px;padding:16px;transition:transform .25s,border-color .25s;animation:msUp .6s both}
.ms-card:hover{transform:translateY(-4px);border-color:#3B82F6}
.ms-card .ic{font-size:26px}.ms-card b{display:block;color:#F9FAFB;font-size:16px;margin-top:6px}.ms-card span{color:#9CA3AF;font-size:13px}
.ms-flow{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:8px 0}
.ms-chip{padding:7px 12px;border-radius:20px;border:2px solid;color:#F9FAFB;font-size:13px;background:#111A2E}
.ms-arrow{color:#6B7280;animation:msPulse 1.6s infinite}
.ms-pill{display:inline-block;padding:3px 10px;border-radius:12px;font-size:12px;font-weight:600;color:#0B1220;margin:2px}
.ms-split{display:flex;height:36px;border-radius:8px;overflow:hidden;font-size:13px;font-weight:600;color:#fff}
.ms-step{padding:8px 12px;border-left:4px solid #3B82F6;background:#111A2E;border-radius:6px;margin:6px 0;animation:msUp .4s both}
@keyframes msUp{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
@keyframes msPulse{0%,100%{opacity:.3}50%{opacity:1}}
</style>
"""
LOGO = """<svg width="64" height="64" viewBox="0 0 64 64"><path d="M32 4 56 13v18c0 15-10 25-24 29C18 56 8 46 8 31V13z" fill="#14305F" stroke="#3B82F6" stroke-width="3"/>
<path d="M20 32l8 8 16-17" fill="none" stroke="#22C55E" stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/></svg>"""
ICONS = ["&#128178;", "&#9201;", "&#128241;", "&#128205;", "&#128202;", "&#128100;"]


# -------------------------------------------------------------------- helpers
@st.cache_data(show_spinner=False)
def _scan(root, stamp):
    return scan_project(root)


def _stamp(root):
    skip = {"venv", ".venv", ".git", "__pycache__", "node_modules"}
    return sum(int(p.stat().st_mtime) for p in Path(root).rglob("*.py") if not skip & set(p.parts))


@st.cache_data(show_spinner=False)
def _evaluate(_engine, thr):
    return _engine.evaluate(thr)


@st.cache_data(show_spinner=False)
def _pr(_engine):
    return _engine.pr_curves()


def _pill(text, status):
    return f'<span class="ms-pill" style="background:{STATUS_COL[status]}">{text}</span>'


def _nice(name):
    return str(name).replace("_", " ").strip().title()


# -------------------------------------------------------------------- sections
def overview(engine):
    st.markdown(CSS, unsafe_allow_html=True)
    st.markdown(f'<div class="ms-hero">{LOGO}<div><h1>MerchantShield AI</h1><p>AI-powered transaction risk scoring and investigation platform</p></div></div>', unsafe_allow_html=True)
    st.markdown('<div class="ms-grid">'
                '<div class="ms-card"><div class="ic">&#127919;</div><b>SCORE</b><span>Every transaction gets a 0-100 risk score</span></div>'
                '<div class="ms-card" style="animation-delay:.15s"><div class="ic">&#128269;</div><b>EXPLAIN</b><span>See which inputs raised or lowered the score</span></div>'
                '<div class="ms-card" style="animation-delay:.3s"><div class="ic">&#128193;</div><b>INVESTIGATE</b><span>Cases, notes, statuses and an audit trail</span></div></div>', unsafe_allow_html=True)
    st.markdown("##### Transaction features the model uses")
    feats = [f[0] if isinstance(f, (tuple, list)) else f for f in list(getattr(engine, "FEATURES", []))][:6]
    cards = "".join(f'<div class="ms-card" style="animation-delay:{i*.08}s"><div class="ic">{ICONS[i % len(ICONS)]}</div><b>{_nice(f)}</b></div>' for i, f in enumerate(feats))
    st.markdown(f'<div class="ms-grid">{cards}</div>', unsafe_allow_html=True)
    st.markdown("##### Architecture preview")
    chips = "".join(f'<span class="ms-chip" style="border-color:{s["color"]}">{s["icon"]}. {s["label"]}</span><span class="ms-arrow">&#10140;</span>' for s in STAGES[:-1])
    chips += f'<span class="ms-chip" style="border-color:{STAGES[-1]["color"]}">{STAGES[-1]["icon"]}. {STAGES[-1]["label"]}</span>'
    st.markdown(f'<div class="ms-flow">{chips}</div>', unsafe_allow_html=True)
    st.caption("Current version scores historical or uploaded CSV data. Payment verification and account intelligence are simulated. No real payment gateway is connected.")


def explorer(scan, mode, pages, height=720):
    components.html(build_html(scan, build_workflow(scan, pages), mode, height), height=height + 10, scrolling=False)


def walkthrough(engine, store, B, base_scored, user, can_write, cap, actions):
    st.markdown("Runs one transaction from the **synthetic test set** through your real functions. **Local demonstration. Not a real payment gateway transaction.**")
    c1, c2 = st.columns([1, 3])
    queue_only = c2.checkbox("Pick from the review queue (riskiest transactions)", value=True)
    if c1.button("Run Example Transaction", type="primary"):
        te = base_scored()
        N = len(te)
        k = max(1, int(N * cap / 100))
        pos = int(pd.Series(range(k if queue_only else N)).sample(1).iloc[0])
        drop = [c for c in ("risk_score", "is_fraud", "band") if c in te.columns]
        raw = te.iloc[[pos]].drop(columns=drop)
        log = st.empty()
        shown = []

        def step(label):
            shown.append(label)
            log.markdown("".join(f'<div class="ms-step">{"&#9989;" if i < len(shown) - 1 else "&#9203;"} {t}</div>' for i, t in enumerate(shown)), unsafe_allow_html=True)
            time.sleep(0.45)

        try:
            step("1. Transaction received")
            step("2. Input validation (engine.validate)")
            clean, issues = engine.validate(raw)
            if clean is None:
                log.empty()
                st.error("Validation rejected this transaction: " + "; ".join(issues))
                return
            step("3. Model prediction (engine.score_df)")
            scored = engine.score_df(B["model"], clean)
            row = scored.iloc[0]
            step("4. Risk score generated")
            rank = int((te["risk_score"] > row["risk_score"]).sum())
            band = engine.band_of(rank, N, cap)
            step("5. Risk category assigned (engine.band_of)")
            bank = check_account(row["customer_id"])
            step("6. Bank / account status check (simulated)")
            ex = engine.explain(B["model"], row, B["medians"])
            step("7. Explanation and recommendation")
            time.sleep(0.2)
            log.empty()
            st.session_state["wt"] = {"raw": raw, "issues": issues, "row": row, "band": band, "ex": ex, "bank": bank}
        except Exception as exc:
            log.empty()
            st.error(f"Walkthrough stopped: {exc}")
            return
    r = st.session_state.get("wt")
    if not r:
        st.info("Press the button to run a transaction through the system.")
        return
    row, band, ex = r["row"], r["band"], r["ex"]
    st.success("Sequence complete: received, validated, predicted, scored, categorised, recommendation shown.")
    a, b = st.columns([3, 2])
    with a:
        st.markdown("**Input (what the model received)**")
        st.dataframe(r["raw"].T.rename(columns=lambda _: "value").astype(str), use_container_width=True)
        if r["issues"]:
            st.caption("Validation notes: " + "; ".join(map(str, r["issues"])))
    with b:
        st.markdown("**Model output**")
        st.metric("Risk score", f"{row['risk_score']:.1f} / 100")
        st.metric("Relative risk band", band)
        bk = r["bank"]
        {"ok": st.success, "medium": st.warning, "high": st.error}[bk.severity](f"Bank check (simulated): {bk.label}")
        if bk.severity == "ok":
            st.info("Recommended action: " + actions[band])
        else:
            st.error("Recommended action: " + bk.message)
    ch = pd.DataFrame({"factor": [e[0] for e in ex], "points": [e[3] for e in ex]})
    st.altair_chart(alt.Chart(ch).mark_bar().encode(
        x=alt.X("points:Q", title="Score points added (+) or removed (-)"), y=alt.Y("factor:N", sort="-x", title=None),
        color=alt.condition(alt.datum.points > 0, alt.value(RED), alt.value(GREEN)), tooltip=["factor:N", "points:Q"]), use_container_width=True)
    if can_write:
        if st.button("Open investigation case for this transaction"):
            why = "; ".join(f"{e[0]} (+{e[3]:.1f})" for e in ex if e[3] >= 0.5)
            made = store.open_case(row["transaction_id"], row["customer_id"], row["amount"], row["risk_score"], why, user)
            st.success("Case opened." if made else "A case already exists for this transaction.")
    else:
        st.caption("Your role is viewer (read-only), so cases cannot be opened.")


def validation(engine, B, base_scored, cap):
    st.markdown("##### What is real and what is not")
    pills = "".join(_pill(name, st_) for s in STAGES for name, st_ in s["subs"])
    st.markdown(pills + "<br>" + "".join(_pill(k, k) for k in ("implemented", "simulated", "planned")), unsafe_allow_html=True)
    st.markdown("##### Chronological split")
    thr = st.slider("Probability threshold", 0.05, 0.95, 0.5, 0.05, key="about_thr")
    r, ntr, nte, nfr = _evaluate(engine, thr)
    tot = max(ntr + nte, 1)
    st.markdown(f'<div class="ms-split"><div style="width:{100*ntr/tot:.1f}%;background:{BLUE};padding:8px 10px">Train: earliest {ntr:,} ({100*ntr/tot:.0f}%)</div>'
                f'<div style="width:{100*nte/tot:.1f}%;background:{RED};padding:8px 10px">Test: latest {nte:,}</div></div>', unsafe_allow_html=True)
    st.caption(f"The model is tested on later transactions than it learned from. The test set contains {nfr} fraud cases.")
    st.markdown("##### Logistic Regression vs Random Forest (held-out test set)")
    st.dataframe(r.round(3), use_container_width=True)
    try:
        long = r.reset_index().melt(r.reset_index().columns[0], var_name="metric", value_name="value")
        long = long[pd.to_numeric(long["value"], errors="coerce").notna()]
        idc = long.columns[0]
        st.altair_chart(alt.Chart(long).mark_bar().encode(
            x=alt.X("metric:N", title=None), y=alt.Y("value:Q"), xOffset=f"{idc}:N",
            color=alt.Color(f"{idc}:N", legend=alt.Legend(orient="bottom")), tooltip=[f"{idc}:N", "metric:N", "value:Q"]), use_container_width=True)
    except Exception:
        pass
    pc, base_rate = _pr(engine)
    if len(pc):
        st.markdown("##### Precision-recall curve")
        st.altair_chart(alt.Chart(pc).mark_line().encode(x="recall:Q", y="precision:Q", color=alt.Color("model:N", legend=alt.Legend(orient="bottom")),
                                                           tooltip=["model:N", "recall:Q", "precision:Q"]), use_container_width=True)
        st.caption(f"Random guessing sits at precision {base_rate:.3f}.")
    st.markdown(f"##### Confusion matrix at your review capacity ({cap}% of payments)")
    te = base_scored()
    kk = max(1, int(len(te) * cap / 100))
    top, rest = te.head(kk), te.iloc[kk:]
    tp, fp = int(top["is_fraud"].sum()), int((top["is_fraud"] == 0).sum())
    fn, tn = int(rest["is_fraud"].sum()), int((rest["is_fraud"] == 0).sum())
    cm = pd.DataFrame({"Actual": ["Fraud", "Fraud", "Genuine", "Genuine"], "Predicted": ["Flagged", "Not flagged", "Flagged", "Not flagged"], "Count": [tp, fn, fp, tn]})
    base_c = alt.Chart(cm).encode(x=alt.X("Predicted:N", title=None), y=alt.Y("Actual:N", title=None))
    st.altair_chart(base_c.mark_rect().encode(color=alt.Color("Count:Q", scale=alt.Scale(scheme="blues"), legend=None)) +
                    base_c.mark_text(fontSize=22, color="white").encode(text="Count:Q"), use_container_width=True)
    c = st.columns(4)
    c[0].metric("False positives", f"{fp:,}", help="Genuine payments flagged for review")
    c[1].metric("False negatives", f"{fn:,}", help="Fraud cases not flagged")
    c[2].metric("Genuine value flagged", f"Rs {top.loc[top.is_fraud == 0, 'amount'].sum():,.0f}", help="Sent for extra checks, not necessarily lost")
    c[3].metric("Fraud value missed", f"Rs {rest.loc[rest.is_fraud == 1, 'amount'].sum():,.0f}")
    st.caption("All figures come from engine.evaluate(), engine.pr_curves() and the scored held-out synthetic test set. Nothing here is typed in by hand.")


# -------------------------------------------------------------------- entry point
def render_about(engine, store, bundle, base_scored, user, can_write, cap, actions, pages):
    scan = _scan(str(ROOT), _stamp(ROOT))
    t1, t2, t3, t4, t5 = st.tabs(["Product Overview", "Interactive System Workflow", "Code Architecture Explorer", "Transaction Walkthrough", "Model Validation & Trust"])
    with t1:
        overview(engine)
    with t2:
        explorer(scan, "workflow", [p for p in pages])
    with t3:
        explorer(scan, "code", pages)
        st.caption(f"Built by scanning {len([n for n in scan['nodes'] if n['kind'] == 'file'])} Python files in this project. Click a file to open its functions.")
    with t4:
        walkthrough(engine, store, bundle, base_scored, user, can_write, cap, actions)
    with t5:
        validation(engine, bundle, base_scored, cap)