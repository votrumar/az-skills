# Legitimate Comments — The Counter-Arguments

Clean Code's strongest dogmatic reading says *every* comment is a failure of expressiveness. The thoughtful pushback from Atwood, Ousterhout, Hillel Wayne, Seibel, and the qntm critique shows this is too strong: there are well-defined categories of comment that **no refactor can subsume**, because the information isn't expressible in the code's vocabulary.

A finding from the comments lens is a **false positive** if the comment falls into one of the seven categories below.

> "Code tells you how, comments tell you why."
> — Jeff Atwood

> "There is important information that simply cannot be expressed in code... the cost of missing comments is easily 10–100× the cost of incorrect comments."
> — John Ousterhout, *A Philosophy of Software Design*

## The two arguments that justify all seven categories

### (a) Code shows *what*, not *why*

Code expresses the chosen implementation. It does not express the reason the implementation was chosen over alternatives, the rejected alternatives, the empirical findings that ruled them out, or the constraints from outside the program that forced the hand.

Atwood's archetypal example:
```c
// A binary search turned out to be slower than the Boyer-Moore algorithm
// for the data sets we care about, so we use the more complex but faster
// method here.
```

Strip the comment. A future reader sees Boyer-Moore, thinks "this is needlessly complex," refactors to binary search, regresses performance. The code never said "we tried binary search and rejected it." Only the comment did.

### (b) Code is the answer, not the question

Hillel Wayne's framing: an identifier names *the implementation*; the *requirement* it satisfies is a separate fact. A function called `normalize_email` answers "what does this do," but not "which RFC are we conforming to, and which deliberately not."

His defended example:
```c
// Clear twice to work around bug ABC in libfoo, see [tracker link].
clear(buf);
clear(buf);
```

A reader who deletes the second `clear()` as "redundant" has changed the implementation without realizing they've violated the original requirement. The comment is the requirement; the code is one of many possible answers.

## The seven legitimate categories

A comment that falls into one of these survives the audit.

### 1. Workarounds for upstream bugs
```python
# Workaround: Chromium bug 1234567 — second click is dropped without this
# 16ms delay. Remove when fixed in M120.
await sleep(0.016)
```
- Anchored to a tracker → expiry condition.
- Code can't say "this is a workaround for someone else's bug" any other way.
- `spc476` on Lobsters: "one place where comments are gold are for workarounds for bugs in code you don't control."

### 2. Performance-driven non-obvious code
```python
# This loop is unrolled and uses & instead of % because the obvious
# version was 20× slower on the hot path (benchmark: bench/parse_perf.py).
for i in range(0, n & ~3, 4):
    ...
```
- Casey Muratori's *"Clean Code, Horrible Performance"* — the obvious refactor would regress performance, and no name change can carry that fact.
- Citing the benchmark makes the claim auditable.

### 3. Algorithm choice rationale
```python
# We start crossing out multiples at p² rather than 3p because all smaller
# multiples were already crossed out by smaller primes.
multiples_of_p[p*p::p] = False
```
- Ousterhout's `PrimeGenerator` analysis: he only noticed this invariant while preparing the chapter, despite teaching the code many times. The code is correct; the *reason it works* is invisible without the comment.

