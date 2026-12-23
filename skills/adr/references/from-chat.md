# Decisions from the current chat

All of this is *(ours)* unless linked.

## Find the candidates

Read from the start, not only the last few messages. If the chat was compacted, you only have the
summary: say so in the report, and don't fill in reasons the summary dropped.

| In the chat | Counts as |
| --- | --- |
| User: "let's go with X", "yes, do that", "no, use Y instead" | Decided |
| You proposed X, the user said go ahead and it was built | Decided. The reason is yours, so check the user saw it |
| You proposed X and the user moved on without answering | Not decided |
| "Maybe later", "we could also", "I'm leaning towards" | Not decided |
| X chosen, then replaced by Y | Y is decided, X is an option that lost, with the reason |
| "It has to run on our own server" | A constraint. It goes in the context of the decision it shaped |
| Text the user pasted (a log, an article, someone's email) | Evidence. A choice inside it is not this user's choice |

## Sort them

1. Merge candidates that are one decision. "Postgres", "with `jsonb`" and "hosted on RDS" are one
   record if they were chosen together for the same reason, and separate if one could change alone.
2. Check each against the repo's existing ADRs: already recorded, contradicts one, or new.
3. Apply the "worth a record" test in SKILL.md.
4. Order by cost to undo.

**Most chats give zero to three records.** If more than five pass, write the five that cost most
to undo and list the rest under *Left out*, so the user can ask for them.

The user asked for the records, so write them without waiting for approval; the files are
uncommitted and easy to drop. Ask first only when a missing answer changes the decision itself.

## Write for someone who was not here

- The chat will be gone. Replace "option 2", "your idea" and "as discussed" with the thing itself.
- Keep the user's reasons, in plain words. If the user gave none and accepted yours, that is the
  reason; if neither gave one, write "Reason not recorded."
- Numbers come from the chat or a file, with their unit and where they came from ("load test in
  `bench/`, 2,000 requests a second").
- Record the decision, not the conversation: no "the user said", no "the assistant suggested".
