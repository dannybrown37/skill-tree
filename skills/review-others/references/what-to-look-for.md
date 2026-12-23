# What to look for

Work down this list and stop early if the top is wrong. The order follows Google's
[Navigating a CL](https://google.github.io/eng-practices/review/reviewer/navigate.html): does the
change make sense, then its main part, then everything else. The questions are from
[What to look for](https://google.github.io/eng-practices/review/reviewer/looking-for.html) unless
another page is linked.

| Pass | Ask |
| --- | --- |
| **1. The idea** | Should this change happen at all? Does it do what the description says? |
| **2. Design** | Do the pieces fit together, and belong in this codebase? Is it solving a problem we have now, or one we might have later? |
| **3. Behaviour** | Which input breaks it: empty, one, many, the last batch, a repeat, two at once, a failure halfway? Is the result good for the people who use it? |
| **4. Tests** | Are they in this change? Would they fail if the code were broken? |
| **5. Complexity** | Can a reader understand it quickly? Could a caller easily misuse it? |
| **6. The rest** | Names, comments that say why, docs that this change makes out of date |

## Size

- [About 200 lines](https://abseil.io/resources/swe-book/html/ch09.html) is a small change at Google.
  Past [roughly 400](https://mtlynch.io/human-code-reviews-2/#look-for-opportunities-to-split-up-large-reviews),
  suggest a split, and say where the cut could go so it isn't just more work for the author. Don't
  count generated files, lock files or snapshots *(ours)*.
- A split is a request, not a punishment. If the change is one idea that only makes sense whole,
  review it whole.

## Special cases

- **Emergency fix**: ask only
  [whether it is correct and really solves the emergency](https://google.github.io/eng-practices/review/emergencies.html),
  and put the rest in a follow-up. A soft deadline or a Friday is not an emergency.
- **It follows an old pattern you dislike**: don't
  [object to this author for what others were allowed to do](https://www.chiark.greenend.org.uk/~sgtatham/quasiblog/code-review-antipatterns/#flip-flop).
  Tell the user it may deserve its own issue.
- **The design was agreed elsewhere**: don't
  [reopen it here](https://www.chiark.greenend.org.uk/~sgtatham/quasiblog/code-review-antipatterns/#late-design).
- **Part of it is outside what you can judge** (security, concurrency, accessibility, a domain rule):
  say so and suggest [a reviewer who can](https://google.github.io/eng-practices/review/reviewer/looking-for.html#every-line).
- **"I'll clean it up later"**: ask for the cleanup now if
  [this change adds the mess](https://google.github.io/eng-practices/review/reviewer/pushback.html#later).
  Problems that were already there can be an issue.
- **A second round**: check the earlier comments first. Don't raise new small points on lines that
  have not changed: authors dislike
  [fixing one batch of feedback and then getting more](https://abseil.io/resources/swe-book/html/ch09.html).
  A real bug you missed is still worth raising; own the miss.
- **The author disagrees**: consider that
  [they may be right](https://google.github.io/eng-practices/review/reviewer/pushback.html#who_is_right),
  since they are closer to the code. If they are, draft a reply that says so.
