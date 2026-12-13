# Backup and restore

Sources:
SRE Book, [Data Integrity](https://sre.google/sre-book/data-integrity/) ·
AWS Reliability Pillar [REL09-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp01.html),
[BP02](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp02.html),
[BP03](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp03.html),
[BP04](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp04.html),
[BP05](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp05.html),
[REL13-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp01.html) ·
SQLite, [How To Corrupt](https://www.sqlite.org/howtocorrupt.html).

"No one really wants to make backups; what people really want are restores"
([SRE Book](https://sre.google/sre-book/data-integrity/)). This matters at every size: a small
app can be down for a day, but its data can't be rebuilt.

## Two numbers first

- **RPO**: how much recent data can be lost. It sets how often to back up.
- **RTO**: how long restoring may take. It sets where the copy lives and how it's loaded.

([REL13-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel13-bp01.html).)
If nobody has said, propose plain ones ("lose at most a day, back within an evening") and mark
them as yours. Targets tighter than the need are an anti-pattern too.

## What is covered

- **List every store**: database, uploads folder, config and secrets, the key that encrypts the
  backup, state in a third-party account. Findings hide in the second and third items.
- **Skip what can be rebuilt**, such as caches and indexes, if rebuilding fits the RTO
  ([REL09-BP01](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp01.html)).
  Check again when a feature starts storing something original there (SRE Book, "Revisit and
  Reexamine").
- **Stores that point at each other** (rows naming files) need copies from the same moment, or a
  repair step.

## Is it a real backup?

- **Replication is not a backup.** A bad row or a delete goes to every replica, probably before
  you notice ([SRE Book](https://sre.google/sre-book/data-integrity/)). The same goes for RAID and
  sync folders.
- **Off the box, out of reach.** A copy on the same disk dies with it. If the app's own
  credentials can delete the backups, one mistake or intruder takes both
  ([REL09-BP02](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp02.html)).
- **Consistent.** Copying a live database file can capture half a transaction. For SQLite use
  `VACUUM INTO`, the backup API or `sqlite3_rsync`; with plain `cp`, nothing may be writing and the
  `-wal` or `-journal` goes with it
  ([SQLite](https://www.sqlite.org/howtocorrupt.html#_backup_or_restore_while_a_transaction_is_active)).
- **Automatic, and it complains when it doesn't run**
  ([REL09-BP03](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp03.html)).
  Read the script for a dump that fails while the pipe succeeds (`pg_dump | gzip > f` without
  `pipefail`), an empty file uploaded as good, and old copies pruned before the new one is checked.
- **Kept long enough.** Deletion bugs are often found weeks later; Google keeps 30 to 90 days for
  many services (SRE Book). Seven daily copies can't undo last month's bug. Keep a few weekly or
  monthly ones.
- **Encrypted, with the key kept elsewhere.** A key that lived only on the dead server makes the
  backup useless.

## Bugs delete more than disks do

In Google's study of 19 recoveries, the most common user-visible loss was deletion or broken
references caused by software bugs (SRE Book). So:

- **Soft delete** is the first layer: mark, hide, purge after a delay. 15 to 60 days is common
  (same chapter). Fit it to what you promise about privacy.
- **Guard bulk deletes**: cleanup jobs, retention sweeps, "sync" that removes what the source
  didn't return. If the source errors and returns an empty list, does everything get deleted? Stop
  when the count is far above normal.
- **Check the invariants users would miss most**, daily (every row's file exists), and keep it to
  those few.

## Has anyone restored it?

"You only know that you can recover your recent state if you actually do so" (SRE Book).
An untested backup is a finding at every size; rate it **high** when it holds the only copy of
data users made.

A restore test ([REL09-BP04](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp04.html)):

1. Restore the newest off-box copy to a **new** place, with only what would survive the disaster
   (not the key on the server).
2. Start the app against it and look at real records. A finished restore nobody queried is a
   listed anti-pattern.
3. Check the newest record is within the RPO and the counts look right.
4. Time it, and compare with the RTO.
5. Write down the commands.

Read the restore steps next to the backup script. Anything the script saves and the steps don't put
back is lost on the day, and the next nightly run may then back up the gap.

| Size | Enough |
| --- | --- |
| Personal | Nightly consistent copy off the box, pruned to days + weeks + months, alert when it's missing, restored by hand now and after each big schema change |
| Team | Point-in-time recovery if the database offers it, a separate account for copies, restore test scripted monthly |
| Fleet | Automated restore tests with an alert on failure, copies nobody can delete early ([REL09-BP05](https://docs.aws.amazon.com/wellarchitected/latest/framework/rel09-bp05.html)), several tiers |

## Prove it

```bash
# SQLite: the restored copy opens, is sound, and is fresh
sqlite3 restored.db "PRAGMA integrity_check; SELECT count(*), max(created_at) FROM notes;"
```

Break the backup on purpose (wrong bucket, full disk) on a test copy: an alert arrives.
