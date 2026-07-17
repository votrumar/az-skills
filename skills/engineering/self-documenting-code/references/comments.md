# Lens — Comments (Clean Code, Ch. 4)

For every comment in the diff: classify it. Most comments are smells with a refactor path. Some are load-bearing. Use the taxonomies below; if a comment lands in the legitimate list ([`legitimate-comments.md`](legitimate-comments.md)), leave it alone.

> "Comments are, at best, a necessary evil... Comments are always failures."
> — Robert C. Martin, Ch. 4

> "The only truly good comment is the comment you found a way not to write."
> — Robert C. Martin

The chapter spends ~4 pages on good comments and ~15 pages on bad ones — that ratio is a cargo-cult vector. Audit fairly: a comment is a finding only if it falls into a *bad* bucket *and* a real refactor would improve clarity, *and* it isn't one of the seven legitimate cases.

## Bad-comment taxonomy

Each bucket → one-line definition → smell → refactor path.

### Mumbling
Comment was written out of duty, says nothing concrete. `// No properties files means defaults are loaded` — defaults loaded by whom, when?
**Refactor.** Either the comment names a fact already in the code (delete) or it names a hidden behavior (extract that behavior into a function and name it).

### Redundant
Restates what the code already says, less precisely.
```java
// Increment counter by 1
counter++;
```
**Refactor.** Delete.

### Misleading
Subtly inaccurate. Promises behavior the code doesn't deliver. Future readers trust the comment and get burned.
**Refactor.** Delete or correct, then re-evaluate whether the correct version says anything the code doesn't.

### Mandated
Forced by policy: Javadoc on every method including private ones, `@param` for self-evident parameters, "constructor" comments above constructors.
**Refactor.** Delete. Train the team / change the linter rule.

### Journal / changelog
File-top edit history.
```java
// 11-Oct-2001: re-organised the class (DG)
// 14-Oct-2001: added retry logic (RM)
```
**Refactor.** Delete. `git log` does this and never lies.

### Noise
`/** Default constructor. */`, `/** The name. */`. Zero information.
**Refactor.** Delete.

### Scary noise
Noise comments that are also wrong (copy-paste-rotted Javadoc fields).
**Refactor.** Delete. They train readers to ignore all comments.

### Position markers
```java
////////// Actions //////////
```
**Refactor.** Almost always delete. If the file has truly distinct sections, the sections probably want to be separate files / classes.

### Closing brace comments
```java
} // for
} // if
```
**Refactor.** A signal the function is too long — extract instead.

### Attribution / bylines
```java
/* Added by Rick */
```
**Refactor.** Delete. `git blame` does this.

### Commented-out code
> "Few practices are as odious." — Robert C. Martin

Other devs are afraid to delete it. VCS preserves history.
**Refactor.** Delete. If you need to bring it back, `git log -S` finds it.

### HTML in comments
Markup intended for Javadoc tooling. Painful to read in source.
**Refactor.** Strip the markup or move it to a generated doc file.

### Nonlocal information
A comment at a local site describing system-wide behavior. When the system changes, this comment won't.
**Refactor.** Move the documentation to the system-level doc; delete the local copy.

### Too much information
Historical essays, full RFCs pasted in, irrelevant trivia.
**Refactor.** Trim to a one-line citation: `// See RFC 5321 §4.5.3.1.1`. The citation is legitimate (see [`legitimate-comments.md`](legitimate-comments.md)); the essay is not.

### Inobvious connection
Reader can't tell what part of the code the comment refers to.
**Refactor.** Move the comment adjacent to the actual line, or delete if the link is too thin to trace.

### Function-header redundancy
```java
// Get the customer's account balance
double getAccountBalance(...) { ... }
```
**Refactor.** Rename the function so the comment is in the name. Delete the comment.

### Javadocs in non-public code
Formal API docs on private/internal methods. Ceremony with no audience.
**Refactor.** Delete. Reserve formal API docs for the public surface.

