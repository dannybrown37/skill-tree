# Break it in a copy

Mutation testing by hand: [put a bug in the code and see whether the tests notice](https://testing.googleblog.com/2021/04/mutation-testing.html).
All green with the bug in place means the mutant [survived](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/).

## The tool

`scripts/test-quality-review` reads commands from stdin and runs them with bash in a fresh copy of the
repo, in the same subfolder you called it from. `--help` lists the options.

- The copy has tracked and new files as they are now, uncommitted changes included. Ignored files stay
  behind, and so do submodules and nested repos.
- `--with node_modules` also copies an ignored path. Copy packages, don't link them: test runners write
  caches inside `node_modules`. `.env` files are left out.
- Links that lead out of the copy are left out and named, so a break can't follow one to the real files.
- `$REPO` is the original, for reading. Exit 4 means a command changed it: tell the user what changed.
- Exit 3 means there was no copy and nothing ran. Then break the code in memory (load the source,
  replace the line, put the module in place before the tests import it), or mark the row **Not run**.
  Say which you did. Not a git repo gives the same exit.

Put all the breaks for one file in one call:

```bash
test-quality-review <<'SH'
run() { echo "== $1"; "$REPO/.venv/bin/python" -m pytest -q -p no:cacheprovider tests/test_fees.py; cp "$REPO/src/fees.py" src/fees.py; }
run baseline
sed -i 's/^def fee.*/&\n    raise RuntimeError("canary")/' src/fees.py; run canary
sed -i 's/>= 5000/> 5000/' src/fees.py; cmp -s src/fees.py "$REPO/src/fees.py" && echo "DID NOT APPLY"; run "limit >"
SH
```

A `sed` that matches nothing leaves the code whole, and the "break" survives. Check that each one applied.
macOS `sed` needs `-i ''`.

## Python and TypeScript

**Python.** Use the project's own interpreter, as above. An editable install points at the **original**
source, so tests can import the unbroken code. The tool sets `PYTHONPATH` to the copy's `src` and root to
prevent that; add other source folders yourself.

**TypeScript.** With `--with node_modules`:

```bash
npx vitest run src/fees.test.ts
npx jest --ci src/fees.test.ts
npx playwright test tests/checkout.spec.ts --retries=0
```

- The tool sets `CI=1`. That and `--ci` stop [Jest](https://jestjs.io/docs/cli#--ci) and
  [Vitest](https://vitest.dev/guide/snapshot.html#ci-behavior) from saving new snapshots, which would
  make a break pass.
- In a monorepo, `node_modules/@scope/pkg` may link back to the original source. The canary shows it.
- Playwright needs its server to run **from the copy**. Check `webServer` and `reuseExistingServer`: a
  dev server already on that port serves the unbroken code. Use a free port.
- Turn retries off. A retried pass hides the red you are looking for.

## Baseline, canary, break

1. **Baseline.** Run unchanged. Red already? Fix the copy's set-up, or report the test as failing.
2. **Canary.** First line of the function under test: `raise RuntimeError("canary")` or
   `throw new Error('canary')`. Expect red with "canary" in the output.
   - Green, and another copy was loaded: print the module path (`print(mod.__file__)`,
     `import.meta.url`) and fix the set-up.
   - Green, and the right copy was loaded: no test runs this code, or something swallows the error.
     That is a finding.
3. **Break**, run, note the count of passed tests, restore, and next.

Run the baseline once more after the last break.

## Which breaks

| Code | Break | Catches |
| --- | --- | --- |
| `if total >= 5000` | `>` | Limit never tested at its own value |
| `if user.is_owner(doc)` | `if True` | Only the allowed path is tested |
| `except Timeout: return retry()` | `raise` | Error path never run |
| `order.save()` | delete the line | Only the return value or a mock is checked |
| `return a, b` | swap, or a constant | Test runs it, checks nothing |
| `for x in items` | `items[:1]` | Only ever tested with one item |
| `await send(x)` | drop the `await` | Order and errors not checked |
| The user's bug | put it back | Why it wasn't caught |

- [One break per line is nearly always enough](https://testing.googleblog.com/2021/04/mutation-testing.html).
- An [equivalent mutant](https://stryker-mutator.io/docs/mutation-testing-elements/equivalent-mutants/)
  changes the code and not what it does, so no test can catch it. Before you report a survivor, name an
  input that gives a different result. Can't? Drop it.
- A syntax error, type error or timeout is [not a survivor and not proof of a good test](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/).
- Red for the wrong reason (a broken import, not an assert) doesn't count as caught. Read the failure.

## A tool instead?

[mutmut](https://mutmut.readthedocs.io/en/latest/) (Python) and
[StrykerJS](https://stryker-mutator.io/docs/stryker-js/getting-started/) (Jest, Vitest) do this in bulk.
Use one if the repo already has it. Otherwise ten chosen breaks answer the question sooner, with
nothing to install. Suggest a tool only for a small, critical module people will keep changing *(ours)*.
