import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import asyncio, json, os, time
import altair as alt
import pandas as pd
import streamlit as st
import auth, app.engine as engine, app.store as store
from app.engine import FEATURES

st.set_page_config(page_title="MerchantShield AI", layout="wide")
st.markdown("""<style>
div[data-testid="stMetric"]{background:#172033;border:1px solid #243049;border-radius:12px;padding:12px 16px}
div[data-testid="stMetricValue"]{font-size:1.5rem}
[data-testid="stSidebar"]{background:#0f172a;border-right:1px solid #1f2937}
[data-testid="stSidebar"] [role="radiogroup"]{gap:4px}
[data-testid="stSidebar"] [role="radiogroup"] label{padding:10px 14px;border-radius:10px;width:100%;cursor:pointer;border:1px solid transparent}
[data-testid="stSidebar"] [role="radiogroup"] label > div:first-child{display:none}
[data-testid="stSidebar"] [role="radiogroup"] label:hover{background:#172033}
[data-testid="stSidebar"] [role="radiogroup"] label:has(input:checked){background:#1e3a8a55;border:1px solid #3B82F6}
.brand{font-size:20px;font-weight:700;color:#F9FAFB;padding:6px 4px 2px 4px}
.brand-sub{font-size:12px;color:#9CA3AF;padding:0 4px 14px 4px}
.pill{display:inline-block;background:#0f2a1a;color:#22C55E;border:1px solid #14532d;border-radius:999px;padding:3px 12px;font-size:12px;margin:14px 4px}
</style>""", unsafe_allow_html=True)

if not os.path.exists("transactions.csv"):
    st.error("transactions.csv was not found in " + os.getcwd() + ". Open a terminal in this folder and run:  py gen_data.py")
    st.stop()

ss = st.session_state

# ------------------------------------------------------------------ login gate
if "user" not in ss:
    st.title("MerchantShield AI")
    if not auth.has_users():
        st.subheader("First-time setup: create the administrator account")
        u = st.text_input("Admin username")
        p1 = st.text_input("Password (8+ characters)", type="password")
        p2 = st.text_input("Repeat password", type="password")
        if st.button("Create admin"):
            if p1 != p2:
                st.error("Passwords do not match.")
            else:
                try:
                    auth.create_user(u, p1, "admin", actor="setup")
                    st.success("Admin created. Reload the page and sign in.")
                except ValueError as e:
                    st.error(str(e))
    else:
        tab_in, tab_up = st.tabs(["Sign in", "Create account"])
        with tab_in:
            u = st.text_input("Username", key="si_user")
            p = st.text_input("Password", type="password", key="si_pass")
            if st.button("Sign in"):
                user, msg = auth.authenticate(u, p)
                if user:
                    ss["user"] = user
                    st.rerun()
                else:
                    st.error(msg)
        with tab_up:
            st.caption("New accounts get read-only Viewer access. An administrator can change the role later.")
            nu = st.text_input("Choose a username", key="su_user")
            np1 = st.text_input("Password (8+ characters)", type="password", key="su_p1")
            np2 = st.text_input("Repeat password", type="password", key="su_p2")
            if st.button("Create account"):
                if np1 != np2:
                    st.error("Passwords do not match.")
                else:
                    try:
                        auth.create_user(nu, np1, "viewer", actor="self_signup")
                        st.success("Account created. Open the Sign in tab to log in.")
                    except ValueError as e:
                        st.error(str(e))
    st.stop()

USER, ROLE = ss["user"]["username"], ss["user"]["role"]
CAN_WRITE = auth.can_write_cases(ROLE)
IS_ADMIN = auth.is_admin(ROLE)

RED, AMBER, GREEN, BLUE = "#EF4444", "#F59E0B", "#22C55E", "#3B82F6"
BAND_COLORS = alt.Scale(domain=["High", "Medium", "Low"], range=[RED, AMBER, GREEN])
ACTION = {"High": "Refer for manual review before fulfilment.",
          "Medium": "Request additional verification from the customer.",
          "Low": "Allow normal processing and keep monitoring."}
