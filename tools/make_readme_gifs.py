"""Builds two animated GIFs for the README from the real repo.
Run from the repo root:  py tools/make_readme_gifs.py
Output: docs/images/architecture.png, workflow.gif, code_architecture.gif
Needs: pip install matplotlib pillow
"""
import ast, io, os, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Circle, FancyArrowPatch
from PIL import Image

BG, FG, DIM = "#0b1120", "#e5e7eb", "#475569"
OUT = os.path.join("docs", "images")
os.makedirs(OUT, exist_ok=True)

def fig_to_img(fig):
    buf = io.BytesIO()
    fig.savefig(buf, format="png", facecolor=BG, dpi=80)
    buf.seek(0)
    return Image.open(buf).convert("P", palette=Image.ADAPTIVE)

def save_gif(frames, name, ms):
    path = os.path.join(OUT, name)
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=ms, loop=0, optimize=True)
    print("wrote", path, f"{os.path.getsize(path)//1024} KB")

# ---------------------------------------------------------------- workflow
STAGES = [
    ("Transaction\nSource", "#3b82f6", "CSV history, uploaded CSV or simulated gateway events enter here."),
    ("Data\nValidation", "#22c55e", "Checks required columns, missing values, duplicates and invalid amounts."),
    ("ML Prediction\nEngine", "#ef4444", "Features go into the Logistic Regression scorer."),
    ("Risk\nScoring", "#ef4444", "Model output becomes a 0-100 risk score and every payment is ranked."),
    ("Risk\nPrioritisation", "#ef4444", "Review capacity splits the ranking into High, Medium and Low bands."),
    ("Investigation\n& Alerts", "#ef4444", "Analysts open cases, add notes and set status. Every action is audited."),
    ("Merchant\nDashboard", "#3b82f6", "Overview, reports and spike alerts for the merchant."),
]

def workflow_gif():
    xs = [0.07 + i * 0.143 for i in range(7)]
    ys = [0.62 if i % 2 == 0 else 0.42 for i in range(7)]
    frames, steps = [], 16
    for s in range(7):
        for k in range(steps):
            fig = plt.figure(figsize=(12, 5.6)); fig.patch.set_facecolor(BG)
            ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
            ax.text(0.03, 0.93, "MerchantShield AI: how a transaction moves", color=FG, fontsize=18, weight="bold", va="top")
            ax.text(0.03, 0.86, "Simulation only. Synthetic data. Scores are predictions, not confirmed fraud.", color="#a3a3a3", fontsize=10, va="top")
            for i in range(6):
                ax.add_patch(FancyArrowPatch((xs[i], ys[i]), (xs[i+1], ys[i+1]), arrowstyle="-|>", mutation_scale=16,
                             color=DIM if i >= s else "#60a5fa", lw=2, shrinkA=26, shrinkB=26))
            for i, (lab, col, _) in enumerate(STAGES):
                active = i == s
                ax.add_patch(Circle((xs[i], ys[i]), 0.036 if not active else 0.042, fc="#111a2e", ec=col if i <= s else DIM, lw=3 if active else 2))
                ax.text(xs[i], ys[i], str(i + 1), color=FG, ha="center", va="center", fontsize=14, weight="bold")
                ax.text(xs[i], ys[i] - 0.10, lab, color=FG if i <= s else "#94a3b8", ha="center", va="top", fontsize=9)
            if s < 6:
                t = k / (steps - 1)
                t = t * t * (3 - 2 * t)
                px = xs[s] + (xs[s+1] - xs[s]) * t; py = ys[s] + (ys[s+1] - ys[s]) * t
            else:
                px, py = xs[6], ys[6]
            ax.add_patch(Circle((px, py), 0.011, fc="#facc15", ec="none", zorder=5))
            ax.add_patch(plt.Rectangle((0.03, 0.04), 0.94, 0.16, fc="#111a2e", ec=DIM))
            ax.text(0.045, 0.165, f"Stage {s+1}: " + STAGES[s][0].replace("\n", " "), color="#93c5fd", fontsize=12, weight="bold", va="top")
            ax.text(0.045, 0.115, STAGES[s][2], color=FG, fontsize=11, va="top")
            frames.append(fig_to_img(fig)); plt.close(fig)
            if k == steps - 1:
                frames.extend([frames[-1]] * 6)
    save_gif(frames, "workflow.gif", 100)

