# Writing without blame

[You can't "fix" people, but you can fix systems](https://sre.google/sre-book/postmortem-culture/).
Blame also costs you facts: people who expect it stop telling you what happened.

Assume that everyone [did the right thing with the information they had](https://sre.google/sre-book/postmortem-culture/).
Then ask what that information was.

## Rewrite, don't delete

A blaming sentence often hides a real cause. Keep the fact and move the subject from the person to
the system. The examples are invented.

| Blaming | Blame-free | What it uncovered |
| --- | --- | --- |
| "Sam dropped the wrong table." | "The clean-up command ran against production. Both terminals look the same, and the command doesn't ask." | No guard on the command |
| "QA missed it." | "The test data has no orders in another currency, so the tests passed." | A gap in the test data |
| "The on-call ignored the alert for 40 minutes." | "The alert went to a channel with about 200 alerts a day. It was seen after 40 minutes." | Alert noise |
| "They should have checked the dashboard." | "The dashboard shows averages, which looked normal." | A signal that hid the problem |
| "Careless deploy on a Friday." | "The deploy went out Friday 16:50. A rollback takes 30 minutes by hand." | A slow rollback |
| "Human error." | Whatever made the slip easy, and whatever let it reach users. | Two causes, not one |

Only write a right-hand sentence the evidence supports. If you don't know what made it easy, write
`Missing: what the engineer saw at that point`. An invented excuse is as wrong as an invented fault.

## Rules

- **Roles, not names**: "the on-call engineer", "a reviewer", "the person deploying". No handles, no
  initials, no "@". Praise goes to roles too, so the file reads the same way throughout *(ours)*.
- On a team of two, a role still points at one person. Make the system the subject: "the migration
  ran twice", not "the backend developer ran it twice" *(ours)*.
- **A team, a supplier or a past author can be blamed too.** "Bad legacy code" is blame.
- **No [should have](https://www.kitchensoap.com/2014/11/14/the-infinite-hows-or-the-dangers-of-the-five-whys/)**,
  "failed to", "forgot", "careless", "obviously", "simply". They describe something that didn't
  happen. Say what did, and what it looked like at the time.
- **[No drama](https://sre.google/workbook/postmortem-culture/)**: a number, not "a disaster".
- **Blame-free is not fact-free.** "A deploy went out with a failing test" stays in. So does a
  decision, with the reasons people had for it.

## Questions that get to the system

Ask [how and what](https://www.kitchensoap.com/2014/11/14/the-infinite-hows-or-the-dangers-of-the-five-whys/);
"why did you" makes people defend themselves.

- What did it look like from where you sat? What did you expect to happen?
- How does this normally go right?
- What made this the sensible thing to do at that moment?
- [Could a new hire, or someone tired at 4 a.m., do the same tomorrow?](https://www.usenix.org/system/files/login/articles/login_spring17_09_lunney.pdf)
  What would stop them?

## When the user wants a name in it

Leave it out and say so in one line: names make the next person hide things. The role says all the
reader needs. If there is a conduct problem, that is a talk for a manager, not this file *(ours)*.
