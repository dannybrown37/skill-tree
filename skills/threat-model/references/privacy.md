# Privacy threats: LINDDUN

Use when the system holds data about people, including people who never signed up (contacts,
photos, message senders). It uses
[the same diagram as STRIDE](https://linddun.org/), so do both in one pass.

STRIDE asks whether the *wrong* person gets data. LINDDUN also asks whether the *right* system
should have it at all.

The seven types and their meanings are from [LINDDUN](https://linddun.org/threat-types/). The
design questions are ours.

| Type | Meaning | Ask of the design |
| --- | --- | --- |
| **L**inking | Joining data items or actions to learn more about someone | Do a stable id, IP or device print let two "anonymous" records be joined? |
| **I**dentifying | Learning who someone is, by leak or deduction | Is "anonymised" data still unique (small group, exact location, free text)? |
| **N**on-repudiation | Being able to pin an action on a person | Do logs, receipts or metadata remove deniability someone needs? |
| **D**etecting | Seeing that someone is involved without reading the data | Does an error, a notification or traffic reveal that an account or record exists? |
| **D**ata disclosure | Collecting, storing, processing or sharing too much | Could this field, its precision, its retention or this recipient be dropped? |
| **U**nawareness and unintervenability | People aren't told, or can't see, fix or delete | How does a person find out, export and delete, including in backups and at vendors? |
| **N**on-compliance | Straying from law, policy and good data practice | Is there a stated reason, retention time and deletion path for each type of data? |

Walk each flow three ways, as
[LINDDUN PRO](https://linddun.org/instructions-for-pro/) does: the **source** (what does sharing
it reveal?), the **flow** (what does the metadata reveal?), and the **destination** (what will the
receiver keep or combine?).

Pulls both ways: STRIDE wants an audit trail (repudiation), LINDDUN warns about one
(non-repudiation). Usual answer *(ours)*: log the action and an internal id, keep it a fixed time, leave the
content out. Say so when a design has to choose.

Risk is judged by likelihood and impact, where impact includes
[how many people, and how sensitive the data is](https://linddun.org/instructions-for-pro/).

The best privacy fix is usually to remove: don't collect it, round it, shorten retention, keep it
on the device, or send the vendor less.

**Limit**: this finds design problems. Whether something is lawful under GDPR, HIPAA or a local
law is a question for a lawyer or a data protection officer; list it under open questions and
don't rule on it.