# ---------------------------------------------------------- code architecture
SKIP = {".venv", "venv", "__pycache__", ".git", "tests", "node_modules", "docs", "evaluation", "tools", "scripts"}
CATS = ["UI", "ML", "Data", "Storage", "Integration", "Other"]
COLORS = {"UI": "#3b82f6", "ML": "#ef4444", "Data": "#22c55e", "Storage": "#a78bfa", "Integration": "#f59e0b", "Other": "#94a3b8"}

def category(rel):
    n = os.path.basename(rel).lower()
    if rel.replace("\\", "/").startswith("app/") or n in ("app.py",): return "UI"
    if any(w in n for w in ("model", "train", "scoring", "engine", "explan", "risk")) or "risk_engine" in rel: return "ML"
    if any(w in n for w in ("gen_data", "data", "load")): return "Data"
    if any(w in n for w in ("store", "db", "sqlite")): return "Storage"
    if any(w in n for w in ("ingest", "gateway", "simulat", "bank", "reconcil", "api", "base")) or "bank_integration" in rel: return "Integration"
    return "Other"

def scan():
    files = {}
    for root, dirs, fs in os.walk("."):
        dirs[:] = [d for d in dirs if d not in SKIP and not d.startswith(".")]
        for f in fs:
            if f.endswith(".py") and f != "__init__.py":
                rel = os.path.relpath(os.path.join(root, f), ".")
                files[rel] = os.path.splitext(f)[0]
    by_mod = {}
    for rel, mod in files.items():
        by_mod.setdefault(mod, []).append(rel)
    edges = set()
    for rel in files:
        try:
            tree = ast.parse(open(rel, encoding="utf-8").read())
        except Exception:
            continue
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name.split(".")[-1] for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                if node.module: names.append(node.module.split(".")[-1])
                names += [a.name for a in node.names]
            for n in names:
                for tgt in by_mod.get(n, []):
                    if tgt != rel: edges.add((rel, tgt))
    return list(files), sorted(edges)

def architecture_gif():
    files, edges = scan()
    if not files:
        sys.exit("No .py files found. Run from the repo root.")
    cols = {c: sorted(f for f in files if category(f) == c) for c in CATS}
    cols = {c: v for c, v in cols.items() if v}
    cx = {c: 0.1 + i * (0.8 / max(1, len(cols) - 1)) for i, c in enumerate(cols)}
    pos = {}
    for c, v in cols.items():
        for j, f in enumerate(v):
            pos[f] = (cx[c], 0.78 - (j + 0.5) * (0.62 / len(v)) if len(v) > 1 else 0.47)
    deg = lambda f: sum(1 for e in edges if f in e)
    order = [f for f in sorted(files, key=lambda f: (-deg(f), f)) if deg(f) > 0] or files
    N = 7
    frames = []
    for i, a in enumerate(order):
        b = order[(i + 1) % len(order)]
        for k in range(N + 3):
            t = min(k, N) / N
            t = t * t * (3 - 2 * t)
            wa, wb = 1 - t, t
            if k >= N: wa, wb = 0, 1
            wa, wb = (wa, wb) if k < N + 3 else (0, 1)
            fig = plt.figure(figsize=(10, 4.8)); fig.patch.set_facecolor(BG)
            ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
            ax.text(0.03, 0.95, "MerchantShield AI: code architecture", color=FG, fontsize=15, weight="bold", va="top")
            ax.text(0.03, 0.885, "Built by scanning the real project files. Arrow = imports.", color="#a3a3a3", fontsize=9, va="top")
            for c, x in cx.items():
                ax.text(x, 0.82, c, color=COLORS[c], ha="center", fontsize=10, weight="bold")
            w = lambda f: wa * (f == a) + wb * (f == b)
            for p, q in edges:
                h = max(wa * (a in (p, q)), wb * (b in (p, q)))
                col = (0.98 * h + 0.12 * (1 - h), 0.80 * h + 0.16 * (1 - h), 0.08 * h + 0.23 * (1 - h))
                ax.add_patch(FancyArrowPatch(pos[p], pos[q], arrowstyle="-|>", mutation_scale=9,
                             connectionstyle="arc3,rad=0.12", color=col, lw=0.8 + 1.4 * h, shrinkA=7, shrinkB=7, zorder=2 + h))
            for f, (x, y) in pos.items():
                near = max(wa * any(f in e and a in e for e in edges), wb * any(f in e and b in e for e in edges), w(f))
                ax.add_patch(Circle((x, y), 0.013 + 0.008 * w(f), fc=COLORS[category(f)], ec="white", lw=2 * w(f),
                             zorder=4, alpha=0.5 + 0.5 * near))
                ax.text(x, y - 0.032, os.path.basename(f), color=FG if near > 0.5 else "#94a3b8", ha="center", va="top", fontsize=7, zorder=5)
            cap = a if t < 0.5 else b
            out = [os.path.basename(y) for x, y in edges if x == cap]
            inc = [os.path.basename(x) for x, y in edges if y == cap]
            ax.add_patch(plt.Rectangle((0.03, 0.02), 0.94, 0.11, fc="#111a2e", ec=DIM))
            ax.text(0.045, 0.115, cap.replace("\\", "/"), color="#93c5fd", fontsize=10, weight="bold", va="top")
            ax.text(0.045, 0.068, "imports: " + (", ".join(out) or "none") + "  |  used by: " + (", ".join(inc) or "none"), color=FG, fontsize=8, va="top")
            frames.append(fig_to_img(fig)); plt.close(fig)
    save_gif(frames, "code_architecture.gif", 70)

