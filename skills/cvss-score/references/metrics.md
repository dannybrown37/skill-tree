# Picking each metric

Quotes and rules come from FIRST's [v4.0 specification](https://www.first.org/cvss/v4.0/specification-document),
[user guide](https://www.first.org/cvss/v4.0/user-guide) and [FAQ](https://www.first.org/cvss/v4.0/faq), or the
[v3.1 specification](https://www.first.org/cvss/v3.1/specification-document) and
[user guide](https://www.first.org/cvss/v3.1/user-guide). *(ours)* marks a rule with no outside source.

Two assumptions sit under every base metric: the attacker knows the system well, and it is set up in the
way that makes the hole work. "Only if feature X is on" doesn't lower the score. Say it in the text.

## How the attacker gets in (v4.0)

| Metric | Ask | Answers |
| --- | --- | --- |
| `AV` Attack Vector | From where can they reach the vulnerable code? | `N` over a routed network. `A` same local network, Bluetooth, or a closed admin network. `L` a login, a shell, or a file someone opens. `P` hands on the device |
| `AC` Attack Complexity | Must they beat a defence built to stop attacks, or get a secret for each target? | `L` no. `H` yes, such as ASLR or a per-target key |
| `AT` Attack Requirements | Must something outside their control line up? | `N` no. `P` a race to win, or a place on the network path |
| `PR` Privileges Required | What access do they need before the attack? | `N` none. `L` an ordinary user. `H` an admin |
| `UI` User Interaction | Must another person do something? | `N` no. `P` normal use, such as visiting a page with a stored script. `A` a deliberate step: clicking a crafted link, opening or importing a file |

Traps:

- **A file the user opens.** Malicious content that a separate program reads later is `AV:L`, even when it
  came by mail or from a website. If the vulnerable program itself receives it from the network, as a
  browser or an upload handler does, it is `AV:N`.
- **Self sign-up.** v4.0 says accounts people make for themselves are generally not a privilege
  requirement. Use `PR:N` when anyone can sign up with no approval, invite or payment check, and show
  `PR:L` with `--try`. v3.1 doesn't cover this; we read it the same way *(ours)*.
- **Hard-coded and unchanged default passwords** are `PR:N`.
- **`AC` is not effort or luck.** Needing many tries, or knowing the API, is still `AC:L`. An id that can't
  be guessed (a random UUID) counts only if the attacker has no way to get it.
- **`AT` is not configuration.** An unusual setting that must be on doesn't make it `P`.
- **Cross-site scripting**: reflected is `UI:A`, stored is `UI:P`. The app is the vulnerable system and
  the victim's browser is the other system, so the harm often sits in `SC`/`SI`.
- **Cross-site request forgery**: `P` if the bait sits on a site the victim uses anyway, `A` if they must
  follow a link. The attacker needs no account: `PR:N`.

## What they gain (v4.0)

`VC/VI/VA` is harm to the vulnerable system. `SC/SI/SA` is harm to any other system.

| Answer | Confidentiality | Integrity | Availability |
| --- | --- | --- | --- |
| `H` | All data, or some that does direct, serious harm (an admin password) | Can change anything, or something that does direct, serious harm | Fully down, or a part whose loss does direct, serious harm |
| `L` | Some data, without control over what | Some changes, without control or serious effect | Slower or patchy, not denied |
| `N` | None | None | None |

- **Count only what is gained.** Someone who could already read and now can write scores integrity only.
- **Stop at what the evidence shows.** A leaked admin password over the network is confidentiality; add
  the rest only if the attacker can also use it there.
- **Deleting data is integrity.** Availability is whether the service runs.
- **One user's record or everybody's?** Reading any record by changing an id gives control over what is
  read, so it is usually `VC:H`. A leak of one harmless field is `L`.
- **Which system?** Parts that exist only to serve the app (its own database) belong to the app. SQL
  injection there has no `SC/SI/SA`. A virtual machine escape, or a web app that gives up its host's other
  files, does.
- **Nothing in all six rows** scores 0.0. Then it isn't a scorable hole.

## v3.1 differences

- **`AC:H`** also covers what v4.0 calls `AT:P`: races and being on the network path.
- **`UI`** is only `N` or `R`. Visiting a page with a stored script counts as `R` in FIRST's examples.
- **`S` Scope** is `C` when the harm crosses into something run by a different security authority: script in
  the victim's browser, VM to host. It stays `U` for an app and its own database, for a crashed server's
  users, and for a PDF reader that runs with the user's own rights.
- **`C/I/A`** describes the one component that suffers most, not the sum of both.
- v3.1 names its scores Base, Temporal and Environmental. `CVSS-B` and the rest are v4.0 names.

## Libraries, chains, several versions

- **Library alone**: assume the reasonable worst use and write the assumption down. An image parser is
  `AV:N`, because programs feed it uploads.
- **Library in this app**: answer again for how the app calls it. If the app never reaches the broken
  function, FIRST's guide gives that app a score of 0. Prove "never reaches" with a search of the code.
- **Chain**: list each hole with its own score first. The chain's vector then takes the easiest way in and
  the worst impact, as long as each step really opens the next.
- **Different scores for different versions** are fine if each says what it covers. If only one is given,
  use the highest.

## Changing version

There is no exact conversion. v4.0 asks things v3.1 never recorded (`AT`, passive or active interaction,
two systems instead of Scope), and the numbers come from different methods. Score the hole again:

1. Copy `AV` and `PR`, then check them against v4.0's wording.
2. `AC:H` in v3.1: find out which reason. A defence to beat stays `AC:H`; a race or network position is
   `AC:L/AT:P`.
3. `UI:R`: choose `P` or `A` from how the attack works.
4. `S:U`: put `C/I/A` into `VC/VI/VA`. `S:C`: decide which system each harm belongs to.
5. If only the old vector is left, steps 2 to 4 can't be settled: name what is missing and show both ways.

From v4.0 back to v3.1, FIRST offers [a rough recipe](https://www.first.org/cvss/v4.0/faq#How-can-CVSS-v3-1-vectors-be-derived-from-v4-0-vectors).
Even so, check the result against the hole. CVSS 3.0 has the same metrics as 3.1: check the answers, then
score as 3.1.

**v2, to explain only**: `AV:N/A/L` as now; `AC:L/M/H`; `Au` is how many times the attacker must log in
(`N`, `S`, `M`); `C/I/A` are `N`one, `P`artial, `C`omplete.
See [the v2 guide](https://www.first.org/cvss/v2/guide).

## Where scorers disagree

In [a survey of 196 CVSS users](https://arxiv.org/abs/2308.15259) (v3.1), stored cross-site scripting
split 58% `UI:R` to the rest `UI:N`, Scope split about 60/40 on every hole tested, and Attack Vector varied
for drive-by downloads and network-position attacks. If one of these decides the band, name it under **Least certain**.
