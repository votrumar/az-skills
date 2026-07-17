# Lens — Meaningful Names (Clean Code, Ch. 2)

Every name is a tiny design decision. A name that needs a comment to be understood has failed. Audit each new or renamed identifier against the rules below; flag the ones that miss.

> "A long descriptive name is better than a short enigmatic name. A long descriptive name is better than a long descriptive comment."
> — Robert C. Martin

## The audit rules

### 1. Intention-revealing
A name should answer *why it exists*, *what it does*, *how it's used*. If a reader needs a comment, the name failed.

```java
// before
int d; // elapsed time in days
// after
int elapsedTimeInDays;
```

### 2. Avoid disinformation
- Don't call something `accountList` unless it's actually a `List`.
- Avoid characters that look like digits in your font: lowercase `l`, uppercase `O`.
- Names that differ by one syllable in the middle (`XYZControllerForEfficientHandlingOfStrings` vs `…EfficientStorageOfStrings`) trick the reader.

### 3. Meaningful distinctions
- No number series: `a1`, `a2`, …, `aN`.
- No noise words: `ProductInfo`, `ProductData` mean the same as `Product`.
- `getActiveAccount`, `getActiveAccounts`, `getActiveAccountInfo` — if you can't tell them apart by the name alone, they need rethinking.

### 4. Pronounceable
If you can't say it out loud in a code review, you can't discuss it.

```java
// before
private Date genymdhms;
// after
private Date generationTimestamp;
```

### 5. Searchable
A literal `7` cannot be grepped. `MAX_CLASSES_PER_STUDENT` can. Single-letter names are acceptable **only in short local scopes** — the canonical example is `i` in a five-line loop. Anywhere a name will be searched for, it must be searchable.

### 6. Avoid encodings
- **No Hungarian notation** (`strName`, `iCount`). Modern editors track types.
- **No member prefixes** (`m_name`, `_count`). Tools color members.
- **No interface prefixes** — write `ShapeFactory` (interface) and `ShapeFactoryImpl` (implementation), not `IShapeFactory`. Leak the implementation, not the abstraction.

### 7. Avoid mental mapping
The reader shouldn't have to translate `r` into "the lowercased URL with the host removed." Spell it out.

### 8. Class names = nouns / noun phrases
`Customer`, `WikiPage`, `AddressParser`. Never a verb. Be suspicious of `Manager`, `Processor`, `Data`, `Info`, `Helper` as the *whole identity* — they usually hide a missing concept.

### 9. Method names = verbs / verb phrases
`postPayment`, `deletePage`, `save`. Accessors/mutators/predicates use the JavaBean convention: `getName`, `setName`, `isPosted`.

### 10. Don't be cute
`HolyHandGrenade()` instead of `DeleteItems()`. `whack()` for kill. Cleverness ages badly across teams and time zones.

> "Say what you mean. Mean what you say." — Robert C. Martin

### 11. One word per concept
Pick `fetch`, `retrieve`, or `get` — and use one consistently across the codebase. Mixing them forces every reader to ask whether the difference is significant.

### 12. Don't pun
Mirror of rule 11. Don't use the same word for two different concepts. If `add()` means "concatenate two values" in one class and "insert into a collection" in another, rename one (e.g., to `insert`).

### 13. Use solution-domain names
Programmers read code. Use CS / pattern terms when they fit: `AccountVisitor` (visitor pattern), `JobQueue`, `accountFactory`. They're more precise than a domain term.

### 14. Use problem-domain names
When no solution-domain term fits, use the business vocabulary so the domain expert can help.

### 15. Add meaningful context
A bare `state` is ambiguous. In an address it's `addrState` — or, better, wrap it in an `Address` class so the surrounding type carries the context.

### 16. Don't add gratuitous context
The opposite failure. In "Gas Station Deluxe," don't prefix every class with `GSD`. A `MAC` address inside an `Address` package doesn't need to be `MACAddress`.

## The minesweeper refactor (the chapter's anchor)

Same logic, same loop, zero comments — but now you know what it is.

```java
// before
public List<int[]> getThem() {
  List<int[]> list1 = new ArrayList<int[]>();
  for (int[] x : theList)
    if (x[0] == 4)
      list1.add(x);
  return list1;
}

// after
public List<int[]> getFlaggedCells() {
  List<int[]> flaggedCells = new ArrayList<int[]>();
  for (int[] cell : gameBoard)
    if (cell[STATUS_VALUE] == FLAGGED)
      flaggedCells.add(cell);
  return flaggedCells;
}
```

> "The problem isn't the simplicity of the code but the implicity of the code — the degree to which the context is not explicit in the code itself." — Robert C. Martin

## Audit checklist

For each new/renamed identifier in the diff:

- [ ] Does the name reveal intent without a comment?
- [ ] Does the name truthfully describe the type / behavior?
- [ ] Is it distinct from other names in the same scope?
- [ ] Can you say it out loud?
- [ ] Can you grep for it?
- [ ] No type encoding, no `m_`, no `I` prefix?
- [ ] Class is a noun, method is a verb?
- [ ] One word per concept across the codebase?
- [ ] Right context — neither missing nor gratuitous?

Anything that misses → finding.

## Don't fall into

- **Name-as-comment.** `isLeastRelevantMultipleOfLargerPrimeFactor` is not a triumph of expressiveness — it's a comment with underscores. If the name is longer than a one-line comment that says the same thing, prefer the comment (and a shorter name).
- **Renaming for renaming's sake.** A rename that doesn't improve a future reader's mental model is churn. The PR diff is the noise; the name is the signal.
- **Forcing solution-domain terms where problem-domain reads cleaner.** `JobQueue` is great in a job-scheduling system. In a billing system, `pendingInvoices` is clearer than `invoiceQueue` even if the data structure is a queue.
