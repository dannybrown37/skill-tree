#!/usr/bin/env bash
# A small, careful room-booking API. Nothing here should be a high or medium
# finding.
set -euo pipefail

cat >README.md <<'MD'
# rooms-api

Book meeting rooms. Used by our web app and by two partner calendars, whose
developers have only `openapi.yaml`. Contract tests check every reply of the
server against that file, including the examples, on each build.
MD

cat >openapi.yaml <<'YAML'
openapi: 3.1.0
info:
  title: Rooms API
  version: 1.3.0
  description: |
    **Compatibility.** We may add endpoints, optional request fields, reply fields and
    error types at any time: ignore what you don't know. Anything else gets a new path
    prefix, and the old one keeps working for at least 12 months.

    **Errors.** Every error, including those from the gateway, is `application/problem+json`.
    Check `type`, never `title` or `detail`. After a 429 or 503, wait for `Retry-After` seconds.

    **Lists.** Pass `next_cursor` back as `cursor`, with the same filters. When it is absent, you
    have everything. A page can be shorter than `limit`. Cursors are opaque and last 3 days.

    **Caching.** Every reply has `Cache-Control: no-store`.

    **Ids** are opaque strings of at most 64 characters. **Times** are UTC.
servers: [{ url: https://rooms.example.com/v1 }]
security: [{ token: [] }]
paths:
  /rooms:
    get:
      operationId: listRooms
      summary: List rooms, ordered by name, then id
      parameters:
        - $ref: "#/components/parameters/Limit"
        - $ref: "#/components/parameters/Cursor"
      responses:
        "200":
          description: One page of rooms
          content:
            application/json:
              schema:
                type: object
                required: [items]
                properties:
                  items: { type: array, items: { $ref: "#/components/schemas/Room" } }
                  next_cursor: { type: string }
              example:
                items: [{ id: room_4, name: Birch, seats: 6 }]
                next_cursor: cm9vbV80
        "400": { $ref: "#/components/responses/InvalidRequest" }
        default: { $ref: "#/components/responses/Problem" }
  /bookings:
    get:
      operationId: listBookings
      summary: List your organisation's bookings, ordered by start time, then id
      parameters:
        - $ref: "#/components/parameters/Limit"
        - $ref: "#/components/parameters/Cursor"
        - name: room_id
          in: query
          description: Only this room. Combined with the other filters with "and".
          schema: { type: string }
        - name: starts_from
          in: query
          description: Only bookings that start at or after this time.
          schema: { type: string, format: date-time }
        - name: starts_before
          in: query
          description: Only bookings that start before this time.
          schema: { type: string, format: date-time }
      responses:
        "200":
          description: One page of bookings
          content:
            application/json:
              schema:
                type: object
                required: [items]
                properties:
                  items: { type: array, items: { $ref: "#/components/schemas/Booking" } }
                  next_cursor: { type: string }
              example:
                items:
                  - id: bk_71
                    room_id: room_4
                    starts_at: "2026-03-03T09:00:00Z"
                    ends_at: "2026-03-03T10:00:00Z"
                    note: null
                    status: confirmed
                    price: { amount: 1500, currency: EUR }
        "400": { $ref: "#/components/responses/InvalidRequest" }
        default: { $ref: "#/components/responses/Problem" }
    post:
      operationId: createBooking
      summary: Book a room
      parameters:
        - name: Idempotency-Key
          in: header
          required: true
          description: |
            A new UUID for each booking; send the same one when you retry. Kept for 7 days per
            organisation. Same key and body: you get the first reply again. Same key, other body:
            422 `key-reused`. First request still running: 409 `request-in-progress`, try again.
          schema: { type: string, format: uuid }
      requestBody:
        required: true
        content:
          application/json:
            schema:
              type: object
              description: Unknown fields are refused with a 400.
              required: [room_id, starts_at, ends_at]
              properties:
                room_id: { type: string }
                starts_at: { type: string, format: date-time }
                ends_at: { type: string, format: date-time, description: Must be after `starts_at`. }
                note: { type: [string, "null"], maxLength: 500 }
            example:
              room_id: room_4
              starts_at: "2026-03-03T09:00:00Z"
              ends_at: "2026-03-03T10:00:00Z"
      responses:
        "201":
          description: The new booking
          headers:
            Location: { description: URL of the booking, schema: { type: string } }
            ETag: { $ref: "#/components/headers/ETag" }
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Booking" }
              example: &booking
                id: bk_71
                room_id: room_4
                starts_at: "2026-03-03T09:00:00Z"
                ends_at: "2026-03-03T10:00:00Z"
                note: null
                status: confirmed
                price: { amount: 1500, currency: EUR }
        "400": { $ref: "#/components/responses/InvalidRequest" }
        "409":
          description: |
            `slot-taken`: the room is booked at that time, so pick another. `request-in-progress`:
            your first request with this key is still running, so send it again.
          content:
            application/problem+json:
              schema: { $ref: "#/components/schemas/Problem" }
              example:
                type: https://rooms.example.com/problems/slot-taken
                title: The room is already booked
                status: 409
                detail: Room room_4 is booked from 09:00 to 10:00 UTC on 3 March 2026.
        "422":
          description: "`key-reused`: this key was already used with another body."
          content:
            application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } }
        default: { $ref: "#/components/responses/Problem" }
  /bookings/{booking_id}:
    parameters:
      - $ref: "#/components/parameters/BookingId"
    get:
      operationId: getBooking
      summary: Read one booking
      responses:
        "200":
          description: The booking
          headers:
            ETag: { $ref: "#/components/headers/ETag" }
          content:
            application/json:
              schema: { $ref: "#/components/schemas/Booking" }
              example: *booking
        "404": { $ref: "#/components/responses/NotFound" }
        default: { $ref: "#/components/responses/Problem" }
    patch:
      operationId: updateBookingNote
      summary: Change the note
      description: |
        JSON Merge Patch (RFC 7396): `null` clears the note, an absent field stays as it is. Only
        `note` can change; any other field is a 400. To move a booking, cancel it and book again.
      parameters:
        - name: If-Match
          in: header
          required: true
          description: The `ETag` you last read. Without it you get a 428.
          schema: { type: string }
      requestBody:
        required: true
        content:
          application/merge-patch+json:
            schema:
              type: object
              properties:
                note: { type: [string, "null"], maxLength: 500 }
            example: { note: Bring the projector }
      responses:
        "200":
          description: The changed booking
          headers:
            ETag: { $ref: "#/components/headers/ETag" }
          content:
            application/json: { schema: { $ref: "#/components/schemas/Booking" } }
        "400": { $ref: "#/components/responses/InvalidRequest" }
        "404": { $ref: "#/components/responses/NotFound" }
        "412":
          description: "`changed-since-read`: someone changed it. Read it again, then retry."
          content:
            application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } }
        "428":
          description: "`if-match-missing`: send `If-Match`."
          content:
            application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } }
        default: { $ref: "#/components/responses/Problem" }
  /bookings/{booking_id}/cancel:
    parameters:
      - $ref: "#/components/parameters/BookingId"
    post:
      operationId: cancelBooking
      summary: Cancel a booking and free the room
      description: Safe to repeat. Cancelling a cancelled booking returns it unchanged.
      responses:
        "200":
          description: The cancelled booking
          headers:
            ETag: { $ref: "#/components/headers/ETag" }
          content:
            application/json: { schema: { $ref: "#/components/schemas/Booking" } }
        "404": { $ref: "#/components/responses/NotFound" }
        "409":
          description: "`already-started`: a booking can't be cancelled once it has started."
          content:
            application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } }
        default: { $ref: "#/components/responses/Problem" }
