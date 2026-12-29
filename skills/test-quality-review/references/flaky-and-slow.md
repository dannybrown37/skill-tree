# Flaky and slow tests

A flaky test [passes and fails on the same code](https://testing.googleblog.com/2017/04/where-do-our-flaky-tests-come-from.html).
Its harm spreads: people [stop trusting red, and ignore the real failures too](https://martinfowler.com/articles/nonDeterminism.html).
It may also be a true bug in the code, such as a race, so find the cause before you blame the test.

## Find the cause by reading, then make it fail on purpose

Repeating a test 100 times proves little if the trigger is midnight. Work out the trigger, then set it.
Run all of this through the tool in SKILL.md ([how](break-it.md)), never in the real folder.

| Cause | Look for | Make it fail | Fix |
| --- | --- | --- | --- |
| **Clock and zone** | `now()`, `today()`, `new Date()`, `time.time()` in test or code | Both `TZ=Pacific/Kiritimati` and `TZ=Etc/GMT+12` (at any hour one of them is on another date than UTC), a clock set to 23:59 or month end | [Pass the clock in, or freeze it](https://martinfowler.com/articles/nonDeterminism.html#Time): `vi.useFakeTimers()`, Playwright's `page.clock` |
| **Order and shared state** | Module globals, singletons, class attributes, wide-scope fixtures, `os.environ`, one database | Run it alone; then the file in reverse or shuffled | [Build the state fresh for each test](https://martinfowler.com/articles/nonDeterminism.html#LackOfIsolation); `monkeypatch`, `tmp_path` |
| **Sleeps** | `sleep`, `setTimeout`, `waitForTimeout` | Slow the thing it waits for past the sleep | [Wait for the event, or poll with a time limit](https://martinfowler.com/articles/nonDeterminism.html#AsynchronousBehavior); in Playwright [never `waitForTimeout`](https://playwright.dev/docs/api/class-page#page-wait-for-timeout) |
| **Network** | Real hostnames, no stub | Run with the network off | A fake or stub, or `page.route`; [don't test sites you don't control](https://playwright.dev/docs/best-practices#avoid-testing-third-party-dependencies) |
| **Randomness and order of results** | Unseeded random, uuid, set order, SQL with no `ORDER BY` | Several seeds | Seed it, sort it, or assert on what is stable |
| **Floats and tight timing** | `== 0.3`, `elapsed < 0.1` | Load the machine a little | [`pytest.approx`](https://docs.pytest.org/en/stable/explanation/flaky.html#overly-strict-assertion), `toBeCloseTo`; don't time it in a unit test |
| **Parallel workers** | Fixed ports, fixed file names, one shared account | Run with many workers, then one | A port, folder and user per worker |

Order commands: `pytest path::test_b path::test_a` runs in the order given;
[pytest-randomly](https://github.com/pytest-dev/pytest-randomly) and
[pytest-reverse or random-order plugins](https://docs.pytest.org/en/stable/explanation/flaky.html#plugins) if already installed;
[`vitest --sequence.shuffle`](https://vitest.dev/config/sequence.html#sequence-shuffle);
[`jest --randomize`](https://jestjs.io/docs/cli#--randomize). Keep the seed that failed.

## Say how sure you are

- **Flaky, shown**: you made it fail, with the command and the count (3 of 20).
- **Flaky by reading**: the trigger is in the code but you couldn't set it. Say what would.
- **Not proven**: 20 or more runs, alone and shuffled, all green, and no cause in the code. Ask for a
  failed log. Never answer "not flaky" from green runs alone.

A test that fails **every** time is broken, not flaky: hand it to `skill-tree:debug-ci` or fix it.

## Retries and quarantine

A retry [only puts off the root cause](https://abseil.io/resources/swe-book/html/ch11.html#large_tests).
It is acceptable for browser tests while someone fixes the cause, if flaky results are reported and not
hidden. If a test can't be fixed today, [quarantine it with a limit on count or time](https://martinfowler.com/articles/nonDeterminism.html#Quarantine).
If another test covers the same thing, delete it.

## Slow suites

Measure first: `pytest --durations=10`, `vitest run --reporter=verbose`, `jest --verbose`. Usual causes, by
how often they pay off *(ours)*:

1. [Sleeps](https://abseil.io/resources/swe-book/html/ch11.html#the_pitfalls_of_a_large_test_suite) and real timeouts. Use fake timers or poll.
2. Heavy set-up done for each test that could be done once and not changed, such as a migrated database
   copied or rolled back per test.
3. A browser or a whole app started to check one rule. Move the rule's cases down a size.
4. Many near-identical end-to-end tests. Keep one per journey.

Slow is a finding only when it stops people running the tests. A 20-second suite is fine.
