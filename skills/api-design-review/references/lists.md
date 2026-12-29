# Lists: paging, filters and sorting

Sources: [AIP-158 paging](https://google.aip.dev/158), [AIP-132 list](https://google.aip.dev/132),
[AIP-160 filters](https://google.aip.dev/160) ·
[Zalando, pagination](https://opensource.zalando.com/restful-api-guidelines/#pagination)

## Page from the first release

Adding paging later [breaks clients](https://google.aip.dev/158#backwards-compatibility): code that read
one reply and got everything now silently gets the first 50. So before release, any list that can grow
gets paging, even if the server fetches everything and cuts it in memory for now.

A list that can't grow (countries, a user's 3 roles) doesn't need it. Say why in the docs.

**Return an object, not a bare array**, so a cursor
[can be added](https://opensource.zalando.com/restful-api-guidelines/#110) without changing the shape:

```http
GET /orders?limit=50&cursor=b3JkXzkx

{"items": [{"id": "ord_92"}], "next_cursor": "b3JkXzEwMQ"}
```

- **One end signal**: no `next_cursor`. A short page isn't the end; servers
  [may return fewer](https://google.aip.dev/158) than asked. A client that stops at a short page is the
  client's bug, unless the docs told it to.
- **A default and a maximum**, both written down. Above the maximum: Google cuts it down silently.
  Refusing is fine too, if the docs say so.
- **The cursor is opaque.** If clients can read it, they will build their own. It also must
  [never grant access](https://google.aip.dev/158): check permission on each page.

## Offset or cursor?

| | Offset (`?page=3`) | Cursor |
| --- | --- | --- |
| Rows added or removed while reading | [Repeats or skips rows](https://opensource.zalando.com/restful-api-guidelines/#160) | Stable, with a stable order |
| Jump to page 51 | Yes | No |
| Very long lists | Slower the deeper you go | Same cost for each page |

Offset is fine for a small admin table a person looks at. It is a finding when code reads the list to the
end (a sync, an export) and rows change meanwhile, or when the table is large.

## Order

- **State the default order.** Without one, the database may return a different order each time, and paging
  repeats and skips rows with either method *(ours)*.
- **End with a unique field**: `created_at` alone ties, and rows on the page edge vanish. Sort by
  `created_at, id` *(ours)*. Check the query, not only the docs.

## Filters

- **Start small.** A filter can always be added; removing one is
  [a breaking change](https://google.aip.dev/132). Plain `?status=open&customer_id=c_1` before a query
  language.
- **Say how they combine**, whether a range includes its ends, and
  [what each compares](https://opensource.zalando.com/restful-api-guidelines/#236).
- **An unknown filter or sort is a 400**, not ignored: `?stauts=open` that returns everything looks like
  it worked. Adding that check to a live API is risky; see
  [changes](changes-and-versions.md#what-breaks-clients).
- **Filters stay the same across pages**: put them in the cursor, or refuse when they change.

## Totals

A total count is [slow to compute and hard to remove](https://opensource.zalando.com/restful-api-guidelines/#254).
Leave it out until a client needs it. If it is an estimate, say so.

## Prove it

Load 3 pages' worth of rows with the same `created_at`. Read to the end with a small limit, adding a row
between pages. Every original id should appear exactly once.