PAGES = ["Overview", "Transaction Monitoring", "AI Risk Analysis", "Investigation Center",
         "Fraud Spike Detection", "Gateway Feed", "Live Stream Demo", "Model Performance", "Reports", "Settings",
         "About & Architecture"]
ICONS = {"Overview": "▦", "Transaction Monitoring": "⇄", "AI Risk Analysis": "✦", "Investigation Center": "⌕",
         "Fraud Spike Detection": "⚡", "Gateway Feed": "⇉", "Live Stream Demo": "◉", "Model Performance": "◔",
         "Reports": "▤", "Settings": "⚙", "About & Architecture": "ⓘ"}

@st.cache_resource
def get_bundle():
    return engine.select_model()

@st.cache_data
def base_scored():
    _, te = engine.split(engine.load())
    return engine.score_df(get_bundle()["model"], te)

@st.cache_data
def cached_eval(thr):
    return engine.evaluate(thr)

@st.cache_data
def cached_pr():
    return engine.pr_curves()

B = get_bundle()
MODEL, MEDIANS = B["model"], B["medians"]

ss.setdefault("review_cost", 50)
ss.setdefault("spike_z", 3.0)
ss.setdefault("spike_window", 7)

sb = st.sidebar
sb.markdown('<div class="brand">🛡 MerchantShield AI</div><div class="brand-sub">Merchant risk management</div>',
            unsafe_allow_html=True)
page = sb.radio("Navigation", PAGES, format_func=lambda p: f"{ICONS[p]}   {p}", label_visibility="collapsed")
sb.markdown('<span class="pill">● Simulation mode</span>', unsafe_allow_html=True)
sb.caption(f"Signed in as **{USER}** ({ROLE})")
if sb.button("Sign out"):
    del ss["user"]
    st.rerun()
issues = []
with sb.expander("Data & policy"):
    source = st.radio("Data source", ["Synthetic test set", "Upload CSV"])
    if source == "Upload CSV":
        up = st.file_uploader("Transactions CSV", type="csv")
        if up is None:
            st.info("Upload a CSV to score it.")
            source = "Synthetic test set"
        else:
            clean, issues = engine.validate(pd.read_csv(up))
            if clean is None:
                st.error("\n".join(issues)); source = "Synthetic test set"
            else:
                data = engine.score_df(MODEL, clean)
    if source == "Synthetic test set":
        data = base_scored()
    sample = base_scored().drop(columns=["is_fraud", "risk_score"]).head(200)
    st.download_button("Sample CSV format", sample.to_csv(index=False), "sample_transactions.csv", "text/csv")
    cap = st.slider("Review capacity (% of payments)", 1, 30, 10)

N = len(data)
k = max(1, int(N * cap / 100))
data = data.copy()
data["band"] = [engine.band_of(i, N, cap) for i in range(N)]
q = data.head(k)
has_labels = "is_fraud" in data.columns
open_cases = store.cases()
uploaded = source == "Upload CSV"
PROVENANCE = ("user-uploaded file, provenance not verified" if uploaded
              else "synthetic, generated by gen_data.py")

st.title(page)
if uploaded:
    st.warning("Uploaded data (provenance not verified). The model was trained on synthetic data and has not been "
               "validated on your data. Scores are predictions, not confirmed fraud. No live bank or provider is connected.")
else:
    st.warning("SIMULATION ONLY. Synthetic data. No real bank or provider is connected. Scores are predictions, not confirmed fraud.")
RANK_NOTE = ("Risk bands are a relative ranking for capacity-based triage, not fixed probabilities: High = top "
             f"{cap}% by score (review queue), Medium = the next {2 * cap}%, Low = the rest. Scores are model scores, not calibrated fraud probabilities.")
READ_ONLY = "Your role is viewer (read-only). Ask an administrator for the analyst role to change cases."

def band_chart(df):
    c = df["band"].value_counts().reset_index(); c.columns = ["band", "count"]
    return alt.Chart(c).mark_arc(innerRadius=55).encode(
        theta="count:Q", color=alt.Color("band:N", scale=BAND_COLORS, legend=alt.Legend(orient="bottom")),
        tooltip=["band:N", "count:Q"])

