# Sources

Read on 2026-12-22. Linked where each rule is used.

| Source | Used for | Know this |
| --- | --- | --- |
| [Michael Nygard, Documenting Architecture Decisions (2011)](https://www.cognitect.com/blog/2011/11/15/documenting-architecture-decisions) | What counts as significant, the five parts, numbering, one to two pages, keep superseded records | The original. Asks for noun-phrase titles; we prefer a verb that names the choice. Prefers full sentences to bullets; our template uses bullets for options and consequences, as MADR does |
| [Martin Fowler, Architecture Decision Record (2026)](https://martinfowler.com/bliki/ArchitectureDecisionRecord.html) | Accepted records are never changed, list serious alternatives, confidence, what should trigger a rethink | Suggests `doc/adr`. We default to `docs/adr` |
| [MADR template](https://github.com/adr/madr/blob/develop/template/adr-template.md) and [site](https://adr.github.io/madr/) | Considered options, good/bad consequences, file naming | Read from the development branch; 4.0.0 (September 2024) is the latest release the site lists. MADR's own folder is `docs/decisions` |
| [Olaf Zimmermann, How to create ADRs, and how not to](https://ozimmer.ch/practices/2023/04/03/ADRCreation.html) | Anti-patterns: dummy alternative, free lunch coupon, sales pitch, mega-ADR | 2023, updated 2026. We read all the practices and anti-patterns but not the full list of related links |
| [AWS Prescriptive Guidance, ADR process](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/adr-process.html) and [best practices](https://docs.aws.amazon.com/prescriptive-guidance/latest/architectural-decision-records/best-practices.html) | Proposed, accepted, rejected and superseded; keeping the reason for a rejection | Written for teams with review meetings. Skip the ceremony for a solo project |
| [Microsoft Azure Well-Architected, Maintain an ADR](https://learn.microsoft.com/en-us/azure/well-architected/architect-role/architecture-decision-record) | Append-only log, confidence, one record per phase, not a design guide | Uses "ADR" for the whole log and "record" for one entry |

**Used for one detail**: [adr-tools' source](https://github.com/npryce/adr-tools/blob/master/src/_adr_dir)
shows the `.adr-dir` file that names the ADR folder.

**Read, but no rule rests on them**: [Google Cloud's ADR overview](https://docs.cloud.google.com/architecture/architecture-decision-records),
Zimmermann's [definition of done](https://ozimmer.ch/practices/2020/05/22/ADDefinitionOfDone.html),
[significance test](https://ozimmer.ch/practices/2020/09/24/ASRTestECSADecisions.html) and
[ADR review](https://ozimmer.ch/practices/2023/04/05/ADRReview.html), and Spotify's
[When should I write an ADR](https://engineering.atspotify.com/2020/04/when-should-i-write-an-architecture-decision-record).
Spotify answers "almost always". We follow Nygard's list of what is significant, and are
stricter than both Nygard and Microsoft: Microsoft joins "affects structure or quality" and "hard to
reverse" with *or*, we ask for both (or a choice that would puzzle a newcomer). That keeps chat
harvests short.

**Not read**: Zimmermann's Y-statements post on Medium (refused our request).
