# fleet-crew

A Claude Code mod: your [fleet](https://github.com/dannybrown37/dotfiles/blob/main/docs/fleet.md)
agents as a crew of little animated characters in a panel beside the chat.

![Four and twelve agents, light theme](../../docs/images/fleet-crew/light.png)

Room for everyone, so full sprites:

```
5h ██████▍    64% · resets 7pm   week ████▏      41% · resets Thu   5h full in ≈ 1h 35m
1 needs you · 1 working · 1 done                                                   ♪ on

(\  /)?  https-serve  homestead-hq                                   52m  ? needs you
(o..o)   Which port should it use?
/ '' \   ██████▉          3/7 · got a question!

  o      bike-endless  the-letter-station                             38m ⚙ working
 <|\     Wiring the lamp to the dynamo
(-)(-)   ██████████▋      4/6 · ≈ 19m left · ringing the bell

[^_^] *  shell-cleanup  dotfiles                                             ✓ done
\[=]/    PR open
 d b   * ████████████████ 5/5 · ready for review
```

A bigger crew, two rows each:

```
(o..o)? checkout-flow  paper-shop                                     52m  ? needs you
███     Which tax rule applies to gift cards?                                     3/7
<(°o)>~ map-tiles  tarn                                               38m ⚙ working
████▋   Drawing the shoreline at zoom 12                              4/6 · ≈ 19m left
```

## Install

Requires fleet from [dotfiles](https://github.com/dannybrown37/dotfiles) (`scripts/fleet.sh`).
Without it the panel says it can't reach fleet; point `fleetCommand` at the script if it
isn't at `$DOTFILES_DIR/scripts/fleet.sh` or `~/projects/dotfiles/scripts/fleet.sh`.

```
/plugin install fleet-crew@skill-tree
```

Then `/crew` opens or closes the panel, and `/crew sound` turns its alert on or off.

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
| `error`, `failed` / `exited`, `gone` / other | dizzy / dimmed / waking up |

The top line is your plan's 5-hour and weekly limits: how much is used, and when each resets (a
time within a day, else a weekday). Yellow from 75%, red from 90%. A narrow panel shrinks the bars,
then drops them. The line hides when:

- there is no reading: off a subscription, or none yet this session
- both windows have reset since the reading (one that has is dropped alone)
- the agents need its row to keep their header

The figures come from this session's last reply. When it has been quiet for a minute, the open panel
asks `/usage` instead, once a minute, so they keep up while other agents spend. If that fails, the
line says how old it is after 5 minutes: `as of 2:25pm`.

The line ends with a forecast: whether both limits last until their reset at the average pace since
each window began, or which is full first and when. A window counts once a tenth of it has passed (30
minutes, or 17 hours). There is no forecast from figures of unknown age or over 5 minutes old.

Each agent keeps one colour, picked by its name, on its name, character and bar. There are six, so two
agents can share one. The state is
always a sign and a word too, and one that needs you stands on a filled background.

**Time so far** counts from when `fleet new` made the agent's worktree (the age of its `.git` file),
because `fleet ls --json` gives no start time. A session fleet did not start counts from when the
panel first saw it, shown as `5m+`. An agent started again in an old worktree shows the worktree's
age, and its time left comes out too long.

**Time left** (`≈ 19m left`) is the average time per finished step times the steps to go. It needs a
known start and two finished steps, and shows only while the agent works. It goes when a step takes
over twice the pace, or when more than 8 hours would be left. Time spent waiting for you counts as
pace, so an agent that waited long looks slower than it is. The panel times a step from when it first sees
it done, so just after opening the estimate can be too long.

With `include: all` the panel also lists the chats you opened yourself. They never get a character or a
colour: each is a plain `[tab]`, below the agents (above them only when it needs you).
Claude sessions with no window of their own are marked `[bg]`.

```
0 working · 1 done · 2 tabs
<(^^)>* map-tiles      ✓ done      ████████ 7/7 PR open
[tab]   paper-shop     · idle
[tab]   tarn           ⚙ working
```

The next line counts the agents in each state, then your tabs. Below, the crew is sorted needs you, error,
working, starting, done, idle, gone, so a short panel shows the active agents first.

The panel picks its view from the rows and columns it has:

- **Full**: three-line sprites, while the whole crew fits.
- **Two rows**: a small character over its bar, with blank rows between agents if there is room.
- **Compact**: one row per agent. A narrow panel gives up the times, then the note, then the state word, then the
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

## Open an agent

Click an agent to open it: its steps, times, repo, folder and brief (up to 1500 characters). For an agent that
needs you it may be what the agent asked instead: fleet puts that in the brief's place. The others that need you stay on
top.

| Key | Does |
| --- | --- |
| `↑` `↓` (or `k` `j`) | pick an agent; in an open one, go to the next |
| `⏎` | open it; in an open one, jump to it |
| `←`, `q` | back |
| `s` | sound on or off |

The keys work after a click in the panel; when it fills the window, `Tab` gets there too. `Esc` gives
them back to the prompt. Jumping runs `fleet attach <name>`, which shows the agent in a new tmux pane.
Outside tmux the panel says what to run instead. Agents in the folded line are reached with `↓`
from an open one. Nothing in the panel stops, removes or types into an
agent.

## Sound

When an agent starts to wait for you or hits an error, you hear one sound. There is none when the
panel opens, or while the agent goes on waiting. **It works only while the panel is open**, since
nothing is polled otherwise, and each session with an open panel plays its own.

On WSL it is the alert Windows itself uses, played by `powershell.exe`: tmux can swallow the bell, and
Claude Code finds no notification channel inside tmux. Elsewhere it goes through your Claude Code
notification channel. `♪ on` in the panel, `s` or `/crew sound` turns it off, for every session. Turning
it on plays it once.

## How it works

- Polls `fleet ls --json` every 3 s **only while the panel is open**, and writes state only when
  what it shows changed (the times move once a minute). No shell: the script runs by path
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
  fleet sees), `fleetCommand`, `tidyOnClear` (on by default).
- `/clear` runs `fleet rm` on every fleet agent that is done, idle, exited or gone, panel open or
  not. Worktrees and branches stay. It keeps agents that work, are scheduled, need you or hit an
  error; idle or gone ones partway through their steps (they may wait on a background job, or were
  cut off by a restart); and sessions fleet did not start.
  `/clear` inside a fleet agent removes nobody. Turn it off with `tidyOnClear`.

## Develop

```bash
claude plugin validate mods/fleet-crew
claude plugin test mods/fleet-crew
claude --plugin-dir mods/fleet-crew   # try it in a session
```

`hooks/crew.ts` is the pure logic (parsing, repo → character, state → mood, sprites, quips,
layout, clicks); `hooks/pace.ts` the times, the forecast and what counts as a new call;
`hooks/draw.tsx` the shared tree; `hooks/stage.tsx` the animated surface with its keys and clicks; `hooks/register.tsx`
polling, `/crew` and the pane.
