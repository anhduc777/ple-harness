# -*- coding: utf-8 -*-
"""Build 3 PLE figures tu du lieu that (GH runs 52994813845, 53066884928,
53067232493, 53067230257): (1) architecture, (2) score-vs-cost, (3) failure
breakdown 29 dev tasks. Xuat PNG vao D:/NetMind/ple_entry/figures/."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import os

OUT = r"D:/NetMind/ple_entry/figures"
os.makedirs(OUT, exist_ok=True)

# ---------------- FIG 1: architecture ----------------
fig, ax = plt.subplots(figsize=(11, 6.5))
ax.set_xlim(0, 11); ax.set_ylim(0, 7); ax.axis("off")

def box(x, y, w, h, label, fc, fontsize=9):
    ax.add_patch(mpatches.FancyBboxPatch((x, y), w, h,
                 boxstyle="round,pad=0.12", fc=fc, ec="#333", lw=1.2))
    ax.text(x + w/2, y + h/2, label, ha="center", va="center", fontsize=fontsize, wrap=True)

# Agent loop
box(0.3, 5.4, 3.1, 1.0, "PLE task container\n(project folder + tools)", "#e8f0fe")
box(4.0, 5.4, 3.2, 1.0, "serve.py agent loop\nstreamed LLM calls + retries", "#d2e3fc")
box(7.8, 5.4, 2.9, 1.0, "Model endpoint\ngemini-3.8-flash (Stage 2)\nnemotron-3-ultra (local dev)", "#fce8e6", 8.5)

# Tools
box(0.3, 3.6, 3.1, 1.2, "Core tools\nbash / read_file / write_file\nedit_file (+ MCP catalogs)", "#e6f4ea")
box(4.0, 3.6, 3.2, 1.2, "Context management\nCOMPACT_AT_TOKENS=90000\nhead/tail truncation + notes", "#fef7e0")
box(7.8, 3.6, 2.9, 1.2, "Deadline manager\nwrap-up 3' before limit\ncap bash < wrap-up", "#f3e8fd")

# Deliverables
box(0.3, 1.6, 3.1, 1.2, "Deliverables\nsolution.py / .ifc / docx\nwritten early, improved", "#e0f2f1")
box(4.0, 1.6, 3.2, 1.2, "Graders\npaper_score (0.4p + 0.6G O')\nrubric judge (Claude Opus 5.5\non leaderboard)", "#f8bbd0", 8.5)
box(7.8, 1.6, 2.9, 1.2, "artifacts/ export\nfinal_message + files/\ncommitted in entry repo", "#eceff1")

for (x1, y1, x2, y2) in [(3.5, 5.9, 3.9, 5.9), (7.3, 5.9, 7.7, 5.9),
                          (1.85, 5.3, 1.85, 4.9), (5.6, 5.3, 5.6, 4.9),
                          (9.25, 5.3, 9.25, 4.9),
                          (1.85, 3.5, 1.85, 2.9), (5.6, 3.5, 5.6, 2.9),
                          (9.25, 3.5, 9.25, 2.9)]:
    ax.annotate("", xy=(x2, y2), xytext=(x1, y1),
                arrowprops=dict(arrowstyle="->", lw=1.4, color="#555"))

ax.text(5.5, 0.7, "custom-openai harness (serve.py + taskbridge.py) — commit bc0b678",
        ha="center", fontsize=10, style="italic")
ax.set_title("Fig 1. Architecture: agent loop, tools, context & deadline management", fontsize=12)
fig.savefig(os.path.join(OUT, "fig1_architecture.png"), dpi=150, bbox_inches="tight")
plt.close(fig)

# ---------------- FIG 2: score vs cost ----------------
fig, ax = plt.subplots(figsize=(8, 5.5))
# (wall-clock s, score, label, status)
pts = [(955, 0.0, "run5 31/12\nnemotron-ultra (free)", "measured"),
       (436, 0.0, "run GLM-judge 1/1\ncrash (exit)", "crash"),
       (479, 0.0, "run Gemma-judge 1/1\ncrash (exit)", "crash"),
       (234, 0.0, "not-started x4\n(free-tier 429 cascade)", "notstarted")]
colors = {"measured": "#1a73e8", "crash": "#d93025", "notstarted": "#f9ab00"}
for x, y, lab, kind in pts:
    ax.scatter([x], [y], s=140, c=colors[kind], zorder=3)
    ax.annotate(lab, (x, y), textcoords="offset points", xytext=(8, 8), fontsize=8)
ax.set_xlabel("Task wall-clock (s) — compute proxy per dev task")
ax.set_ylabel("Dev score")
ax.set_title("Fig 2. Score vs compute on PLE dev tasks (free-tier runs, 1/1/2027)")
ax.set_ylim(-0.05, 1.0); ax.set_xlim(0, 1100)
ax.grid(alpha=0.3)
ax.axhline(0.138, color="green", ls="--", lw=1)
ax.text(20, 0.15, "Stage-2 prize-eligibility mean = 0.138", color="green", fontsize=8)
handles = [mpatches.Patch(color=c, label=k) for k, c in colors.items()]
ax.legend(handles=handles, fontsize=8, loc="upper right")
fig.savefig(os.path.join(OUT, "fig2_score_vs_cost.png"), dpi=150, bbox_inches="tight")
plt.close(fig)

# ---------------- FIG 3: failure breakdown ----------------
fig, ax = plt.subplots(figsize=(9, 5))
cats = ["Measured\n(score 0.000,\nartifacts exported)", "Not started\n(harness died before\nfirst model output)",
        "Crashed mid-task\n(NonZeroAgentExit\nCodeError)", "Unattempted\n(budget: --tasks 3-4\nfree quotas)"]
vals = [1, 4, 2, 22]
cols = ["#1a73e8", "#f9ab00", "#d93025", "#9aa0a6"]
bars = ax.bar(cats, vals, color=cols)
for b, v in zip(bars, vals):
    ax.text(b.get_x() + b.get_width()/2, v + 0.3, str(v), ha="center", fontsize=11)
ax.set_ylabel("# of 29 dev tasks")
ax.set_title("Fig 3. Dev-set failure breakdown — 29 tasks (runs 31/12–1/1)")
ax.set_ylim(0, 26)
ax.text(0.02, 0.93, "Root causes: free-tier rate limits (429 cascade); agent self-reported\n"
        "4 compliance issues it could not fix in budget (elevation clash, tray\n"
        "separation <300mm, 0m length accounting, missing supports).",
        transform=ax.transAxes, fontsize=8, va="top",
        bbox=dict(fc="#fff8e1", alpha=0.9))
fig.savefig(os.path.join(OUT, "fig3_failure_breakdown.png"), dpi=150, bbox_inches="tight")
plt.close(fig)
print("figures OK:", os.listdir(OUT))
