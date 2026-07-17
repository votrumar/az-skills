# Lens — Error Handling (Clean Code, Ch. 7)

The connection to self-documenting code: exception types, wrapper classes, and Special Case objects encode the failure modes in the type system, so a comment like `// this can fail if the connection drops` is replaced by `throws ConnectionLostException`. The compiler enforces what the comment merely advertised.

> "Try blocks are like transactions. Your catch has to leave your program in a consistent state, no matter what happens in the try."
> — Robert C. Martin, Ch. 7

## The audit rules

### 1. Prefer exceptions to return codes
Error codes force every caller into `if (result != 0) ...`, interleaving business logic with error handling. The happy path becomes invisible under the guards. Exceptions separate the two.

```python
# before — caller must remember to check, every time
result = port.open()
if result == ERROR_NOT_CONNECTED:
    log_and_recover()
    return
if result == ERROR_BUSY:
    log_and_recover()
    return
do_work(port)

# after — happy path reads as one line
try:
    port.open()
    do_work(port)
except PortDeviceFailure as e:
    log_and_recover(e)
```

### 2. Write the try-catch-finally first
TDD the failure case. Write the `try-catch-finally` (and the test that forces the exception) before the code that goes inside it. This forces you to define the *post-condition of the catch* — what the program looks like after the failure — instead of bolting it on later.

### 3. Prefer unchecked exceptions
Martin's argument against Java checked exceptions: every `throws` clause cascades to every caller — an Open/Closed violation. C#, Python, Ruby, C++ all ship robust software without them.

> "Given that the purpose of exceptions is to allow you to handle errors at a distance, it is a shame that checked exceptions break encapsulation in this way." — Robert C. Martin

In languages where the choice is available, default unchecked.

### 4. Provide context with exceptions
A stack trace says *where* it failed, never *why*. Every thrown exception should carry:

- The operation attempted (`"opening port /dev/ttyS0 at 9600 baud"`).
- The type of failure (already encoded in the exception class — see rule 5).
- The relevant inputs (with PII stripped).

The exception's message is a log line at the point of failure. Make it useful.

### 5. Define exception classes by caller's needs
Classify exceptions by **where they're caught**, not where they're thrown. The canonical example:

```java
// before — three identical catches, one per vendor exception
try { port.open(); }
catch (DeviceResponseException e) { reportPortError(e); logger.log(e); }
catch (ATM1212UnlockedException e) { reportPortError(e); logger.log(e); }
catch (GMXError e) { reportPortError(e); logger.log(e); }

// after — wrapper hides the vendor zoo
public class LocalPort {
    private ACMEPort innerPort;
    public void open() {
        try { innerPort.open(); }
        catch (DeviceResponseException | ATM1212UnlockedException | GMXError e) {
            throw new PortDeviceFailure(e);
        }
    }
}

// caller — one catch, one concept
try { port.open(); }
catch (PortDeviceFailure e) { reportPortError(e); logger.log(e); }
```

Bonus: wrapping a third-party API isolates your code. Swapping ACMEPort for a different vendor changes only the wrapper.

### 6. Don't return null
Returning `null` is a contract that says *every caller must remember to null-check forever*. Miss one → NPE in production. Alternatives:

- **Throw an exception** if the missing value is exceptional.
- **Return an empty collection** — callers can loop without guarding.
- **Return a Special Case object** (see rule 8).

```python
# before
employees = get_employees()
if employees is not None:
    for e in employees:
        pay(e)

# after — getEmployees returns [] when there are no employees
for e in get_employees():
    pay(e)
```

> "If you are tempted to return null from a method, consider throwing an exception." — Robert C. Martin

### 7. Don't pass null
Symmetric. If a method doesn't accept null, don't pass it; if the language has non-null types, use them. Defensive `if (arg is None): raise` at the top of every method indicates the contract isn't expressed in the API.

There is no good runtime defense — at best you turn an NPE into a slightly more informative exception. Encode the contract in the type (non-null parameter type, builder, schema) so the caller can't pass null.

### 8. The Special Case pattern
Martin Fowler's PEAA pattern. Instead of `getCustomer()` returning `Customer | null`, return a `MissingCustomer` that responds to the same interface with sensible defaults (zero charges, empty address, "guest" name).

```python
# before — every caller branches
customer = get_customer(id)
if customer is None:
    total = standard_per_diem
else:
    total = customer.charges_this_month()

# after — MissingCustomer.charges_this_month() returns standard_per_diem
total = get_customer(id).charges_this_month()
```

Callers stop branching on the exceptional state because the exceptional state is just another object that behaves correctly.

Null Object is a degenerate Special Case (does nothing). MissingCustomer is the more useful general case (does the right thing for the absent case).

## Audit checklist

For every error-handling site in the diff:

- [ ] Are error codes interleaved with business logic? → exceptions.
- [ ] Are there cascading `throws` clauses up the stack? → unchecked, if the language allows.
- [ ] Does the exception type say what failed? → if it's a generic `Exception` or `RuntimeError`, define a specific type.
- [ ] Does the catch leave the program consistent? → write the catch first, with its post-condition explicit.
- [ ] Are vendor-specific exceptions leaking past the adapter layer? → wrap in a single domain exception.
- [ ] Does the function return null? → throw, return empty, or return Special Case.
- [ ] Does the function accept null? → encode the contract in the type instead.
- [ ] Do callers branch on a "missing" sentinel? → Special Case object.

## Don't fall into

- **Exception-for-flow-control.** Exceptions are for exceptional conditions. "User not found in cache" when the cache is supposed to miss frequently is not exceptional — return `Optional` / `Maybe` / sentinel-Special-Case instead.
- **One exception type per call site.** The point of rule 5 is *fewer* exception types, classified by caller need. Don't create `PortOpenFailure`, `PortReadFailure`, `PortWriteFailure` if every caller treats them identically.
- **Catch-and-swallow.** A bare `except: pass` (or `catch (Exception ignored) {}`) is worse than a return code. At minimum, log; preferably, propagate.
- **Special Case where None is honest.** If the caller genuinely needs to distinguish "no result" from "zero result," a Special Case object that returns zero is wrong. Return `Optional`/`Maybe` or use the type system.

## Connection to the no-comments thesis

A comment like `// this can fail if the connection drops` is a weak version of `throws ConnectionLostException`. The type is checked; the comment isn't. Where Chapter 4 says "improve the code until the comment is redundant," Chapter 7 supplies the mechanism for error-handling comments specifically:

| Comment that wants to be written | Code change that subsumes it |
|---|---|
| `// returns -1 if not found` | Throw `NotFoundError` or return `Optional[T]` |
| `// caller must check for null` | Return Special Case object |
| `// can throw IOError, OSError, or ConnectionError` | Wrap in domain exception; one type out |
| `// must not be called with empty list` | Non-empty list type, or assertion as precondition |
| `// retries 3 times before giving up` | `@retry(times=3)` decorator or `RetryingPort` wrapper |
| `// rolls back the transaction on failure` | The `try-catch-finally` *is* the rollback |