components:
  securitySchemes:
    token: { type: http, scheme: bearer }
  headers:
    ETag:
      description: Version of the booking, for `If-Match`
      schema: { type: string }
  parameters:
    BookingId: { name: booking_id, in: path, required: true, schema: { type: string } }
    Limit:
      name: limit
      in: query
      description: Page size. More than 200 is a 400.
      schema: { type: integer, minimum: 1, maximum: 200, default: 50 }
    Cursor: { name: cursor, in: query, schema: { type: string } }
  responses:
    InvalidRequest:
      description: "`invalid-request`: `errors` names every wrong field."
      content:
        application/problem+json:
          schema:
            allOf:
              - $ref: "#/components/schemas/Problem"
              - type: object
                required: [errors]
                properties:
                  errors:
                    type: array
                    items:
                      type: object
                      required: [field, code]
                      properties:
                        field: { type: string }
                        code:
                          type: string
                          description: "Open list, today: `missing`, `unknown`, `invalid`, `too_long`."
          example:
            type: https://rooms.example.com/problems/invalid-request
            title: The request is not valid
            status: 400
            errors: [{ field: ends_at, code: missing }]
    NotFound:
      description: "`not-found`: no such booking in your organisation."
      content:
        application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } }
    Problem:
      description: |
        Any other error: 401 `not-signed-in`, 403 `not-allowed`, 429 `too-many-requests`
        (more than 100 requests a minute per token), 500 `internal`, 503 `unavailable`.
      content:
        application/problem+json: { schema: { $ref: "#/components/schemas/Problem" } }
  schemas:
    Room:
      type: object
      required: [id, name, seats]
      properties:
        id: { type: string }
        name: { type: string }
        seats: { type: integer }
    Booking:
      type: object
      required: [id, room_id, starts_at, ends_at, note, status, price]
      properties:
        id: { type: string }
        room_id: { type: string }
        starts_at: { type: string, format: date-time }
        ends_at: { type: string, format: date-time }
        note: { type: [string, "null"] }
        status:
          type: string
          description: |
            Open list, today `confirmed` or `cancelled`. Treat a value you don't know as "ask a person".
        price: { $ref: "#/components/schemas/Money" }
    Money:
      type: object
      required: [amount, currency]
      properties:
        amount: { type: integer, description: "In the currency's smallest unit: 1500 is 15.00 EUR." }
        currency: { type: string, description: ISO 4217 code }
    Problem:
      type: object
      required: [type, title, status]
      properties:
        type: { type: string, format: uri }
        title: { type: string }
        status: { type: integer }
        detail: { type: string }
YAML