def case_reasons(r):
    ex = engine.explain(MODEL, r, MEDIANS)
    return "; ".join(f"{e[0]} (+{e[3]:.1f})" for e in ex if e[3] >= 0.5)

# ---------------------------------------------------------------- Overview
if page == "Overview":
    c = st.columns(5)
    c[0].metric("Transactions scored", f"{N:,}")
    c[1].metric("Flagged for review", f"{k:,}")
    c[2].metric("Flagged value", f"Rs {q['amount'].sum():,.0f}")
    if has_labels:
        c[3].metric("Known fraud in flagged", f"{int(q['is_fraud'].sum())} of {int(data['is_fraud'].sum())}")
    else:
        c[3].metric("Known fraud in flagged", "No labels")
    c[4].metric("Open cases", f"{int(open_cases['status'].isin(['Open', 'Under Review']).sum()) if len(open_cases) else 0}")
    st.caption(RANK_NOTE)
    d = data.assign(day=data["transaction_time"].dt.normalize())
    g1, g2, g3 = st.columns(3)
    with g1:
        st.subheader("Risk ranking bands")
        st.altair_chart(band_chart(d), use_container_width=True)
    with g2:
        st.subheader("Volume and flagged by day")
        t = d.groupby("day").agg(Transactions=("band", "size"), Flagged=("band", lambda s: (s == "High").sum())).reset_index().melt("day", var_name="series", value_name="count")
        st.altair_chart(alt.Chart(t).mark_line(point=True).encode(
            x=alt.X("day:T", title="Date"), y=alt.Y("count:Q", title="Count"),
            color=alt.Color("series:N", legend=alt.Legend(orient="bottom"), scale=alt.Scale(range=[BLUE, RED])),
            tooltip=["day:T", "series:N", "count:Q"]), use_container_width=True)
    with g3:
        st.subheader("Flagged amount by method")
        pm = q.groupby("payment_method")["amount"].sum().reset_index()
        st.altair_chart(alt.Chart(pm).mark_bar(color=RED).encode(
            x=alt.X("payment_method:N", title=None), y=alt.Y("amount:Q", title="Rs"),
            tooltip=["payment_method:N", "amount:Q"]), use_container_width=True)
    st.subheader("Highest-risk transactions")
    st.dataframe(q[["transaction_id", "customer_id", "amount", "payment_method", "risk_score", "band"]].head(10),
                 hide_index=True, use_container_width=True)

# ---------------------------------------------------------------- Monitoring
elif page == "Transaction Monitoring":
    for i in issues:
        st.caption(i)
    f1, f2, f3, f4 = st.columns(4)
    s = f1.text_input("Search transaction ID")
    bands = f2.multiselect("Risk band", ["High", "Medium", "Low"], default=["High", "Medium", "Low"])
    methods = f3.multiselect("Payment method", sorted(data["payment_method"].unique()), default=sorted(data["payment_method"].unique()))
    amin = f4.number_input("Minimum amount", 0.0, value=0.0)
    v = data[data["band"].isin(bands) & data["payment_method"].isin(methods) & (data["amount"] >= amin)]
    if s:
        v = v[v["transaction_id"].str.contains(s, case=False, na=False)]
    show = ["transaction_id", "customer_id", "amount", "payment_method", "transaction_time", "risk_score", "band",
            "transactions_last_hour", "failed_attempts", "new_device", "location_change"]
    st.caption(f"{len(v):,} transactions shown. " + RANK_NOTE)
    st.dataframe(v[show], hide_index=True, use_container_width=True)
    st.download_button("Download shown transactions", v[show].to_csv(index=False), "transactions_scored.csv", "text/csv")

