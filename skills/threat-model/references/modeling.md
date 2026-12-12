# Modeling: what are we building?

The model only has to be good enough to find problems. There is
[no single ideal view](https://www.threatmodelingmanifesto.org/) ("Perfect Representation" is one
of the Manifesto's anti-patterns), so draw a second small diagram rather than one huge one.

## Elements and ASCII notation

Five elements, per
[Microsoft](https://learn.microsoft.com/en-us/archive/msdn-magazine/2006/november/uncover-security-design-flaws-using-the-stride-approach)
and the [OWASP cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#system-modeling).
The ASCII forms are ours.

| Element | What it is | Draw as |
| --- | --- | --- |
| External entity | Person, service or device you don't control | `[Browser]` |
| Process | Code you run that handles data | `(API)` |
| Data store | Database, bucket, file, queue, log, cache, backup | `=Orders DB=` |
| Data flow | Data moving, arrow in the direction it moves | `--F1 login-->` |
| Trust boundary | Where the level of trust changes | `- - - name - - -` |

```
[Customer]          [Stripe]
    |                   |
    | F1 order          | F2 payment webhook
- - | - - - - - - - - - | - - - - - -  internet / our cloud
    v                   v
  (API) ---F3 job---> =Queue= ---> (Worker) ---F4 receipt---> [Email provider]
    |                                 |              (leaves our trust again)
    +-------> =Orders DB= <-----------+
                  |
             (Admin tool)
- - - - - - - - - ^ - - - - - - - - -  app / operators
                  | F5 look up order
            [Support staff]
```

Number flows that cross a boundary. Same-zone flows can go unnumbered unless a threat uses one.

## Is the diagram right?

From [Microsoft's STRIDE article](https://learn.microsoft.com/en-us/archive/msdn-magazine/2006/november/uncover-security-design-flaws-using-the-stride-approach):

- **No magic sources or sinks.** Data that goes in and is never read means a missing reader, and
  that reader is often a person with wide access.
- **No data moves by itself.** A process always sits between a user and a store.
- **Collapse** similar things in the same technology and the same boundary into one box.
- **Treat the far side of a boundary as an external entity**, not as your own code running
  honestly. An attacker doesn't have to use your client or respect your protocol.

Usually missing from design docs *(ours)*: backups, logs and error trackers, admin and support access,
CI and deploy credentials, the vendor's dashboard login, staging with real data, and the way a
user gets back in after losing a device.

## Trust boundaries

A boundary is any place the level of trust changes
([OWASP process](https://owasp.org/www-community/Threat_Modeling_Process), "Data Flow Diagrams").
Look at: internet to server, client to server, tenant to tenant, user to admin, your account to
a vendor's, CI to production, process to the files it parses, and text written by strangers to
anything that acts on it (an interpreter, a shell, an LLM with tools).

For each **entry point** write what level of access it expects (anonymous, user, staff, machine).
Entry points with no stated level are the first place to look.

**Cloud** ([OWASP cheat sheet](https://cheatsheetseries.owasp.org/cheatsheets/Threat_Modeling_Cheat_Sheet.html#cloud-threat-modeling)):
also draw IAM roles and managed services, and note which controls the provider owns and which are yours.

## Following the data

When one kind of data is the whole point (health records, keys, money), follow it instead of the
components. [NIST SP 800-154 (draft), section 4.1](https://csrc.nist.gov/files/pubs/sp/800/154/ipd/docs/sp800_154_draft.pdf#page=16)
asks for, at minimum:

1. Every authorized location: storage, transmission, memory while in use, input, output.
2. How it moves between them.
3. Which of confidentiality, integrity and availability matters most. They are rarely equal.
4. Every person and process allowed to touch it.

## An existing app

No design doc: build the model from what is deployed. Look for route tables, deploy config and
IaC, auth middleware, env var names (never values), third-party SDKs, cron jobs and schema files.

```bash
rg -n "\.(get|post|put|patch|delete|route)\(\s*['\"\`]/|\broute\(" -g '!node_modules' .
rg --files --hidden -g '*.tf' -g 'template.y*ml' -g 'docker-compose*' -g 'wrangler.*' -g '*.service' -g '.github/workflows/*' .
rg -oN "process\.env\b(\.\w+|\[['\"]\w+)?|os\.environ(\.get\(|\[)['\"]\w+|getenv\(['\"]\w+" -g '!node_modules' .
```

The last one prints names only, on purpose: a full line can hold a hardcoded fallback secret. These
are leads: file-based routes, other languages and odd frameworks won't match, so an empty result
doesn't mean there are no entry points.

Stop at components and flows. Where the docs and the deployed shape disagree, model what is
deployed and report the difference.
