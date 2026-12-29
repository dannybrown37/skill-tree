# Break it in a copy

Mutation testing by hand: [put a bug in the code and see whether the tests notice](https://testing.googleblog.com/2021/04/mutation-testing.html).
All green with the bug in place means the mutant [survived](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/).

## Make the copy

From the repo root. This takes tracked and new files as they are now, uncommitted changes included, and
leaves out ignored files such as `.env`. It writes nothing to the repo.

```bash
root="$PWD"
copy="$(mktemp -d /tmp/test-quality.XXXXXX)"
git ls-files -coz --exclude-standard |
  while IFS= read -r -d '' f; do if [ -e "$f" ] || [ -L "$f" ]; then printf '%s\0' "$f"; fi; done |
  tar --null -T - -cf - | tar -xf - -C "$copy"
```

Shell variables may not last between tool calls: note the real path and use it. Not a git repo: copy
only the source, tests and config folders. If a test needs an ignored file, copy that one file, never
`.env` or credentials. A git worktree also works, but it writes to `.git` and misses uncommitted work.

## Run in the copy

**Python.** Use the project's own interpreter, from inside the copy, with the copy's code first:

```bash
cd "$copy" && PYTHONDONTWRITEBYTECODE=1 PYTHONPATH="$copy/src:$copy" \
  "$root/.venv/bin/python" -m pytest -q -p no:cacheprovider tests/test_fees.py
```

An editable install points at the **original** source. Without `PYTHONPATH` the tests import the
unbroken code and every break "survives". `uv run` in the copy builds a new environment there; that is
safe but may need the network.

**TypeScript.** Copy the packages, don't link them; test runners write caches inside `node_modules`:

```bash
cp -a "$root/node_modules" "$copy/" && cd "$copy"
CI=1 npx vitest run src/fees.test.ts     # not watch mode
npx jest --ci src/fees.test.ts
CI=1 npx playwright test tests/checkout.spec.ts --retries=0
```

- In a monorepo, `node_modules/@scope/pkg` may link back to the original source. The canary shows it.
- `CI=1` and `--ci` stop [Jest](https://jestjs.io/docs/cli#--ci) and
  [Vitest](https://vitest.dev/guide/snapshot.html#ci-behavior) from saving new snapshots, which would
  make a break pass.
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
3. **Break**, run, note the count of passed tests, restore from `$root`, and next.

Restore with `cp "$root/src/fees.py" "$copy/src/fees.py"`. After the last one, run the baseline once
more, then `rm -rf` the copy. Check `git status` in the repo looks as it did before you started.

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