# ---------------------------------------------------------------- AI Risk Analysis
elif page == "AI Risk Analysis":
    ids = q["transaction_id"].tolist()
    tid = st.selectbox("Flagged transaction", ids)
    row = data[data["transaction_id"] == tid].iloc[0]
    c = st.columns(4)
    c[0].metric("Risk score", f"{row['risk_score']:.1f} / 100")
    c[1].metric("Relative risk band", row["band"])
    c[2].metric("Amount", f"Rs {row['amount']:,.2f}")
    c[3].metric("Customer", row["customer_id"])
    ex = engine.explain(MODEL, row, MEDIANS)
    up_f = [e for e in ex if e[3] >= 0.5]
    dn_f = [e for e in ex if e[3] <= -0.5]
    l, r = st.columns(2)
    with l:
        st.subheader("Raised the risk")
        if not up_f:
            st.write("No single input raised the score noticeably.")
        for text, f, val, cv in up_f:
            st.write(f"- {text}: value {val:g}, **+{cv:.1f} points**")
    with r:
        st.subheader("Lowered the risk")
        if not dn_f:
            st.write("No single input lowered the score noticeably.")
        for text, f, val, cv in dn_f:
            st.write(f"- {text}: value {val:g}, **{cv:.1f} points**")
    st.caption("Each number is how many score points change when that one input is replaced by its typical (median training) value, "
               "with everything else unchanged. Effects of combined inputs can differ. This is an estimate for this model, not proof of cause.")
    ch = pd.DataFrame({"factor": [e[0] for e in ex], "points": [e[3] for e in ex]})
    st.altair_chart(alt.Chart(ch).mark_bar().encode(
        x=alt.X("points:Q", title="Score points added (+) or removed (-)"),
        y=alt.Y("factor:N", sort="-x", title=None),
        color=alt.condition(alt.datum.points > 0, alt.value(RED), alt.value(GREEN)),
        tooltip=["factor:N", "points:Q"]), use_container_width=True)
    st.info("Recommended action for this relative band: " + ACTION[row["band"]])
    if CAN_WRITE:
        if st.button("Open investigation case"):
            made = store.open_case(row["transaction_id"], row["customer_id"], row["amount"], row["risk_score"],
                                   case_reasons(row), USER)
            st.success("Case opened." if made else "A case already exists for this transaction.")
    else:
        st.caption(READ_ONLY)

# ---------------------------------------------------------------- Investigation Center
elif page == "Investigation Center":
    t1, t2, t3, t4 = st.tabs(["Cases", "Payment verification (simulated)", "Account risk (simulated)", "Bank status (simulated)"])    
    with t1:
        if CAN_WRITE:
            if st.button(f"Open cases for all {k} flagged transactions"):
                rows = [(r["transaction_id"], r["customer_id"], r["amount"], r["risk_score"], case_reasons(r)) for _, r in q.iterrows()]
                st.success(f"{store.open_cases_bulk(rows, USER)} new cases opened.")
        else:
            st.caption(READ_ONLY)
        cs = store.cases()
        if cs.empty:
            st.info("No cases yet. Open one from AI Risk Analysis or use the button above.")
        else:
            m1, m2, m3 = st.columns(3)
            m1.metric("Total cases", len(cs))
            m2.metric("Open / under review", int(cs["status"].isin(["Open", "Under Review"]).sum()))
            m3.metric("Closed", int((~cs["status"].isin(["Open", "Under Review"])).sum()))
            flt = st.multiselect("Status filter", store.STATUSES, default=store.STATUSES)
            st.dataframe(cs[cs["status"].isin(flt)][["case_id", "transaction_id", "customer_id", "amount", "risk_score", "status", "reviewer", "reasons", "created_at"]],
                         hide_index=True, use_container_width=True)
            cid = st.selectbox("Case ID", cs["case_id"].tolist())
            cur = cs[cs["case_id"] == cid].iloc[0]
            st.write(f"Transaction {cur['transaction_id']}, Rs {cur['amount']:,.2f}, score {cur['risk_score']}. Reasons: {cur['reasons'] or 'n/a'}")
            st.dataframe(store.notes(cid), hide_index=True, use_container_width=True)
            if CAN_WRITE:
                ns = st.selectbox("Set status (a human decision)", store.STATUSES, index=store.STATUSES.index(cur["status"]))
                if st.button("Save status"):
                    try:
                        store.set_status(cid, ns, USER); st.success("Status saved."); st.rerun()
                    except ValueError as e:
                        st.error(str(e))
                note = st.text_area("Reviewer note")
                if st.button("Add note"):
                    try:
                        store.add_note(cid, note, USER); st.success("Note added."); st.rerun()
                    except ValueError as e:
                        st.error(str(e))
            st.caption(f"Actions are recorded under your account ({USER}). A model score never becomes a confirmed fraud label on its own.")
    with t2:
        try:
            from src.bank_integration.base import MerchantRecord, PaymentStatus
            from src.bank_integration.simulator import SimulationAdapter, Scenario
            from src.bank_integration.reconciliation import verify_transaction
            ref = st.text_input("Reference ID", "TXN10001")
            rupees = st.number_input("Amount (INR)", min_value=1.0, value=185.0)
            status = st.selectbox("Your recorded status", list(PaymentStatus), format_func=lambda s: s.name)
            scen = st.selectbox("Simulated provider scenario", list(Scenario), format_func=lambda s: s.name)
            if st.button("Verify payment"):
                rec = MerchantRecord(ref, int(round(rupees * 100)), "INR", status)
                ad = SimulationAdapter(); ad.register(rec, scen)
                res = asyncio.run(verify_transaction(ad, rec))
                st.write("State:", res.state.value, "| Severity:", res.severity)
                for f in res.findings:
                    st.write(f"- {f.code}: {f.message}")
                if res.note:
                    st.info(res.note)
                st.caption(f"Provider: {res.provider} | simulation: {res.is_simulation}. Discrepancies are for investigation, not fraud verdicts.")
        except Exception as e:
            st.error(f"Verification module problem: {e}")
    with t3:
        try:
            from src.account_intelligence import AccountSimulationAdapter, AccountScenario
            sc = st.selectbox("Simulated account scenario", list(AccountScenario), format_func=lambda s: s.name)
            if st.button("Get account risk signals"):
                ac = AccountSimulationAdapter(); ac.register("tok_demo", sc)
                sig = asyncio.run(ac.get_risk_signals("tok_demo"))
                st.write("Risk category:", sig.category.value, "| Suspicious attempts (24h):", sig.suspicious_attempts_24h)
                st.caption(f"Source: {sig.source} | simulation: {sig.is_simulation}")
        except Exception as e:
            st.error(f"Account module problem: {e}")

    with t4:
        from app.bank_status import render_panel
        render_panel(q["customer_id"].unique().tolist())

