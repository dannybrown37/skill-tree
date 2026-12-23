# Sources

Fetched on 2026-12-22. "Part" means only the sections used here were read. Linked where each rule
is used.

| Source | Used for | Know this |
| --- | --- | --- |
| [Software Engineering at Google, ch. 15 "Deprecation"](https://abseil.io/resources/swe-book/html/ch15.html) (Hyrum Wright) | When to deprecate, advisory vs compulsory, owners, discovery, warnings, planned outages, backsliding | Written for one company with one repo and wide visibility. Says itself that it covers internal systems, not end-user products |
| [Hyrum's Law](https://www.hyrumslaw.com/) | Users depend on what they can see, not on the contract | An observation, not a study |
| [Will Larson, "Migrations: the sole scalable fix to tech debt"](https://lethain.com/migrations/) | Derisk, enable, finish; stop new use first; do the long tail yourself | 2018, one engineer's experience at large companies |
| [Parallel Change](https://martinfowler.com/bliki/ParallelChange.html) (Danilo Sato) and [Strangler Fig](https://martinfowler.com/bliki/StranglerFigApplication.html) (Martin Fowler) | Migration paths | 2014 and 2024 |
| [Kubernetes Deprecation Policy](https://kubernetes.io/docs/reference/deprecation-policy/) | Waiting times, no less stable replacement, usage metric | Living document. Other periods apply to beta and to admin tools |
| [PEP 387](https://peps.python.org/pep-0387/) | Two-year minimum, five preferred, soft deprecation | Policy for Python itself, not for every Python package |
| [SemVer](https://semver.org/#how-should-i-handle-deprecating-functionality) | One minor release with the notice, then a major | |
| [RFC 9745](https://www.rfc-editor.org/rfc/rfc9745.html) `Deprecation` and [RFC 8594](https://www.rfc-editor.org/rfc/rfc8594.html) `Sunset` | HTTP headers | Part. Both are hints. RFC 9745's own Sunset example ends in "UTC"; the HTTP date format needs "GMT" |
| [RFC 9110 §15.5.11](https://www.rfc-editor.org/rfc/rfc9110.html#section-15.5.11) | `410 Gone` | Part |
| [Python `warnings`](https://docs.python.org/3/library/warnings.html) | `DeprecationWarning` is hidden by default | Part |
| [npm: deprecating](https://docs.npmjs.com/deprecating-and-undeprecating-packages-or-package-versions) and [unpublish policy](https://docs.npmjs.com/policies/unpublish) | Deprecate, don't unpublish | |
| [PEP 592](https://peps.python.org/pep-0592/) (yank) and [PyPI archival](https://blog.pypi.org/posts/2025-01-30-archival/) | Retiring Python packages | PEP 592: part |
| GitHub docs: [archiving](https://docs.github.com/en/repositories/archiving-a-github-repository/archiving-repositories), [deleting](https://docs.github.com/en/repositories/creating-and-managing-repositories/deleting-a-repository), [restoring](https://docs.github.com/en/repositories/creating-and-managing-repositories/restoring-a-deleted-repository), [code search](https://docs.github.com/en/search-github/github-code-search/about-github-code-search), [traffic](https://docs.github.com/en/repositories/viewing-activity-and-data-for-your-repository/viewing-traffic-to-a-repository), [dependents](https://docs.github.com/en/code-security/how-tos/secure-your-supply-chain/secure-your-dependencies/explore-dependencies) | Retiring a repo, limits of search | Code search and dependents: part. Limits change; check before you rely on one |
| [GitHub: password removal for Git](https://github.blog/security/application-security/token-authentication-requirements-for-git-operations/) | A real brownout schedule | 2020 announcement, for a very large public service |
| [AWS IAM last accessed information](https://docs.aws.amazon.com/IAM/latest/UserGuide/access_policies_last-accessed.html) | Which roles still use a service | Part |

**Not checked**: legal retention periods, contract notice periods, and app store or hardware product
withdrawal. Send those questions to the owner.
