---
name: self-documenting-code
description: Audit a diff for failures of expressiveness — opaque names, oversized functions, comment smells, error-code abuse — using Clean Code principles tempered by known counter-arguments. Returns prioritized findings with concrete before/after rewrites. Use before opening a PR or whenever a reviewer flags "the code is hard to follow".
argument-hint: "[branch name or PR number, leave blank for current branch]"
---

# Self-Documenting Code

Audit a diff through four lenses derived from Robert C. Martin's *Clean Code* (chapters 2, 3, 4, 7), with explicit guardrails against the cargo-cult version of those principles. The goal: code whose names, structure, and types carry the meaning — with comments reserved for the rationale code genuinely cannot express.

**Core stance.** Default to self-documenting code. Treat a comment as a candidate for refactoring first, *but recognize the seven legitimate uses of comments where refactoring would lose information* (see [`references/legitimate-comments.md`](references/legitimate-comments.md)). Apply the spirit of Clean Code, not the dogma — the book's own example code violates several of its rules (see qntm's critique, Ousterhout's `PrimeGenerator` analysis).

## When to use

- Before opening a PR, to self-audit the diff for expressiveness defects the linter will not catch.
- When a reviewer says "this is hard to follow" but you can't see why.
- After a feature lands, as a polishing pass before next-sprint maintenance.

Do not run this skill on code you did not write recently. Auditing unfamiliar code without context produces low-signal "rename this" findings.

## Scope

```bash
# Detect the default branch (falls back to main → master).
DEFAULT_BRANCH=$(gh repo view --json defaultBranchRef -q .defaultBranchRef.name 2>/dev/null)
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=$(git symbolic-ref refs/remotes/origin/HEAD 2>/dev/null | sed 's|^refs/remotes/origin/||')
[ -z "$DEFAULT_BRANCH" ] && DEFAULT_BRANCH=main

# Fetch the remote ref so we compare against the current tip of upstream,
# not a stale local copy. Without this, a local `main` that lags origin
# produces a merge-base from before unrelated PRs landed → diff includes
# everything those PRs touched.
git fetch --quiet origin "$DEFAULT_BRANCH" 2>/dev/null || true

# Prefer origin/<branch>; fall back to the local branch only if no remote.
if git rev-parse --verify --quiet "origin/$DEFAULT_BRANCH" >/dev/null; then
  BASE_REF="origin/$DEFAULT_BRANCH"
else
  BASE_REF="$DEFAULT_BRANCH"
fi
BASE=$(git merge-base HEAD "$BASE_REF")

# Committed changes on this branch — three-dot is critical (commits reachable
# from HEAD but not from BASE). Two-dot ($BASE..HEAD) would mix in main-side
# changes if BASE is wrong.
git diff "$BASE...HEAD"

# Uncommitted work in progress
git diff HEAD

# Changed files
git diff --name-only "$BASE...HEAD"
```

Audit the union of both diffs. If `$ARGUMENTS` is a PR number, use `gh pr diff $ARGUMENTS` instead — bypasses the merge-base entirely.

**Sanity check the diff scope before reviewing.** If `git diff --stat "$BASE...HEAD"` shows files you don't recognize as part of this branch's work, the merge-base is wrong. Common causes:
- Branch was created from a stale local `main` — rebase onto `origin/$DEFAULT_BRANCH`.
- `origin/HEAD` points at a non-default branch — re-run `git remote set-head origin -a`.
- Squash-merge of an earlier PR rewrote history — diff against the squashed commit explicitly.

Abort the audit and resolve scope first; reviewing the wrong diff produces noise findings.

## Process

### Phase 1 — Understand the code

Skim every changed file in full. Note the surrounding code; the four lenses below need context, not just the hunk.

### Phase 2 — Apply the four lenses (in this order)

Run lenses **largest unit first** — fixes at a higher level eliminate findings at lower levels (e.g., extracting a function may erase three comment smells inside it).

1. **Functions** — [`references/functions.md`](references/functions.md). Are functions doing one thing at one level of abstraction? Argument counts? Flag arguments? Side effects? Switch statements not buried in factories?
2. **Error handling** — [`references/error-handling.md`](references/error-handling.md). Return codes where exceptions belong? Returning or passing null? Catch zoos that should be wrapped? Missing Special Case objects?
3. **Names** — [`references/names.md`](references/names.md). Intention-revealing? Disinformation? Pronounceable? Searchable? Consistent vocabulary across the codebase?
4. **Comments** — [`references/comments.md`](references/comments.md). For every comment in the diff: which taxonomy bucket does it land in? If a "bad" bucket, what's the refactor? If a "good" bucket, is it well-formed (linked tracker, citation, etc.)?