# ---------------------------------------------------------------- Fraud Spike
elif page == "Fraud Spike Detection":
    st.write("Compares each calendar day's share of high-risk payments with a rolling baseline of the previous days that had transactions. "
             "Days with no transactions have no rate and are left out of the baseline (they are not treated as zero).")
    sim = st.checkbox("Simulate an attack burst (demo only, 80 synthetic high-risk payments)")
    cutoff = data["risk_score"].iloc[k - 1]
    d = data
    if sim:
        last = data["transaction_time"].max().normalize() - pd.Timedelta(days=2)
        burst = engine.score_df(MODEL, engine.make_burst(last))
        d = pd.concat([data, burst], ignore_index=True)
        st.warning("Simulated burst added for this page only. It is not part of your data or metrics.")
    t = engine.spike_table(d, cutoff, ss["spike_window"], ss["spike_z"])
    al = t[t["alert"]]
    if al.empty:
        st.success("No fraud spike detected against the rolling baseline.")
    else:
        for _, r in al.iterrows():
            st.error(f"Fraud spike on {r['day'].date()}: {r['rate']*100:.1f}% of payments high-risk vs baseline {r['baseline']*100:.1f}% (z = {r['z']:.1f}).")
        st.markdown("**Suggested response:** check shared devices and IPs, review recent payment failures, escalate to the risk team.")
    long = t.melt("day", value_vars=["rate", "baseline"], var_name="series", value_name="value")
    st.altair_chart(alt.Chart(long).mark_line(point=True).encode(
        x=alt.X("day:T", title="Date"), y=alt.Y("value:Q", title="High-risk share", axis=alt.Axis(format="%")),
        color=alt.Color("series:N", legend=alt.Legend(orient="bottom"), scale=alt.Scale(range=[RED, BLUE])),
        tooltip=["day:T", "series:N", "value:Q"]), use_container_width=True)
    st.dataframe(t.round(3), hide_index=True, use_container_width=True)

