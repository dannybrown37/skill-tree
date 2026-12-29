# Tests that prove little

Each entry: how it looks, what to do. Prove it with [break-it](break-it.md) before you report it.

## It can't fail

```python
def test_total():
    total(cart)                       # no assert: only proves it doesn't raise

assert (result == 5, "wrong total")   # a tuple, always true; pytest only warns

with pytest.raises(ValueError):
    parse("bad")
    assert log.count == 1             # never runs: parse already raised

for row in rows: assert row.ok        # rows is empty
```

```ts
try { await pay(card) } catch (e) { expect(e.code).toBe('declined') }  // passes when nothing throws
expect(user.isAdmin)                                                   // no matcher
expect(await page.getByText('Saved').isVisible()).toBe(true)           // looks once, doesn't wait
```

- Fix the `try`: `await expect(pay(card)).rejects.toMatchObject({ code: 'declined' })`. For checks in
  callbacks, [`expect.assertions(n)`](https://jestjs.io/docs/expect#expectassertionsnumber).
- Missing `await` before `.resolves` / `.rejects`: [current Vitest fails the test](https://vitest.dev/api/expect.html#rejects).
  Jest can mark the test passed and let the error land later or nowhere. Check the installed version.
- Playwright: [await a web-first assertion](https://playwright.dev/docs/best-practices#use-web-first-assertions),
  `await expect(page.getByText('Saved')).toBeVisible()`.
- `pytest.raises(Exception)` passes on a typo in the test. Name the exact error, and add
  [`match=`](https://docs.pytest.org/en/stable/how-to/assert.html#matching-exception-messages) when
  several causes raise the same type.
- `toBeTruthy()`, `is not None`, `len(x) > 0` on a value you could state exactly: state it.
- Skipped tests, a stray `.only`, and names the runner doesn't collect pass by not running. Compare the
  collected count with the files (`pytest --collect-only -q`, `vitest list`).

A test with no assert is fine when "doesn't raise" is the promise. It should say so in its name.

## It checks the double, or itself

```python
api.get_price.return_value = 10
assert api.get_price("tea") == 10              # tests the mock

assert total(cart) == sum(i.price for i in cart) * 1.2   # the code again, same bug included
```

- A test that [restates the code is a change detector: it catches no defects and breaks on every
  edit](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html). Rewrite or delete it.
- Write the expected value out by hand: `== 24.00`. [Logic in a test hides bugs](https://abseil.io/resources/swe-book/html/ch12.html#donapostrophet_put_logic_in_tests).
- Patching part of the thing under test means the patched part is untested. Move the seam outward.
- A mock can't tell you [the call did the right thing](https://abseil.io/resources/swe-book/html/ch13.html#prefer_state_testing_over_interaction_t),
  only that it was made. Prefer, in order: the real thing if fast and steady, a fake, then a stub.
- A mock keeps passing [after the real API changes](https://docs.python.org/3/library/unittest.mock.html#autospeccing).
  Use `create_autospec` or `patch(..., autospec=True)`; in TypeScript, type the mock from the real module.
- A mock may lie about the real thing: [the author of the test guessed how it behaves](https://abseil.io/resources/swe-book/html/ch14.html).
  Compare the stubbed reply with the provider's docs or a recorded one.
- Mocks are right for a call that changes the outside world, for errors you can't cause any other way,
  and when [the number of calls matters](https://abseil.io/resources/swe-book/html/ch13.html#when_is_interaction_testing_appropriate) (a cache, a charge).

## It is tied to internals

Rename a private helper in the copy, behaviour unchanged. Tests that go red are tied to internals.

- Test [through the public API, as a caller would](https://abseil.io/resources/swe-book/html/ch12.html#test_via_public_apis).
- UI: [the more a test resembles real use, the more confidence it gives](https://testing-library.com/docs/guiding-principles).
  Find elements [by role, then label or text, with test ids last](https://testing-library.com/docs/queries/about#priority),
  not by class or DOM path. Don't assert on component state.
- Leave it alone if the inner part is a real unit with its own rules, such as a parser.

## Snapshots

- Good for small, stable, reviewed output. [Keep them short, treat them as code, and keep dates and ids
  out](https://jestjs.io/docs/snapshot-testing#best-practices).
- A snapshot records what the code did, not what it should do. If it holds a bug, the test guards the bug.
- Signs of abuse: hundreds of lines, one per component, and commits that update many `.snap` files with
  no word on why (`git log --stat -- '*.snap'`).
- Fix: assert the two or three facts that matter, and delete the snapshot.

## A failure tells you nothing

- [Someone should be able to diagnose it from the message alone](https://abseil.io/resources/swe-book/html/ch12.html#write_clear_failure_messages):
  wanted, got, and with what input.
- `assert is_valid(x)` prints a bare false. Compare values: `assert errors(x) == []`.
- A test named `test_process_2`, or one test checking six behaviours: name and split
  [by behaviour](https://abseil.io/resources/swe-book/html/ch12.html#test_behaviorscomma_not_methods).
  Use `parametrize` or `test.each` over a loop, so each case fails by name.
- The value that matters sits in a distant fixture: bring it into the test.

This is low severity unless people already misread failures.
