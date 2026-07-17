# Triage Process (local)

Decision process for handling findings from the two local reviewers
(`/code-review` skill + `claude.yml` prompt). Adapted from
`greenlight-pr/references/triage-process.md` — no PR replies, no inline
comments, just decide and patch.

## Phase 1: Evaluate (sub-agents)

Spawn one sub-agent per finding (or batch related findings on the same file).
Each finding already comes from a reviewer, so the sub-agent's job is to
second-guess it: does it survive contact with the actual code?

### Sub-agent prompt

```
You are evaluating a finding raised by an automated code reviewer.

FINDING:
{finding.body}

CODE CONTEXT (file:line):
{finding.path}:{finding.line}
{finding.snippet}

SOURCE: {finding.source}   # "code-review" or "claude-yml"

Read the full file if the snippet is not enough context.

EVALUATE:
1. Is the reviewer's claim technically correct? Verify against the actual code.
2. If correct — is the suggested fix the RIGHT fix, or would it be:
   - A workaround that hides a deeper issue?
   - Over-engineered for the actual risk?
   - Requiring changes to unrelated code?
3. If you would fix it — what is the simplest correct change?

RESPOND AS JSON:
{
  "finding_id": "{finding.id}",
  "verdict": "FIX" | "DISAGREE" | "DEFER",
  "reasoning": "1-2 sentences",
  "fix_sketch": "what to change, in which file (only if FIX)",
  "confidence": "HIGH" | "MEDIUM" | "LOW"
}
```

## Phase 2: Synthesize + surface decisions

Collect all sub-agent results. Before patching anything, check if you need
human input.

```
triage_report = []
questions_for_user = []

for result in sub_agent_results:

  # ── First: can I resolve this myself? ──────────────
  if result needs a judgment call:
    answer = check_existing_context(
      conversation_history,   # user may have already stated intent
      branch_commit_messages, # often explain the "why"
      code_comments,          # inline comments in the code itself
    )
    if answer found:
      use answer, continue

  # ── Collect questions I genuinely can't answer ─────
  if result.verdict == "FIX" and fix_requires_product_decision(result):
    questions_for_user.append({finding_id, question, options})
    continue

  if two sub-agents conflict on the same area:
    questions_for_user.append({finding_ids, question})
    continue

  if result.fix_sketch would open a bigger refactor:
    questions_for_user.append({finding_id, question})
    continue

  # ── Route by confidence ────────────────────────────
  if result.verdict == "FIX":
    if result.confidence == "HIGH":
      triage_report.append({action: "FIX", finding_id, fix: result.fix_sketch})

    elif result.confidence == "MEDIUM":
      # User asked for batched ask on MEDIUM
      questions_for_user.append({
        finding_id,
        question: "MEDIUM-confidence fix — apply it?",
        fix_sketch: result.fix_sketch,
        reasoning: result.reasoning,
      })

    elif result.confidence == "LOW":
      my_verdict = read_code_and_decide(result)
      triage_report.append(my_verdict)

  elif result.verdict == "DISAGREE":
    if reasoning_holds_up(result.reasoning):
      triage_report.append({action: "DISAGREE", reason: result.reasoning})
    else:
      re_evaluate(result)

  elif result.verdict == "DEFER":
    triage_report.append({action: "DEFER", reason: result.reasoning})

# ── Ask user if needed (batched, one message) ──
if questions_for_user:
  present all in one AskUserQuestion call
  apply answers to pending items
  append resolved items to triage_report
```

### What counts as a question worth asking

```
YES — real decisions that need human judgment:
  "should this error be silent or visible?"
  "do you want extensibility or simplicity here?"
  "this fix opens a bigger refactor — worth it?"
  "two suggestions conflict — which direction?"
  MEDIUM-confidence FIXes (per user preference)

NO — figure it out yourself:
  "what does this function return?" → read the code
  "is this variable used?" → grep
  "what framework is this?" → obvious from imports
  anything answerable from code, commit history, or conversation
```

### quality_check(fix_sketch)

```
def quality_check(fix):
  if fix is a workaround or band-aid:           return FAIL
  if fix introduces unjustified abstractions:   return FAIL
  if fix adds more complexity than it removes:  return FAIL
  if fix touches code unrelated to finding:     return FAIL
  if fix would fail senior-engineer review:     return FAIL
  return PASS
```

HIGH-confidence FIXes that fail `quality_check` flip to DISAGREE with the
quality-check reason as the recorded rationale.

### Priority ordering

```
sort triage_report.FIX items by:
  1. critical bug / data corruption   → fix first
  2. correctness / logic error         → fix next
  3. maintainability / clarity         → fix if clean and simple
  4. style nit / naming preference     → skip unless trivial
```

## Phase 3: Act (local — no replies)

### Implement fixes

```
fixes = [item for item in triage_report if item.action == "FIX"]
for fix in fixes:
  apply fix to working tree
```

No commit between rounds — accumulate changes in the working tree so the next
review sees the cumulative diff vs base. Commit once at the end (or let the
user decide when to commit / open the PR).

### Round summary (stdout, not PR)

Print one block per round so the user can see what changed:

```
## Greenlight-local — Round N
**Fixed (X):** brief list (file:line — what changed)
**Disagreed (Y):** brief reasoning for each
**Deferred (Z):** brief reasoning for each
**MEDIUM asks resolved (W):** how user answered
```

### Track processed findings

Stash already-decided finding fingerprints in `/tmp/greenlight-local-{repo}-{branch}.json`
so the next round can skip duplicates from either reviewer.

A fingerprint is `sha256(source + path + line + body[:200])` — stable enough
to dedupe across rounds, loose enough to survive minor wording changes when a
reviewer re-flags the same line.

## When to stop iterating

```
if zero_new_findings_this_round:
  stop — report final state to user

if reviewer keeps re-raising the same fingerprint after you disagreed:
  reply once more with reasoning in the round summary, drop it from future rounds
  (track via processed-findings state)

if user says "that's enough" or "ship it":
  stop — respect the call
```