# ---------------------------------------------------------------- Gateway Feed
elif page == "Gateway Feed":
    st.info("Events arrive through a signed webhook (HMAC-SHA256 with timestamp check and duplicate protection). "
            "No real payment gateway is connected: use simulate_gateway.py to send simulated signed events, "
            "or point a real gateway's webhook at the receiver once you have an account and permission.")
    with st.expander("How to run the receiver and the simulated gateway"):
        st.code("# Terminal 1 (receiver)\n$env:MS_WEBHOOK_SECRET='choose-a-long-random-secret'\npy ingest.py serve\n\n"
                "# Terminal 2 (simulated gateway)\n$env:MS_WEBHOOK_SECRET='choose-a-long-random-secret'\npy simulate_gateway.py 20 --bad\n\n"
                "# Optional FastAPI receiver instead of Terminal 1\npy -m pip install fastapi uvicorn\npy -m uvicorn gateway_api:app --port 8000", language="powershell")
    ev = store.events(2000)
    if st.button("Refresh"):
        st.rerun()
    if ev.empty:
        st.warning("No events received yet.")
    else:
        ev["status"] = ev["alert"].map({1: "ALERT", 0: "ok"})
        c = st.columns(4)
        c[0].metric("Events received", f"{len(ev):,}")
        c[1].metric("Alerts", f"{int(ev['alert'].sum())}")
        c[2].metric("Alert rate", f"{100 * ev['alert'].mean():.1f}%")
        c[3].metric("Last event", str(ev["received_at"].iloc[0]))
        only = st.checkbox("Alerts only")
        v = ev[ev["alert"] == 1] if only else ev
        st.dataframe(v[["received_at", "event_id", "transaction_id", "customer_id", "amount", "payment_method", "risk_score", "status"]],
                     hide_index=True, use_container_width=True)
        st.caption("ALERT means the score is at or above the review cutoff of the held-out data at 10% capacity. Events carry no fraud labels.")
        if CAN_WRITE and (ev["alert"] == 1).any():
            if st.button("Open cases for gateway alerts"):
                al = ev[ev["alert"] == 1]
                rows = [(r["transaction_id"], r["customer_id"], r["amount"], r["risk_score"], "Gateway alert") for _, r in al.iterrows()]
                st.success(f"{store.open_cases_bulk(rows, USER)} new cases opened.")
        elif not CAN_WRITE:
            st.caption(READ_ONLY)

# ---------------------------------------------------------------- Live Stream Demo
elif page == "Live Stream Demo":
    st.info("In-app synthetic event stream for demonstrating real-time scoring. These are generated events, not payments from a gateway. "
            "For the signed-webhook path, use the Gateway Feed page.")
    ss.setdefault("stream", pd.DataFrame())
    ss.setdefault("stream_t", pd.Timestamp("2026-12-27 09:00:00"))
    ss.setdefault("stream_seed", 1000)
    ss.setdefault("stream_lat", [])
    cutoff = base_scored()["risk_score"].iloc[max(1, int(len(base_scored()) * cap / 100)) - 1]
    size = st.slider("Events per batch", 5, 100, 25)

    def push():
        t0 = time.perf_counter()
        b = engine.stream_batch(size, ss["stream_t"], ss["stream_seed"], len(ss["stream"]))
        b = engine.score_only(MODEL, b)
        ss["stream_lat"].append((time.perf_counter() - t0) * 1000 / size)
        b["status"] = ["ALERT" if x >= cutoff else "ok" for x in b["risk_score"]]
        ss["stream"] = pd.concat([ss["stream"], b], ignore_index=True)
        ss["stream_t"] = ss["stream_t"] + pd.Timedelta(minutes=1)
        ss["stream_seed"] += 1

    b1, b2, b3 = st.columns(3)
    one = b1.button("Generate one batch")
    many = b2.button("Stream 10 batches")
    clear = b3.button("Clear stream")
    if clear:
        ss["stream"] = pd.DataFrame(); ss["stream_lat"] = []
    slot_m, slot_t = st.empty(), st.empty()

    def render():
        s = ss["stream"]
        with slot_m.container():
            c = st.columns(4)
            c[0].metric("Events scored", f"{len(s):,}")
            c[1].metric("Alerts", f"{int((s['status'] == 'ALERT').sum()) if len(s) else 0}")
            c[2].metric("Alert rate", f"{100 * (s['status'] == 'ALERT').mean():.1f}%" if len(s) else "-")
            c[3].metric("Scoring time / event", f"{sum(ss['stream_lat']) / len(ss['stream_lat']):.2f} ms" if ss["stream_lat"] else "-")
        if len(s):
            slot_t.dataframe(s.tail(20).iloc[::-1][["transaction_id", "transaction_time", "customer_id", "amount", "payment_method", "risk_score", "status"]],
                             hide_index=True, use_container_width=True)
    if one:
        push()
    if many:
        for _ in range(10):
            push(); render(); time.sleep(0.4)
    render()
    st.caption(f"ALERT means score >= {cutoff:.1f}, the review-queue cutoff from the held-out data at your current review capacity. "
               "About 8% of generated events deliberately follow a risky pattern. Stream events have no fraud labels, so no accuracy is computed here.")
    s = ss["stream"]
    if CAN_WRITE and len(s) and (s["status"] == "ALERT").any():
        if st.button("Open cases for stream alerts"):
            al = s[s["status"] == "ALERT"]
            rows = [(r["transaction_id"], r["customer_id"], r["amount"], r["risk_score"], case_reasons(r)) for _, r in al.iterrows()]
            st.success(f"{store.open_cases_bulk(rows, USER)} new cases opened.")