**Critical step for lens 4**: before flagging a comment as a smell, check [`references/legitimate-comments.md`](references/legitimate-comments.md). The seven legitimate categories (workaround for upstream bug, performance rationale, algorithm choice, hidden constraint, citation, regulatory, concurrency invariant) survive the audit. Removing them loses information no refactor can recover.

### Phase 3 — Validate

For every finding:

1. Read the actual code (not just the hunk) and confirm the issue.
2. Sketch the rewrite. If the rewrite would be worse than the original (overly long names, ravioli code, lost locality of behavior), **drop the finding**.
3. Classify:
   - **Must fix** — bug, broken contract, misleading comment, returned null without contract.
   - **Should fix** — opaque name, oversized function, comment that's a smell, error code where exception belongs.
   - **Consider** — stylistic improvement with real upside (consistency, vocabulary).
   - Drop everything else. Style nits a senior engineer would wave through do not appear in the report.

### Phase 4 — Report

Output the report as markdown, one finding per row, prioritized by severity. Each finding contains:

- **Location** — `path:line`
- **Lens** — Functions / Errors / Names / Comments
- **Bucket** — the specific taxonomy entry (e.g., "Flag argument", "Redundant comment", "Returning null")
- **Problem** — one sentence
- **Rewrite** — the concrete change, as a fenced code block with before/after

Example finding:

````markdown
### `src/billing/charge.py:42` — Functions / Flag argument

`process_charge` takes `is_refund: bool` and branches the body on it. The
function does two things; the flag tells the call site which.

```python
# before
def process_charge(amount, customer, is_refund=False):
    if is_refund: ...
    else: ...

# after
def charge_customer(amount, customer): ...
def refund_customer(amount, customer): ...
```
````

End the report with a one-paragraph summary: total findings by severity, single biggest source of expressiveness loss, suggested next step (commit fixes? open follow-up issue?).

## Guardrails

- **Largest unit first.** Functions before names before comments. Fixing a function often deletes its surrounding comments and renames its variables for free.
- **Refactor cost > comment cost.** If "extract till you drop" would produce eight one-line methods that work through side effects on shared state (qntm's `PrimeGenerator` critique), the function is already small enough. Locality of behavior matters.
- **Don't propose renames that don't read.** `isLeastRelevantMultipleOfLargerPrimeFactor` is not better than a 1-line comment explaining the same fact. A name that needs its own gloss has failed.
- **The seven legitimate comments survive.** Workarounds with tracker links, performance rationale, algorithm choice, hidden runtime/hardware/protocol constraints, paper/RFC/spec citations, regulatory citations, concurrency invariants. See [`references/legitimate-comments.md`](references/legitimate-comments.md). Flagging these is a false positive.
- **No code-formatting findings.** Lint and formatter territory. Not this skill's job.
- **No "could be more functional" findings.** Style of programming is out of scope.
- **High signal only.** Drop any finding you can't defend in a code review.

## References

- [`references/names.md`](references/names.md) — Ch.2 Meaningful Names: 16 rules with examples, the minesweeper refactor.
- [`references/functions.md`](references/functions.md) — Ch.3 Functions: small, one thing, stepdown, argument count, no flags, no side effects, command/query.
- [`references/comments.md`](references/comments.md) — Ch.4 Comments: bad-comment taxonomy, the short good-comment list, the comment→name refactor patterns.
- [`references/error-handling.md`](references/error-handling.md) — Ch.7 Error Handling: exceptions over codes, wrap third-party zoos, don't return null, Special Case pattern.
- [`references/legitimate-comments.md`](references/legitimate-comments.md) — the counter-arguments. Seven categories of comment Clean Code's dogmatic reading would delete but mature codebases need.

## Source quotes

```
"Comments are, at best, a necessary evil. If our programming languages were
expressive enough... we would not need comments very much — perhaps not at all."
— Robert C. Martin, Clean Code, Ch. 4

"FUNCTIONS SHOULD DO ONE THING. THEY SHOULD DO IT WELL. THEY SHOULD DO IT ONLY."
— Robert C. Martin, Clean Code, Ch. 3

"A long descriptive name is better than a short enigmatic name. A long
descriptive name is better than a long descriptive comment."
— Robert C. Martin, Clean Code, Ch. 2

"Code tells you how, comments tell you why."
— Jeff Atwood, Coding Horror

"There is important information that simply cannot be expressed in code...
the cost of missing comments is easily 10–100× the cost of incorrect comments."
— John Ousterhout, A Philosophy of Software Design
```
