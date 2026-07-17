---
name: greenlight-local
description: Greenlight a branch locally before the PR exists — parallel review (code-review skill + .github/workflows/claude.yml prompt), triage, fix, iterate until zero new findings.
argument-hint: "[optional: base branch, defaults to main/master]"
---

# Greenlight Local

Drive a branch to "ready to PR" — review locally with two parallel reviewers,
triage findings, fix the worth-fixing ones, re-review, repeat until a round
returns no new findings.

**You are the decision-maker, not the reviewer.** Sub-agents review. You
evaluate their findings, decide what's worth fixing, fix it well, and iterate
until clean. No PR exists yet — nothing gets posted to GitHub.

This skill is the local-loop analogue of [`greenlight-pr`](../greenlight-pr/SKILL.md):
same review-triage-fix-iterate shape, no CI checks, no PR comments, no
external bots — just two local reviewers and you.

## What runs each round

Two sub-agents in parallel:

- **Reviewer A** — invokes the `/code-review` skill in branch mode
  (no PR number), captures its findings, returns them as JSON.
  **Must not post anything** to any PR or GitHub remote.
- **Reviewer B** — runs the review prompt extracted from
  `.github/workflows/claude.yml` (the project's Claude GitHub Action),
  against the local branch diff. **Must not post anything.**

Findings from both reviewers are deduped, triaged, and the worth-fixing ones
are applied to the working tree. Then another round runs against the
cumulative diff. Loop ends when a round produces zero new findings.

Full prompts: [`references/reviewer-prompts.md`](references/reviewer-prompts.md).
Full triage process: [`references/triage-process.md`](references/triage-process.md).

## Setup (once per run)

```bash
# Detect default branch (origin/HEAD → main → master). Use $ARGUMENTS if the
# user passed an explicit base branch.
DEFAULT_BRANCH=$(gh repo view --json defaultBranchRef -q .defaultBranchRef.name 2>/dev/null)
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's|^refs/remotes/origin/||')
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=main

# CRITICAL: fetch the remote ref so we diff against current upstream tip,
# not a stale local copy. A local `main` that lags origin produces a
# merge-base from before unrelated PRs landed → reviewers see massive diff
# full of changes that are not on this branch.
git fetch --quiet origin "$DEFAULT_BRANCH" 2>/dev/null || true

if git rev-parse --verify --quiet "origin/$DEFAULT_BRANCH" >/dev/null; then
  BASE_REF="origin/$DEFAULT_BRANCH"
else
  BASE_REF="$DEFAULT_BRANCH"
fi
BASE=$(git merge-base HEAD "$BASE_REF")

# Sanity check before launching reviewers. If the changed-file list looks
# wrong (files you didn't touch, hundreds of files for a small change),
# abort — the merge-base is stale or the branch was forked from a stale
# main. Fix scope first; reviewing the wrong diff burns sub-agent budget.
git diff --stat "$BASE...HEAD"

# Extract the project's claude.yml prompt
EXTRACTED_PROMPT=$(python3 ~/.claude/skills/greenlight-local/scripts/extract-claude-prompt.py)
# If the script exits non-zero, fall back to "no project-specific prompt" —
# Reviewer B uses a generic "review this diff thoroughly" prompt instead.

# State file
STATE=/tmp/greenlight-local-$(basename "$(git rev-parse --show-toplevel)")-$(git rev-parse --abbrev-ref HEAD | tr / _).json
[ ! -f "$STATE" ] && echo '{"round":0,"processed":[]}' > "$STATE"
```

The state file tracks processed-finding fingerprints across rounds so the
same issue isn't re-triaged after you decide to disagree or defer.

## Main Loop

```
round = state.round
loop:
  round += 1

  # ── Phase 1: parallel review ──────────────────────────────────────
  spawn (Reviewer A, Reviewer B) in one Agent-tool message:
    - Reviewer A: /code-review skill, report-only JSON
    - Reviewer B: extracted claude.yml prompt, local, JSON
  collect both JSON outputs

  findings = dedupe_by_fingerprint(reviewerA.findings + reviewerB.findings)
  findings = [f for f in findings if f.fingerprint not in state.processed]

  if findings is empty:
    print "Greenlight-local — Round {round}: zero new findings. Done."
    break  # STOP CONDITION (per user preference)

  # ── Phase 2: triage ───────────────────────────────────────────────
  # references/triage-process.md
  triage_report, questions = evaluate_and_synthesize(findings)
  if questions:
    ask user (one batched AskUserQuestion call)
    apply answers → append resolved items to triage_report

  # ── Phase 3: act ──────────────────────────────────────────────────
  apply FIX items to working tree (no commit between rounds)
  print round summary (Fixed / Disagreed / Deferred / MEDIUM asks resolved)
  state.processed += fingerprints of every item in triage_report
  state.round = round
  persist state

  # ── Phase 4: loop ────────────────────────────────────────────────
  # next round reviews the cumulative diff
  continue
```

## When the loop ends

```
Final report to user:
  - rounds executed
  - total findings: fixed / disagreed / deferred
  - cumulative diff stats: git diff --stat $BASE
  - suggested next step:
      "Working tree has N modified files. Commit + open PR? (y/n)"
```

Do **not** commit or push automatically. The loop's job is to make the branch
PR-ready; the user owns the commit + PR.

## Guardrails

- **Local only.** No `gh pr comment`, no `gh api .../comments`. The whole
  point is to find issues before a PR exists.
- **Two reviewers, parallel.** Always spawn them in a single Agent-tool
  message. Sequential is slower and gives no benefit.
- **Dedupe across reviewers.** When both flag the same `path:line:title`,
  promote severity one notch and triage once, not twice.
- **HIGH-confidence FIXes auto-apply.** MEDIUM-confidence FIXes and any
  conflicts are batched into one `AskUserQuestion` call per round.
- **Quality-check before applying.** A HIGH-confidence FIX that fails
  `quality_check` (see triage-process.md) flips to DISAGREE — don't ship
  band-aids just because the reviewer was confident.
- **Stop on zero.** A round with zero new findings ends the loop. Do not
  invent reasons to keep going.
- **No commits between rounds.** The cumulative working-tree diff is the
  input to the next review. Commit once at the end if the user wants.
- **Fallback if claude.yml is missing.** If the extractor returns non-zero,
  log it and run Reviewer B with a generic "thorough review of this diff"
  prompt. Don't abort the loop.
- **Respect "ship it".** If the user says "stop" or "ship it" mid-loop,
  stop immediately and report state.

## References

- [`references/reviewer-prompts.md`](references/reviewer-prompts.md) — full
  prompts for Reviewer A and Reviewer B, JSON schema, dedupe rules.
- [`references/triage-process.md`](references/triage-process.md) — sub-agent
  triage prompt, synthesis pseudocode, `quality_check`, batched-ask rules.
- [`../greenlight-pr/SKILL.md`](../greenlight-pr/SKILL.md) — the PR-side
  sibling; same shape, different inputs.

## Tools

```bash
# Extract review prompt from project workflow
python3 ~/.claude/skills/greenlight-local/scripts/extract-claude-prompt.py [path]
# Defaults to .github/workflows/claude.yml in CWD.
# Exit 2: workflow missing. Exit 3: no prompt found. Stdout: prompt text.
```
