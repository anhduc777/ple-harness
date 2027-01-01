# PLE Writeup draft — custom-openai harness (DRAFT v1, 1/1/2027)

**Commit SHA:** 4104f1232109677fd3dc12d8703ced6c52b08a9d
**Repo:** https://github.com/anhduc777/ple-harness
**Target Stage-2 model:** `google-cloud/gemini-3.8-flash` (committed in submission.yaml)
**Local dev model + judge (documented per Minimum Requirements #3):**
- Harness model: `nvidia/nemotron-3-ultra-550b-a55b:free` via OpenRouter (personal key, local runs only)
- Judge: same free OpenRouter model (JUDGE_MODEL) — NOT the leaderboard's Claude Opus 5.5; organizers re-score artifacts with the official judge.

## Checklist Stage 1 (Required)
- [ ] Writeup <= 2000 words, 5 rubric criteria, Media Gallery cover + 3 figures:
      (1) architecture diagram, (2) score-vs-cost plot, (3) dev failure breakdown (29 tasks)
- [ ] GitHub repo URL under Project Links + 40-char commit SHA at top
- [ ] Repo root: submission.yaml (google-cloud/*), serve.py, LICENSE (Apache-2.0), unpacked artifacts/
- [ ] kit check / kit artifacts evidence
- [ ] State judge model used for dev scores

## Real numbers we have (from GH Actions runs 52994813845 + 53066884928)
- kit check (with google-cloud/gemini-3.8-flash yaml): submission.yaml PASS, egress none
- Dev set attempted: 4/29 tasks (runs limited to --tasks 3-4 to fit free-tier quotas)
  - data-hall-mep-routing: ran 955 s, score 0.000, artifacts exported (1 task usable)
  - fire-test-validation-memo, data-hall-mep-routing-offset, eor-review-corrections:
    "not started: harness exited before its model produced any output" — free-model rate
    limit (3 attempts each, all failed) => count 0 as on leaderboard
- Failure breakdown on the 1 measured task (final_message.md): agent self-reported
  4 compliance issues it could not finish fixing in budget: (1) CHW pipe elevation in PDU
  1800 mm zone, (2) tray/busway separation < 300 mm at PDU drops, (3) length accounting
  read 0 m (property-set reading bug), (4) supports not created.
- Cost: 955 s task wall-clock; ~118 k prompt tokens for 100-question telco-style workloads n/a here.

## Rubric mapping (draft)
1. Insight & Failure Analysis (25): free-tier rate limits as a REAL failure mode of
   agent-harness dev pipelines (not-started cascades); self-reported-but-unfixed compliance
   list at wrap-up => add self-check loop BEFORE final message (planned knob, documented as
   "what we would change").
2. Engineering Reasoning (25): data-hall-mep-routing trajectory vs licensed-engineer workflow:
   agent read callouts but skipped elevation cross-checks; property-set reading (length
   accounting) is the domain skill it lacked.
3. Cross-Model Generalizability (15): 3 model families queued (nemotron ultra 550B free,
   GLM-5.3 free, Gemma-4-26b free) — table pending runs 53067xxx completion.
4. Efficiency & Scaling (20): score-vs-cost with n=1 measured point + 3 not-started points;
   honest plateau discussion: budget exhaustion before verification loop.
5. Clarity & Visuals (15): headline first.

## Figures TODO
- fig1_architecture.png: serve.py loop (tools, compaction, deadline mgmt) -> taskbridge
- fig2_score_vs_cost.png: 4 dev tasks, score vs wall-clock (0.000 @955s, n/s @234s x3)
- fig3_failure_breakdown.png: 29 dev tasks bar: 1 measured 0.0, 3 not-started (rate-limit), 25 unattempted
