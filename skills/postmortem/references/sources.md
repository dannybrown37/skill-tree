# Sources

Read on 2026-12-28. Linked where each rule is used.

| Source | Used for | Know this |
| --- | --- | --- |
| [Google SRE book, Postmortem Culture](https://sre.google/sre-book/postmortem-culture/) (2016) | When to write one, assume good intent, review | Triggers are written for large services |
| [Google SRE book, Example Postmortem](https://sre.google/sre-book/example-postmortem/) (2016) | The parts, "where we got lucky", action types | An invented incident. It uses people's names |
| [Google SRE Workbook, Postmortem Culture](https://sre.google/workbook/postmortem-culture/) (2018) | Bad and good example side by side: vague actions, drama, estimates | The good example is real, with names and numbers changed |
| [Lunney, Lueder and Beyer, Postmortem Action Items](https://www.usenix.org/system/files/login/articles/login_spring17_09_lunney.pdf) (;login:, 2017) | Actionable, specific, bounded; priority by risk left; similar incidents | By Google authors. We merge its six action types into three |
| [John Allspaw, Each necessary, but only jointly sufficient](https://www.kitchensoap.com/2012/02/10/each-necessary-but-only-jointly-sufficient/) (2012) | Several causes | Builds on Richard Cook |
| [John Allspaw, The Infinite Hows](https://www.kitchensoap.com/2014/11/14/the-infinite-hows-or-the-dangers-of-the-five-whys/) (2014) | Ask how, not why; "human error" is a starting point | An argument against the five whys |
| [Etsy, Debriefing Facilitation Guide](https://github.com/etsy/DebriefingFacilitationGuide) (2016) | Learning before fixing, the "dashboard trap" | About running the meeting, not writing the file. We read the introduction, the preparation chapter and parts of the one on questions |
| [PagerDuty, Postmortem guide](https://postmortems.pagerduty.com/how_to_write/writing/) and [The Blameless Postmortem](https://postmortems.pagerduty.com/culture/blameless/) | Forward timeline, a source per line, impact, roles | Assumes a commander, a meeting and severity levels. Skip those on a small team |
| [AWS, Why you should develop a correction of error](https://aws.amazon.com/blogs/mt/why-you-should-develop-a-correction-of-error-coe/) (2022) | Stop the harm first, time zones, gaps in the timeline, summary last | Names the five whys as Amazon's method |

**Not read**: Etsy's 2012 post [Blameless PostMortems and a Just Culture](https://www.etsy.com/codeascraft/blameless-postmortems)
refused our request. We used Allspaw's own site and Etsy's guide instead.

## Where they disagree

| Question | They say | We follow |
| --- | --- | --- |
| One root cause? | AWS digs to the root cause with five whys. Google writes "root causes". Allspaw and PagerDuty say there is no single one | **Allspaw and PagerDuty.** One cause gives one fix, and hides why it spread or took long to see |
| Names? | Google's example names people, for actions and in the timeline. PagerDuty makes them anonymous | **PagerDuty.** The file is shared widely and kept for years. The ticket can hold the owner's name |
| Must it have actions? | The Workbook calls one without actions ineffective. Etsy says learning is the goal and actions are optional | **In between.** Aim for a few strong ones. None is allowed, with the reason written down |
| Due dates? | [AWS wants a due date on each action](https://aws.amazon.com/blogs/mt/creating-a-correction-of-errors-document/). Google's examples have none | **AWS**, but `to decide` when nobody gave one |
| More monitoring? | Google asks for detection actions. Etsy warns against one more dashboard | **Both.** An alert on what users feel, for a whole class of failures, not a new graph |