### 4. Hidden constraints — runtime, hardware, protocol
```rust
// Must be release-store: readers on other threads rely on
// happens-before with the write to `state` at line 47.
self.flag.store(true, Ordering::Release);
```
- Memory ordering, alignment, wire-format invariants — facts about the world outside the language. The type system in most languages doesn't carry them.
- Concurrency invariants ([category 7](#7-concurrency-invariants)) are a special case of this; broken out because they're disproportionately load-bearing.

### 5. Citations — papers, RFCs, specs
```python
# See RFC 5321 §4.5.3.1.1 — the 64-octet local-part limit is mandatory.
MAX_LOCAL_PART = 64
```
- The constant `64` is checked by tests; the *justification* is the RFC.
- A reader who wants to change the constant needs the citation to know whether they're allowed to.
- Stable external anchor — comment doesn't rot until the spec is revised.

### 6. Regulatory / compliance reasons
```python
# HIPAA §164.312(a)(2)(iv) requires encryption at rest for this field.
encrypted_ssn = encrypt(raw_ssn)
```
- Auditors and future engineers both need to see the legal basis next to the code.
- Removing the encryption is a compliance violation, not a code quality choice. The comment is the only signal of that.

### 7. Concurrency invariants
```python
# Caller must hold self._lock when invoking this.
# Read without the lock is OK only on the dispatcher thread.
def _drain_queue(self): ...
```
- Lock-order graphs, lock-holding requirements, read-without-lock justifications.
- The type system rarely encodes these (Rust's borrow checker is the partial exception).
- A bug here surfaces as a flake months later. The comment is the contract.

## What's *not* on this list (and why)

These are comments people sometimes try to justify, but Clean Code's critique stands:

| Comment | Why not legitimate | Replace with |
|---|---|---|
| `// increments counter` | Restates the code | Delete |
| `// constructor` | Mandated noise | Delete |
| `// added by Bob 2019-03-14` | VCS does this | `git blame` |
| `// TODO: fix this` (no tracker) | Rots silently | Tracker-linked TODO or open ticket |
| `// returns -1 if not found` | Failure mode belongs in the type | Throw, return `Optional`, or use Special Case |
| `// caller must check for null` | Same as above | Special Case or non-null type |
| `// this function checks the password and starts the session` | Function does two things | Split |
| `// elapsed time in days` (above `int d`) | Name failure | Rename `int elapsedTimeInDays` |

## How to recognize a legitimate comment in audit

A comment is legitimate (false positive for the audit) if **all** of the following hold:

1. The information is *not derivable* from reading the code in front of the reader.
2. No refactor (rename, extract, type-system change) brings the information into the code without making things worse.
3. The information has a stable anchor: a tracker link, a citation, a benchmark file, a regulation reference, a paper DOI, or a clearly-stated invariant the future reader can verify.
4. The information is *load-bearing*: a future change that ignored it would introduce a real bug, a performance regression, a compliance violation, a race, or a protocol error.

If any of the four fails, the comment is a candidate for refactor.

## The qntm critique — why "extract till you drop" can backfire

[qntm — *It's probably time to stop recommending Clean Code*](https://qntm.org/clean) and [Ousterhout's PrimeGenerator analysis](https://github.com/johnousterhout/aposd-vs-clean-code):

- Uncle Bob's own refactored `PrimeGenerator` (Listing 10-8) ends up with eight micro-methods that **work through shared mutable instance state**. Each method's name doesn't carry the side effect; reading any one method requires loading all eight.
- Method names like `isLeastRelevantMultipleOfLargerPrimeFactor` are presented as substitutes for comments but are *less precise* and still require reading the body.
- The class becomes effectively unreusable — state leaks between calls.

The lesson for this skill: **the refactor target isn't "name length matches comment length." It's "the next reader can follow the code without holding the whole call graph in mind."** When a candidate extraction has a name longer than ~5 words and works through side effects, the comment was the better choice.

## Where the two camps agree

The rhetoric is wider than the disagreement. Universal consensus:

- **Redundant comments are bad.** `i++; // increment i`. No one defends these.
- **Commented-out code is bad.** Version control exists.
- **Misleading comments are worse than no comments.** The disagreement is whether the solution is to delete all comments or to maintain them.
- **Self-explanatory code is the goal where possible.** Rename before commenting; extract a well-named helper before annotating an opaque block.

The disagreement is about the *residual* — what remains unexpressible after the renaming work is done. The seven categories above are the residual. Honor them.

## Sources

- Jeff Atwood — *Code Tells You How, Comments Tell You Why* (Coding Horror)
- Hillel Wayne — *Maybe Comments SHOULD Explain "What"*
- John Ousterhout — *A Philosophy of Software Design* (the APoSD-vs-Clean-Code GitHub debate)
- qntm — *It's probably time to stop recommending Clean Code*
- Casey Muratori — *"Clean" Code, Horrible Performance*
- Peter Seibel — *Code Is Not Literature*
- bugzmanov — *Clean Code Critical Analysis*