# ------------------------------------------------------- reference-stack diagram
def stack_png():
    from matplotlib.patches import FancyBboxPatch
    blocks = [
        ("Transaction sources", "#3b82f6", ["Historical CSV", "Uploaded CSV", "Simulated gateway", "Signed webhook"]),
        ("Validation", "#22c55e", ["Required columns", "Missing values", "Duplicates", "Invalid amounts", "Duplicate events"]),
        ("Model", "#ef4444", ["Feature processing", "Logistic Regression", "Random Forest (compare)", "Chronological split", "Saved in models/"]),
        ("Scoring and priority", "#f97316", ["0-100 risk score", "Ranking", "Review capacity", "High / Medium / Low", "Per-payment explanation"]),
        ("Investigation", "#a78bfa", ["Cases and notes", "Status updates", "Bank status (simulated)", "Fraud spike alerts", "Audit log"]),
        ("Interface", "#14b8a6", ["Streamlit dashboard", "Overview, Reports", "Live stream demo", "Gateway feed", "About & Architecture"]),
    ]
    fig = plt.figure(figsize=(14, 7.2)); fig.patch.set_facecolor(BG)
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    ax.text(0.03, 0.95, "MerchantShield AI: reference architecture", color=FG, fontsize=20, weight="bold", va="top")
    ax.text(0.03, 0.895, "How a payment flows from source to reviewer. Simulation only, synthetic data.", color="#a3a3a3", fontsize=11, va="top")
    for i, (title, col, items) in enumerate(blocks):
        x = 0.03 + i * 0.1625; wd = 0.1375
        ax.add_patch(FancyBboxPatch((x, 0.27), wd, 0.56, boxstyle="round,pad=0.004,rounding_size=0.01", fc="#0f172a", ec=col, lw=1.5))
        ax.add_patch(FancyBboxPatch((x, 0.76), wd, 0.07, boxstyle="round,pad=0.004,rounding_size=0.01", fc=col, ec="none"))
        ax.text(x + wd / 2, 0.795, title, color="white", ha="center", va="center", fontsize=10.5, weight="bold")
        for j, it in enumerate(items):
            y = 0.68 - j * 0.085
            ax.add_patch(FancyBboxPatch((x + 0.008, y), wd - 0.016, 0.065, boxstyle="round,pad=0.002,rounding_size=0.008", fc="#1e293b", ec="none"))
            ax.text(x + wd / 2, y + 0.0325, it, color=FG, ha="center", va="center", fontsize=8.5)
        if i < 5:
            ax.add_patch(FancyArrowPatch((x + wd + 0.003, 0.55), (x + 0.1625 - 0.003, 0.55), arrowstyle="-|>", mutation_scale=16, color="#94a3b8", lw=2))
    notes = [
        ("Auth and roles", "Viewer, Analyst, Admin. PBKDF2 hashing, lockout after 5 failures."),
        ("Storage", "SQLite: cases, users and audit log. Model in models/."),
        ("Safety", "Scores rank payments for review. They are not confirmed fraud."),
    ]
    for i, (h, t) in enumerate(notes):
        x = 0.03 + i * 0.3233
        ax.add_patch(FancyBboxPatch((x, 0.05), 0.3, 0.14, boxstyle="round,pad=0.004,rounding_size=0.01", fc="#0f172a", ec="#475569", lw=1))
        ax.text(x + 0.012, 0.165, h, color="#93c5fd", fontsize=11, weight="bold", va="top")
        ax.text(x + 0.012, 0.125, t, color=FG, fontsize=9, va="top", wrap=True)
    p = os.path.join(OUT, "architecture.png")
    fig.savefig(p, facecolor=BG, dpi=110); plt.close(fig)
    print("wrote", p)

if __name__ == "__main__":
    stack_png()
    workflow_gif()
    architecture_gif()
