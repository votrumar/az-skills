# Lens — Functions (Clean Code, Ch. 3)

A function that does one thing, at one level of abstraction, with a name that says exactly that, needs no comments. This lens audits the structural choices.

> "FUNCTIONS SHOULD DO ONE THING. THEY SHOULD DO IT WELL. THEY SHOULD DO IT ONLY."
> — Robert C. Martin

## The audit rules

### 1. Small. Then smaller than that.
- Rarely > 20 lines. Hardly ever > 100. Never > 100.
- Kent Beck's Smalltalk style (cited approvingly): 2–4 line functions.
- Caveat: see *Don't fall into* below. Eight one-line methods that share mutable state are worse than one 30-line function. The rule is "small," not "trivially small."

### 2. Blocks and indentation
- Blocks inside `if`, `else`, `while` should be one line — probably a function call with a name.
- Indent depth ≤ 2. Anything deeper signals the inner block wants extraction.

### 3. Do one thing
A function does one thing if you cannot extract another function from it whose name is more than a restatement of its implementation.

Operational test: read the function out loud as a TO-paragraph. *"To process a payment, we validate the card, charge the gateway, and record the transaction."* Each verb is a candidate function. If the function reads as a single TO-paragraph at one altitude, it does one thing.

### 4. One level of abstraction + the Stepdown Rule
Don't mix `String pagePathName = PathParser.render(pagePath);` (low-level) with `getHtml()` (high-level) and `.append("\n")` (lowest-level) in the same function.

Read the file top-down: each function calls into the next layer down. *"Every function should be followed by those at the next level of abstraction, so that we can read the program, descending one level of abstraction at a time."*

### 5. Switch statements
Hard to keep small; do N things by nature. Tolerate **only** when:
- It appears once.
- It creates polymorphic objects.
- It's hidden behind an inheritance/factory.

The canonical refactor: `calculatePay(Employee e)` switching on `e.type` → abstract `Employee` with `Commissioned`/`Hourly`/`Salaried` subclasses; the switch lives only in `EmployeeFactory`.

### 6. Descriptive names — see [`names.md`](names.md)
Long descriptive names beat short cryptic ones. Be consistent in phrasing across a sibling group: `includeSetupAndTeardownPages`, `includeSetupPages`, `includeSuiteSetupPage`, `includeSetupPage` — same shape, four functions, the narrative reads.

### 7. Function arguments
Ranked best to worst:

| Arity | Name | Notes |
|---|---|---|
| 0 | niladic | ideal |
| 1 | monadic | fine — ask a question (`fileExists("…")`) or transform (`openFile("…")`) |
| 2 | dyadic | costs reader effort — argument order is a hazard (`assertEquals(expected, actual)`) |
| 3 | triadic | avoid — ordering becomes cognitive burden |
| 4+ | polyadic | wrap related args in an object: `makeCircle(x, y, r)` → `makeCircle(Point center, double r)` |

### 8. Flag arguments
A boolean argument almost always says the function does two things.

```python
# before — flag tells which thing
def render(is_suite: bool): ...

# after — split
def render_for_suite(): ...
def render_for_single_test(): ...
```

### 9. No side effects
A function called `checkPassword(user, pwd)` that also initializes the session is lying. The name promises one thing; the body delivers two. Either rename (`checkPasswordAndInitializeSession` — and then the function is doing two things, so split it) or move the session init to the caller.

Output arguments are a related smell. `appendFooter(s)` — is `s` the report being appended to, or the footer being appended? Use a return value or a method on an object.

### 10. Command / Query Separation
A function either does something or answers something. Not both.

```python
# violation — does it set, or report whether it set?
if set("username", "unclebob"): ...

# fix — split
if attribute_exists("username"):
    set_attribute("username", "unclebob")
```

### 11. Prefer exceptions to error codes
Error codes force the caller into nested `if`s and interleave business logic with failure handling. Exceptions keep the happy path readable. See [`error-handling.md`](error-handling.md).

### 12. Don't Repeat Yourself
> "Duplication may be the root of all evil in software." — Robert C. Martin

Three identical 5-line blocks → one named helper. Three *similar* blocks where the similarity is coincidental → leave them; premature deduplication is worse than duplication.

### 13. Structured programming
Single entry / single exit is Dijkstra's classical rule. Martin weakens it for small functions: in tiny functions, multiple `return`s, `break`s, and `continue`s often improve readability. The dogma matters only in large functions — and large functions are the bigger sin.

## Audit checklist

For every function in the diff:

- [ ] Under 20 lines (target) — or, if longer, can you extract without creating side-effect-bound micro-methods?
- [ ] Does one thing — name describes that one thing in a verb phrase?
- [ ] One level of abstraction throughout the body?
- [ ] 0–2 arguments, no flag arguments?
- [ ] No side effects beyond what the name promises?
- [ ] Command or query — not both?
- [ ] Switch (if any) buried in a factory?
- [ ] Stepdown reads top-down as a narrative?

## Don't fall into

- **Ravioli code.** Ousterhout's `PrimeGenerator` critique: extracting Uncle Bob's example into eight one-line methods made the calling code unreadable because each micro-method has hidden side effects on shared instance state. The interface got wider; the complexity didn't shrink. If a candidate extraction has a name longer than a one-line comment that explains the same fact, **don't extract** — write the comment, keep the line in place.
- **Locality of behavior loss.** When a reader must jump across 5 files to follow one logical operation, the extractions have gone too far. Functions should be small, but the *thing being done* should still be visible in one place.
- **Pure-coincidence DRY.** Two functions that look 80% alike for completely different reasons are coincidentally similar. Forcing them together couples unrelated change rates and creates tomorrow's bug.
- **Splitting just to satisfy the line count.** 25 lines that do one thing with one level of abstraction beat 5 functions of 5 lines that share state.

## Connection to the no-comments thesis

A function that:
1. Does one thing (rule 3),
2. At one level of abstraction (rule 4),
3. With a descriptive verb-phrase name (rule 6),

is a function whose name *is* the comment. The comment you'd write above the block becomes the function name; the block becomes the function body; the call site reads as a sentence.

Where this fails (see qntm critique, Ousterhout `PrimeGenerator`), the function was extracted past the point where the name carries less than a one-line comment would. The fix in that case is to merge back, not to add a longer name.