# ---------------------------------------------------------------- Model Performance
elif page == "Model Performance":
    st.caption("All results below use the held-out synthetic test set, whatever data source is selected.")
    st.subheader("1. Model selection (cross-validation inside the training period)")
    st.dataframe(B["validation"].round(3), use_container_width=True)
    st.write(f"Deployed model: **{B['name']}**. {B['note']} Selection used expanding-window folds over the training period "
             f"({B['fraud_in_train']} fraud cases in training); the test set was not used. Few fraud cases make any choice noisy: "
             "regenerate more data with 'py gen_data.py 20000' for steadier estimates.")
    st.subheader("2. Model performance at a probability threshold")
    thr = st.slider("Probability threshold", 0.05, 0.95, 0.5, 0.05)
    r, ntr, nte, nfr = cached_eval(thr)
    st.caption(f"Chronological split: trained on the earlier {ntr:,} transactions, tested once on the later {nte:,} ({nfr} fraud). "
               "Both models are shown for transparency; selection was made without using this test set.")
    st.dataframe(r.round(3), use_container_width=True)
    pc, base_rate = cached_pr()
    if len(pc):
        st.altair_chart(alt.Chart(pc).mark_line().encode(
            x=alt.X("recall:Q"), y=alt.Y("precision:Q"),
            color=alt.Color("model:N", legend=alt.Legend(orient="bottom")), tooltip=["model:N", "recall:Q", "precision:Q"]),
            use_container_width=True)
        st.caption(f"A random guess sits at precision {base_rate:.3f}.")
    st.subheader(f"3. Merchant policy at review capacity ({cap}% of payments)")
    te = base_scored()
    kk = max(1, int(len(te) * cap / 100)); top = te.head(kk); rest = te.iloc[kk:]
    tp, fp = int(top["is_fraud"].sum()), int((top["is_fraud"] == 0).sum())
    fn, tn = int(rest["is_fraud"].sum()), int((rest["is_fraud"] == 0).sum())
    c = st.columns(4)
    c[0].metric("Fraud caught", f"{tp} of {tp + fn}")
    c[1].metric("Precision of flags", f"{100 * tp / kk:.1f}%")
    c[2].metric("Fraud value caught", f"Rs {top.loc[top.is_fraud == 1, 'amount'].sum():,.0f}")
    c[3].metric("Fraud value missed", f"Rs {rest.loc[rest.is_fraud == 1, 'amount'].sum():,.0f}")
    c = st.columns(3)
    c[0].metric("Legitimate payments flagged", f"{fp:,}")
    c[1].metric("Legitimate value flagged", f"Rs {top.loc[top.is_fraud == 0, 'amount'].sum():,.0f}",
                help="Value of legitimate payments sent for extra checks. Not necessarily a loss.")
    c[2].metric("Estimated review cost", f"Rs {ss['review_cost'] * kk:,.0f}", help="Assumed cost per case, set in Settings. Actual intervention costs are not measured.")
    st.dataframe(pd.DataFrame([["Fraud", tp, fn], ["Legitimate", fp, tn]], columns=["Actual", "Flagged", "Not flagged"]), hide_index=True)
    st.caption("The probability-threshold view (section 2) and the review-capacity view (section 3) are two different operating policies.")

