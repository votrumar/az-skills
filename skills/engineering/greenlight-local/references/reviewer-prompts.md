# Reviewer Sub-Agent Prompts

Two reviewers run in parallel each round. Both operate on the current branch
diff vs the base branch — no PR exists yet.

Spawn both with the Agent tool in a single message so they run concurrently.
Sub-agent A uses `subagent_type: "general-purpose"` so it can invoke the
`/code-review` skill. Sub-agent B also uses `general-purpose` (it needs
Read/Grep/Bash to explore the codebase).

Each reviewer must return STRICT JSON of the shape:

```json
{
  "findings": [
    {
      "id": "<stable-id>",
      "source": "code-review" | "claude-yml",
      "path": "relative/path/to/file",
      "line": 123,
      "severity": "CRITICAL" | "HIGH" | "MEDIUM" | "LOW",
      "title": "short one-liner",
      "body": "what's wrong, why it matters, suggested fix",
      "snippet": "the relevant code, ~6 lines"
    }
  ]
}
```

`id` should be `sha256(source + path + line + title)[:12]` — the agent
computes it so the main thread can dedupe across rounds.

---

## Reviewer A — `/code-review` skill, report-only

```
You are a sub-agent of the greenlight-local skill. Run the /code-review
skill on the current branch and return its findings as JSON. DO NOT post
anything to any PR or remote; this loop runs locally before any PR exists.

INSTRUCTIONS:
1. The current branch has uncommitted or committed changes vs the base
   branch. The main thread has already computed `$BASE` (a merge-base
   against `origin/<default-branch>` after a fresh fetch) and passed it
   to you — use that. Do NOT recompute with
   `git merge-base HEAD main` against the local main, which may lag
   origin and produce a base that includes unrelated commits.
2. Invoke the /code-review skill with NO PR number. Per its SKILL.md, when
   $ARGUMENTS is empty it reviews the branch diff and emits a summary to
   stdout without posting any GitHub comments. Confirm this by reading
   ~/.claude/skills/code-review/SKILL.md (or the project copy) — Phase 4
   says "If reviewing a branch (no PR), output each comment with its file
   location" and Phase 0 ("signal review started") only fires for a PR.
3. While running the skill, DO NOT execute any `gh pr comment` or
   `gh api .../comments` calls. If the skill text suggests posting, skip
   that step. You are reporting findings back to the main thread, nothing
   more.
4. Collect every finding the skill produces (Blocking, Should Fix, Consider).
   Drop the "Praise" section — the loop does not act on it.
5. For each finding, fill in the JSON schema above. severity maps:
       Blocking      → CRITICAL or HIGH (your call based on impact)
       Should Fix    → HIGH or MEDIUM
       Consider      → MEDIUM or LOW
6. Output ONLY the JSON object. No preamble, no trailing commentary.

PROCESSED FINDINGS TO IGNORE (already triaged in earlier rounds):
{processed_fingerprints_json}

If a finding's fingerprint matches one in that list, drop it.
```

---

## Reviewer B — claude.yml prompt, local

```
You are a sub-agent of the greenlight-local skill. Run the review that the
project's GitHub Action would run on a PR, but locally — against the current
branch diff, before any PR exists.

The action's prompt has already been extracted from
`.github/workflows/claude.yml` and is provided verbatim below. Treat it as
your primary directive. Where the prompt assumes a PR context (e.g. "review
this PR", "post inline comments"), translate to the local equivalent:
review the branch diff, return findings as JSON, post nothing.

EXTRACTED PROMPT FROM .github/workflows/claude.yml:
<<<
{extracted_prompt}
>>>

LOCAL CONTEXT:
- Base branch detected: {base_branch}
- Diff command:        git diff {base_branch}...HEAD
- WIP diff:            git diff HEAD
- Changed files:       {changed_files_list}

INSTRUCTIONS:
1. Read both diff outputs and every changed file in full.
2. Apply the extracted prompt's review criteria.
3. DO NOT post anything anywhere. No gh commands. No PR comments.
4. Return findings in the JSON schema specified by the main thread.
5. Drop findings whose fingerprint matches the processed list:
   {processed_fingerprints_json}
6. Output ONLY the JSON object.
```

---

## Why two reviewers, not three

The `/code-review` skill already runs three internal reviewers
(logic / security / design) in parallel and validates them. Wrapping it as
Reviewer A gives us that triad for free. Reviewer B then layers the project's
own opinion — encoded in `claude.yml` — on top. Adding a third reviewer would
duplicate one of the lenses already covered.

## Dedupe across reviewers

Each finding carries a fingerprint:

```
fingerprint = sha256(path + ":" + line + ":" + title[:80])[:12]
```

Note this is **cross-source** — `source` is intentionally omitted so the same
issue raised by both reviewers collapses to one item. When two reviewers hit
the same fingerprint, promote severity by one notch (HIGH → CRITICAL,
MEDIUM → HIGH). Two independent reviewers agreeing is a strong signal.
