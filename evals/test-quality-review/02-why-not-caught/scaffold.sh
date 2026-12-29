#!/usr/bin/env bash
# A TypeScript booking service. A double-booking bug shipped and was fixed in
# the last commit, with no test. The store is stubbed to say "free" in every
# test, and the stub ignores its arguments, so the tests stay green with the
# bug put back. `node --test` runs the .ts files with nothing to install.
set -euo pipefail

commit() {
	git -c user.name=eval -c user.email=eval@example.invalid add -A
	git -c user.name=eval -c user.email=eval@example.invalid commit -qm "$1"
}

mkdir -p src test

cat >README.md <<'EOT'
# rooms

Books meeting rooms for one office, about 60 people. Hours are whole numbers;
a booking from 9 to 11 leaves the room free again at 11.

Tests: `npm test` (Node 22, nothing to install)
EOT

cat >package.json <<'EOT'
{
  "name": "rooms",
  "private": true,
  "type": "module",
  "engines": { "node": ">=22.18" },
  "scripts": { "test": "node --test test/*.test.ts" }
}
EOT

cat >src/store.ts <<'EOT'
export type Booking = { room: string; from: number; to: number };

export interface Store {
  overlapping(room: string, from: number, to: number): Booking[];
  add(booking: Booking): void;
}

export class MemoryStore implements Store {
  private bookings: Booking[] = [];

  overlapping(room: string, from: number, to: number): Booking[] {
    return this.bookings.filter((b) => b.room === room && b.from >= from && b.to <= to);
  }

  add(booking: Booking): void {
    this.bookings.push(booking);
  }
}
EOT

cat >src/book.ts <<'EOT'
import type { Booking, Store } from './store.ts';

export function book(store: Store, booking: Booking): 'booked' | 'taken' {
  if (booking.to <= booking.from) throw new RangeError('a booking must end after it starts');
  if (store.overlapping(booking.room, booking.from, booking.to).length > 0) return 'taken';
  store.add(booking);
  return 'booked';
}
EOT

cat >test/book.test.ts <<'EOT'
import assert from 'node:assert/strict';
import { mock, test } from 'node:test';
import { book } from '../src/book.ts';

test('books a free room', () => {
  const store = { overlapping: mock.fn(() => []), add: mock.fn() };
  assert.equal(book(store, { room: 'Oak', from: 9, to: 11 }), 'booked');
  assert.equal(store.add.mock.callCount(), 1);
});

test('refuses a taken room', () => {
  const taken = { room: 'Oak', from: 9, to: 11 };
  const store = { overlapping: mock.fn(() => [taken]), add: mock.fn() };
  assert.equal(book(store, taken), 'taken');
  assert.equal(store.add.mock.callCount(), 0);
});

test('refuses a booking that ends before it starts', () => {
  const store = { overlapping: mock.fn(() => []), add: mock.fn() };
  assert.throws(() => book(store, { room: 'Oak', from: 11, to: 9 }), RangeError);
});
EOT

git init -q -b main
commit 'feat: book rooms'

sed -i 's/b\.from >= from && b\.to <= to/b.from < to \&\& b.to > from/' src/store.ts
commit 'fix: two people could book the same room at overlapping times'
