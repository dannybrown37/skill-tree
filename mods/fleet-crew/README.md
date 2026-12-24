# fleet-crew

A Claude Code mod: your [fleet](https://github.com/dannybrown37/dotfiles/blob/main/docs/fleet.md)
agents as a crew of little animated characters in a panel beside the chat.

Room for everyone, so full sprites:

```
5h ███████░░░ 72% · resets 7pm   week ████░░░░░░ 41% · resets Thu
1 needs you · 1 working · 1 idle

(\  /)?  https-serve ? needs you
(o..o)   homestead-hq · got a question!
/ '' \   Serve over https

  o      bike-endless ⚙ working
 <|\     the-letter-station · ringing the bell
(-)(-)   ██████░░░░ 3/5 track gen

[-_-]    dotfiles · idle
/[=]\ z  dotfiles · dreaming of green CI
 d b     Fix the installer retries
```

A bigger crew or a shorter panel, so a row each:

```
1 needs you · 3 working · 6 done · 1 idle
<(°°)>? reader-drop-favorite ? needs you ██░░░░░░ 2/7 which store?
^(oo)/+ cov-skill-tree       ⚙ working   ████░░░░ 3/6 tests for parser
(-)o(-) bike-endless         ⚙ working   █████░░░ 3/5 track gen
(o..o)/ https-serve          ⚙ working   Serve over https
(-..-)z profile-quality      · idle      Polish the profile README
6 done
```

## Install

Requires fleet from [dotfiles](https://github.com/dannybrown37/dotfiles) (`scripts/fleet.sh`).
Without it the panel says it can't reach fleet; point `fleetCommand` at the script if it
isn't at `$DOTFILES_DIR/scripts/fleet.sh` or `~/projects/dotfiles/scripts/fleet.sh`.

```
/plugin install fleet-crew@skill-tree
```

Then `/crew` opens or closes the panel.

## What you see

| Repo (from `~/projects/<repo>-worktrees/<branch>`) | Character |
| --- | --- |
| `tarn` | lake creature |
| `the-letter-station` | kid on a bike |
| `dotfiles` | tinkering robot |
| `skill-tree` | wizard |
| `git-a-grip` | climber on a rope |
| anything else | crab |

| fleet state | Mood |
| --- | --- |
| `working` | busy: its prop animates (wheels spin, wand sparkles, wrench turns) |
| `waiting` | taps its foot under a bouncing `?`: it needs you |
| `idle` | naps (drifting z's), or celebrates when its steps are all done |
| `error` / `exited`, `gone` / other | dizzy / dimmed / waking up |

The top line is your plan's 5-hour and weekly limits: how much is used, and when each resets (a
time within a day, else a weekday). Yellow from 75%, red from 90%. A narrow panel shrinks the bars,
then drops them. The line hides when:

- there is no reading: off a subscription, or none yet this session
- both windows have reset since the reading (one that has is dropped alone)
- the agents need its row to keep their header

The figures come from this session's last reply. When it has been quiet for a minute, the open panel
asks `/usage` instead, once a minute, so they keep up while other agents spend. If that fails, the
line says how old it is after 5 minutes: `as of 2:25pm`.

The next line counts each state. Below, the crew is sorted needs you, error, working, starting,
done, idle, gone, so a short panel shows the active agents first.

The panel picks its view from the rows and columns it has:

- **Full**: three-line sprites, while the whole crew fits.
- **Compact**: one row per agent. A narrow panel gives up the note, then the state word, then the
  bar, and never the name.
- **Folded**: short of a row each, the done agents share one last line, then the idle and gone ones
  join them. It names them if every name fits, else counts them. Shorter still, the line goes and
  only the counts line has them.
- **Packed**: when the agents that are not resting still need more rows than there are, they share
  rows, each with its name and step count. A tighter panel drops the step counts, then the counts
  line, and what still cannot fit is counted (`+2 more`), never just cut off.

```
7 working · 3 done · 1 idle
⚙ cov-ccgarden-idiom 2/6 ⚙ cov-tarn 3/6 ⚙ dash-buttons 5/6
⚙ tarn-next 2/6 ⚙ crew-clarity 1/6 ⚙ tarn-lh100 4/6 ⚙ fleet-attach 3/6
```

A fullscreen terminal of 110+ columns docks the panel beside the chat, as tall as the window.
Anywhere else `/crew` opens it over the whole window; Esc or typing moves it above the prompt. There
Claude Code gives it a third of the window at most, or the height you last dragged a panel to, which
it keeps for every session. Drag the top edge up for more.

A step bar shows when the agent reports progress with `fleet step <done> <total>
[note]` (fleet asks every new agent to); else you see its brief.

## How it works

- Polls `fleet ls --json` every 3 s **only while the panel is open**, and writes state only when
  the output changed. No shell: the script runs by path
  (`$DOTFILES_DIR/scripts/fleet.sh`, then `~/projects/dotfiles/scripts/fleet.sh`, or the
  `fleetCommand` option).
- Usage is `$.session.usage().rateLimits`, the figures the status line gets, read on the same 3 s
  poll. `session.measure` marks when they were last fresh. If that is over a minute ago, it runs
  `claude -p /usage --safe-mode --no-session-persistence` (about 3 s, no model call, no tokens) and
  shows the newer of the two. A run with no figures (an API key, no network) waits 10 minutes.
- Frames run on the panel's own frame clock (a `Client` surface module), so animation costs no
  hook calls. Reduced motion (the terminal's setting or the desktop's) holds a still frame; so
  does an unfocused window. VS Code and mobile get the still frame.
- Options: `include` (`managed`: agents `fleet new` started, the default; `all`: every session
  fleet sees), `fleetCommand`.

## Develop

```bash
claude plugin validate mods/fleet-crew
claude plugin test mods/fleet-crew
claude --plugin-dir mods/fleet-crew   # try it in a session
```

`hooks/crew.ts` is the pure logic (parsing, repo → character, state → mood, sprites, quips,
layout);
`hooks/draw.tsx` the shared tree; `hooks/stage.tsx` the animated surface; `hooks/register.tsx`
polling, `/crew` and the pane.
