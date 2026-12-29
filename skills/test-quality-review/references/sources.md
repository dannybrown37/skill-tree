# Sources

Read in December 2026. Re-check a page before relying on a number from it.

| Source | Used for |
| --- | --- |
| [Software Engineering at Google, ch. 11 Testing Overview](https://abseil.io/resources/swe-book/html/ch11.html) | Size and scope, flaky costs, coverage, slow suites |
| [ch. 12 Unit Testing](https://abseil.io/resources/swe-book/html/ch12.html) | Brittle tests, public APIs, behaviours, failure messages |
| [ch. 13 Test Doubles](https://abseil.io/resources/swe-book/html/ch13.html) | Real, fake, stub, mock; when to check calls |
| [ch. 14 Larger Testing](https://abseil.io/resources/swe-book/html/ch14.html) (only "Unfaithful doubles") | Mocks that drift from the real thing |
| Google Testing Blog: [change-detector tests](https://testing.googleblog.com/2015/01/testing-on-toilet-change-detector-tests.html), [mutation testing](https://testing.googleblog.com/2021/04/mutation-testing.html), [coverage](https://testing.googleblog.com/2020/08/code-coverage-best-practices.html), [test sizes](https://testing.googleblog.com/2010/12/test-sizes.html), [flaky tests 2016](https://testing.googleblog.com/2016/05/flaky-tests-at-google-and-how-we.html) and [2017](https://testing.googleblog.com/2017/04/where-do-our-flaky-tests-come-from.html) | As named |
| Martin Fowler: [non-determinism](https://martinfowler.com/articles/nonDeterminism.html), [coverage](https://martinfowler.com/bliki/TestCoverage.html), [pyramid](https://martinfowler.com/bliki/TestPyramid.html), [test shapes](https://martinfowler.com/articles/2021-test-shapes.html), [Mocks Aren't Stubs](https://martinfowler.com/articles/mocksArentStubs.html) (in part) | As named |
| [Test Desiderata](https://testdesiderata.com/), Kent Beck and Kelly Sutton | What makes a test worth having |
| [Playwright best practices](https://playwright.dev/docs/best-practices), [Testing Library principles](https://testing-library.com/docs/guiding-principles), [pytest on flaky tests](https://docs.pytest.org/en/stable/explanation/flaky.html) | Tool advice |
| Stryker on [mutant states](https://stryker-mutator.io/docs/mutation-testing-elements/mutant-states-and-metrics/) and [equivalent mutants](https://stryker-mutator.io/docs/mutation-testing-elements/equivalent-mutants/), [mutmut](https://mutmut.readthedocs.io/en/latest/) | Mutation terms and tools |

Only the linked sections of the Jest, Vitest, Playwright, pytest, Testing Library and `unittest.mock`
reference pages were read. Kent Beck's original essay on Medium refused the request, so it is not cited; the
Test Desiderata site carries his list.

Tried, not only read (December 2026: pytest on Python 3.11 and 3.14, Vitest 5, Jest): the always-true
tuple, the unawaited `.rejects`, and an editable install that loads the original source from a copy.

## Where they disagree, and what we follow

| Question | Views | We follow |
| --- | --- | --- |
| Mocks | Google prefers real things and fakes. Fowler sets out [both schools](https://martinfowler.com/articles/mocksArentStubs.html#SoShouldIBeAClassicistOrAMockist) and prefers the classic one, while respecting the other | Google: check results first. A mock-heavy style is a finding only when a break survives or a harmless change goes red |
| Mix of tests | Google aims near 80/15/5. Others want mostly integration tests; Fowler thinks the gap is largely wording | No ratio. The smallest test that can show the bug |
| Coverage | Google calls low coverage a clear warning, offers levels, and favours gates. Fowler finds the number of little use beyond finding gaps | Both agree it finds gaps and can't show quality. We use it only for that |
| Retries | pytest lists rerun plugins as a help; Google says reruns only delay the fix | Fix the cause; retry as a stopgap |
| Mutation score | Stryker reports a score, higher is better. Google shows single survivors in review and drops the score | Google: a few chosen breaks, no score |
