# Sources

Read on 2026-12-22. Linked where each rule is used.

| Source | Used for | Know this |
| --- | --- | --- |
| [Design Docs at Google](https://www.industrialempathy.com/posts/design-docs-at-google/) (Malte Ubl) | Shape of the doc, non-goals, alternatives, length, when not to write one | One engineer's account, not an official Google page. Its sweet spot for larger projects is 10-20 pages; we use its "mini design doc" |
| [Software Engineering at Google, ch. 10](https://abseil.io/resources/swe-book/html/ch10.html#design_docs) (O'Reilly) | Trade-offs, strong and weak points, security and privacy in every design | Only the Design Docs section and the parts on audience were read closely |
| [Rust RFC template](https://github.com/rust-lang/rfcs/blob/master/0000-template.md) | Motivation, drawbacks, impact of not doing it, unresolved questions | Living document, written for a language with many outside users |
| [Kubernetes KEP template](https://github.com/kubernetes/enhancements/blob/master/keps/NNNN-kep-template/README.md) | Goals you can check, version skew, rollback questions | Living document. Far heavier than one page: borrow the questions, not the form |
| [PEP 1](https://peps.python.org/pep-0001/) | Recording rejected ideas | Only "What belongs in a successful PEP?" was used |
| [Amazon 2016 shareholder letter](https://www.aboutamazon.com/news/company-news/2016-letter-to-shareholders) | Two-way doors | Only the passage on decisions was read. It points to the 2015 letter for detail, which we could not open |
| [Ensuring rollback safety during deployments](https://builder.aws.com/content/3F04j2yRAAMBuPSPs50xwXZqg01/ensuring-rollback-safety-during-deployments) (Amazon Builders' Library) | Prepare, then activate | From 2019. Moved here from aws.amazon.com/builders-library |
| [Parallel Change](https://martinfowler.com/bliki/ParallelChange.html) (Danilo Sato) | Expand, migrate, contract | From 2014 |
| [SRE Workbook, ch. 16: Canarying Releases](https://sre.google/workbook/canarying-releases/) | Small share first, compare, then go on | Assumes enough traffic to compare. Skimmed for the definition and the choice of size and metrics |
| [SRE Book, Launch Coordination Checklist](https://sre.google/sre-book/launch-checklist/) | Failure questions | Google's list from about 2005 |

**Not used**: HashiCorp's RFC template (the site blocks automated readers) and Oxide's RFD 1
(read in part; it is about the review process, not what goes on the page).
