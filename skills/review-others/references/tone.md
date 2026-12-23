# Tone checks

Text has no voice or face, so a neutral remark reads colder than it was meant. Check every comment
against this list. The goal is clear *and* kind: a vague comment that hides a blocker is not kind.

| Check | Instead of | Write |
| --- | --- | --- |
| **[About the code, not the person](https://google.github.io/eng-practices/review/reviewer/comments.html#courtesy)** | "Why did you use threads here?" | "Threads add complexity here, and I don't see a speed gain. Could this be single-threaded?" |
| **["We", not "you"](https://conventionalcomments.org/communication/#replace-you-with-we)** | "You should write tests for this." | "We should write tests for this." |
| **[Ask, don't order](https://mtlynch.io/human-code-reviews-1/#frame-feedback-as-requests-not-commands)** | "Move this to its own file." | "Could we move this to its own file?" |
| **[A reason, not a taste](https://mtlynch.io/human-code-reviews-1/#tie-notes-to-principles-not-opinions)** | "This is ugly." | "This function both downloads and parses. Splitting it would let us test the parser alone." |
| **[Assume they thought of it](https://docs.gitlab.com/development/code_review/#reviewing-a-merge-request)** | "Use a set, obviously." | "Did a set not work here? It would make the lookup constant time." |
| **[Say what would be accepted](https://www.chiark.greenend.org.uk/~sgtatham/quasiblog/code-review-antipatterns/#guessing-game)** | "This isn't right." | "This drops the last page. Looping until `next` is empty would fix it." |
| **[Own your confusion](https://mtlynch.io/human-code-reviews-1/#tie-notes-to-principles-not-opinions)** | "This is confusing." | "I had trouble following this. Would a name like `retry_after` fit?" |

Cut these words *(ours)*: just, simply, obviously, clearly, "of course", "as I said", "why didn't
you", "!" on criticism, and "?" on something that isn't a question.

## Clear about what blocks

A polite must-fix still says that it blocks, and what "done" looks like. "Might be worth a look
maybe?" on a data-loss bug leaves the author guessing. Label it `(blocking)`, state the harm in one
plain sentence, then ask for the change.

## Praise

- Name the thing and [why it is good](https://google.github.io/eng-practices/review/reviewer/comments.html#guidance):
  "Testing the empty file first made the parser easy to follow", not "Nice work!".
- [Never fake it](https://conventionalcomments.org/#labels). If you can't find anything for a
  comment, thank the author for something true in the summary and leave it there.
- Don't use praise as a wrapper: "Great start, but…" tells people to brace for the "but" *(ours)*.
- Don't grade the person ("you're so smart"). Describe the choice.

## Know the reader

*(ours, except where linked)*

- **New to the team, or junior**: more why, fewer nits, and a real compliment.
  [They are likely to feel nervous](https://mtlynch.io/human-code-reviews-2/#offer-sincere-praise).
- **Outside contributor**: thank them, explain local rules they could not know, and if the change
  won't be accepted, [say so plainly and early](https://www.chiark.greenend.org.uk/~sgtatham/quasiblog/code-review-antipatterns/#types).
- **Reading in a second language**: short sentences, no idioms, no irony.
- Never guess at skill, mood or background, and use "they" when you don't know someone's pronouns.
- **The thread is getting tense, or going in circles**: stop drafting replies and suggest
  [a call](https://mtlynch.io/human-code-reviews-2/#talk-it-out), with the result written down in the PR.