# ---------------------------------------------------------------- Reports
elif page == "Reports":
    cs = store.cases()
    summary = {"transactions_analyzed": N, "flagged_for_review": k, "review_capacity_pct": cap,
               "flagged_value_rs": round(float(q["amount"].sum()), 2),
               "data_source": source, "data_provenance": PROVENANCE, "deployed_model": B["name"],
               "cases_total": int(len(cs)),
               "cases_by_status": cs["status"].value_counts().to_dict() if len(cs) else {}}
    if has_labels:
        rest = data.iloc[k:]
        summary["known_fraud_in_flagged"] = int(q["is_fraud"].sum())
        summary["known_fraud_total"] = int(data["is_fraud"].sum())
        summary["fraud_value_caught_rs"] = round(float(q.loc[q.is_fraud == 1, "amount"].sum()), 2)
        summary["fraud_value_missed_rs"] = round(float(rest.loc[rest.is_fraud == 1, "amount"].sum()), 2)
        summary["legit_value_flagged_rs"] = round(float(q.loc[q.is_fraud == 0, "amount"].sum()), 2)
    summary["estimated_review_cost_rs"] = ss["review_cost"] * k
    st.subheader("Merchant risk summary")
    st.dataframe(pd.DataFrame({"item": list(summary.keys()), "value": [str(v) for v in summary.values()]}),
                 hide_index=True, use_container_width=True)
    st.download_button("Download summary (JSON)", json.dumps(summary, indent=2), "risk_summary.json", "application/json")
    st.download_button("Download flagged transactions (CSV)", q.to_csv(index=False), "flagged_transactions.csv", "text/csv")
    if len(cs):
        st.download_button("Download cases (CSV)", cs.to_csv(index=False), "cases.csv", "text/csv")

# ---------------------------------------------------------------- About & Architecture
elif page == "About & Architecture":
    from app.about_architecture import render_about
    render_about(engine, store, B, base_scored, USER, CAN_WRITE, cap, ACTION, PAGES)


# ---------------------------------------------------------------- Settings
else:
    st.subheader("Policy settings")

# ---------------------------------------------------------------- Settings

    if not IS_ADMIN:
        st.caption("Only administrators can change settings or manage users.")
    ss["review_cost"] = st.number_input("Review cost per flagged payment (Rs)", 0, 100000, int(ss["review_cost"]), disabled=not IS_ADMIN)
    ss["spike_z"] = st.slider("Spike alert sensitivity (z-score)", 1.0, 6.0, float(ss["spike_z"]), 0.5, disabled=not IS_ADMIN)
    ss["spike_window"] = st.slider("Spike baseline window (calendar days)", 3, 14, int(ss["spike_window"]), disabled=not IS_ADMIN)
    st.caption("Review capacity is set in the sidebar. These settings change the operating policy, not the measured test-set metrics. "
               "Settings last for this browser session.")
    if IS_ADMIN:
        st.subheader("Users")
        st.dataframe(auth.list_users(), hide_index=True, use_container_width=True)
        nu = st.text_input("New username")
        npw = st.text_input("Temporary password (8+ characters)", type="password")
        nr = st.selectbox("Role", auth.ROLES, index=1)
        if st.button("Create user"):
            try:
                auth.create_user(nu, npw, nr, actor=USER); st.success("User created."); st.rerun()
            except ValueError as e:
                st.error(str(e))
        st.subheader("Audit log")
        al = store.audit_log()
        st.dataframe(al if len(al) else pd.DataFrame({"info": ["No actions recorded yet."]}), hide_index=True, use_container_width=True)