## Good comments — the short list

Each is justified only when the alternative refactor would lose information.

### Legal
Copyright, licensing. Required by law, no code can express it. **Keep.**

### Informative
Facts that genuinely can't embed in code. Format a regex matches:
```python
# matches hh:mm:ss EEE, MMM dd, yyyy
TIMESTAMP_RE = re.compile(r"...")
```
**Keep** — but first try renaming. `def responder_being_tested()` beats a comment.

### Explanation of intent
*Why* a decision was made, not *what* was done.
```java
// We are greater because we are the right type.
return 1;
```
**Keep.** This is the load-bearing class — the rationale code can't carry on its own. See [`legitimate-comments.md`](legitimate-comments.md).

### Clarification
Translates obscure values you cannot rename (third-party API constants, OS return codes, fixed wire-protocol bytes).
**Keep** — only when renaming is unavailable.

### Warning of consequences
```java
// Don't run unless you have time to kill — 10+ minutes.
@Test public void runFullScan() { ... }

// SimpleDateFormat is not thread-safe. Construct per-thread.
```
**Keep.** The warning lives outside the type system.

### TODO
> "A TODO that isn't done becomes a 'don't do.'"

A placeholder for work that *will* be done. Triage regularly. Tracker-linked TODOs (`# TODO(JIRA-123)`) are durable; bare TODOs rot.

### Amplification
Highlights that something trivial-looking is load-bearing.
```python
# The trim is real important. It removes leading spaces
# that would cause the item to be parsed as a sub-list.
text = raw.strip()
```
**Keep.** The code cannot signal "this looks deletable but isn't."

### Javadocs in public APIs
Library/SDK consumers can't read your source. Good Javadoc is essential.
**Keep.**

## The two canonical refactor patterns

The pattern most worth recognizing: the comment text *literally becomes* the next identifier name.

**Pattern A — Extract function whose name is the comment.**

```java
// before
// Check to see if the employee is eligible for full benefits
if ((employee.flags & HOURLY_FLAG) && (employee.age > 65)) ...

// after
if (employee.isEligibleForFullBenefits()) ...
```

The boolean test moves into a method; the method name is the old comment; the comment is deleted.

**Pattern B — Extract explanatory variables (no new function).**

```java
// before
// does the module from the global list <mod> depend on the
// subsystem we are part of?
if (smodule.getDependSubsystems().contains(subSysMod.getSubSystem())) ...

// after
ArrayList moduleDependees = smodule.getDependSubsystems();
String ourSubSystem = subSysMod.getSubSystem();
if (moduleDependees.contains(ourSubSystem)) ...
```

The intermediate variables carry the meaning the comment carried. No new function needed; sometimes naming is enough.

## Audit checklist

For every comment in the diff:

- [ ] Does it land in a bad bucket above? → refactor path documented in the bucket entry.
- [ ] Does it land in a good bucket above *and* the refactor would lose information? → keep, finding is a false positive.
- [ ] Is it one of the seven legitimate cases in [`legitimate-comments.md`](legitimate-comments.md)? → keep, finding is a false positive.
- [ ] If keeping: is it well-formed? (Tracker link for HACK/TODO, citation for RFC/paper, expiry condition for workarounds.)

## Don't fall into

- **Deleting load-bearing comments.** Workarounds, performance rationale, citations, concurrency invariants — see [`legitimate-comments.md`](legitimate-comments.md). Deleting these loses information no refactor recovers.
- **Renaming a function until the name is longer than the comment.** `isLeastRelevantMultipleOfLargerPrimeFactor` is a comment with underscores. If the candidate name exceeds ~5 words, prefer a 1-line comment + a shorter name.
- **Treating every TODO as a bad comment.** Tracker-linked TODOs are scannable artifacts (see SATD research). The smell is the *unlinked* TODO that rots in place.
