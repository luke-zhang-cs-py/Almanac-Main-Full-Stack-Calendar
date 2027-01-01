# Code audit

## 2027-01-01: fourth pass

Baseline **680 passed, 26 skipped, 0 failed** on Python 3.12, 100% of
2,752 statements and 690 branches. After: **709 passed, 26 skipped,
0 failed** (29 new tests; the 26 skips are the same ones, for the same
reasons), 100% of 2,822 statements and 720 branches. flake8
(`E9,F63,F7,F82,F401,F811,F841,E722`) clean before and after.

The main finding came from a probe rather than from reading: every JSON
field of every endpoint, sent as a number, a float, a bool, a list and an
object, plus a few dates at the edges of the calendar. 130 probes answered
500 -- 33 text fields across 11 endpoints, the unauthenticated ones
included, and four date and label cases in the schedule import and the
pound quote. After, none do.

### Bugs fixed

| Bug | Kind | Test that covers it |
|---|---|---|
| **A JSON value of the wrong type was a 500.** Handlers `.strip()`ped text fields or bound them straight into SQL, so a number or a list where a name, email, note or title belonged raised. A body that was not a JSON object failed on `.get()`. Now `routes.json_object()` and `routes.not_text()` at the boundary; availability uses `is_hhmm()`; `offeringId` must be a number. | runtime, input validation | `test_refusals.py`: one test per endpoint over its text fields, and `test_a_body_that_is_not_a_json_object_is_not_a_crash` |
| **A refused guest booking was half-written.** `coffee_chats.book()` tidied the guest's name after claiming the invite and inserting the appointment, so a name that was not text raised with the link spent, the slot held, the invite `booked` with no `appointment_id`, and no email sent. Reachable by anybody holding a link. Now read before the first write. | logical, data integrity | `test_coffee_edges.py::test_a_guest_name_that_is_not_text_books_nothing`, `::test_book_reads_everything_before_it_writes_anything` |
| **Two sweeps could mail one class twice.** `send_schedule_reminders()` sent and then marked `reminded_at` unconditionally; email_log's index does nothing for a class, so two workers (which `scheduler.py` says are safe) that read the row together both sent. Now `schedule.claim_reminder()`, a compare-and-swap, before sending. | concurrency, integration | `test_schedule.py::test_two_sweeps_that_read_the_same_class_send_one_email` |
| **An odd label or date 500'd an import.** A list as `tz` raised TypeError in the lookup; on Windows `astimezone()` raises OSError before 1970 and past early 3001, and on Linux ValueError for 9999-12-31, where glibc's `%Y` also wrote year 1 back unpadded. Neither is now local, so neither is reminded about. | runtime, platform | `test_schedule.py::test_a_label_that_is_not_text_is_not_local`, `::test_a_date_the_platform_cannot_place_is_still_imported`, `::test_an_offset_the_platform_refuses_means_not_local` |
| **A date in year 1 500'd the pound wallet.** The walk back to the last rate stepped off the calendar (OverflowError). Now "No published rate". | out-of-bounds | `test_pounds.py::test_a_date_before_any_rate_could_exist_is_refused_not_a_500` |
| **An overspent budget was offered back as dollars.** The over-limit refusal converted what is left with `from_pounds()`, which takes the absolute value, so a negative remainder read as dollars still available; the `max(0, …)` around it could never apply. | logical | `test_pounds.py::test_a_budget_already_gone_offers_no_dollars_to_spend` |
| **Two signups racing for one address got a 500.** The check-then-insert lost to the UNIQUE constraint and its IntegrityError escaped. Now a 409 with the check's own sentence. | concurrency | `test_accounts_api.py::test_two_signups_racing_for_one_address_are_a_conflict_not_a_crash` |
| **The app's "today" was UTC's.** `todayISO()` in `static/js/app.js` used `toISOString()`, so from 19:00 in Toronto the booking picker opened on tomorrow and its `min` hid today's evening slots. | functional, timezone | `test_timestamps.py::test_the_app_s_today_is_the_browser_s_own_calendar_day` (node) |

### Refactors (no behaviour change)

* The HTTP status now comes from the error's type (`InviteNotFound`,
  `SlotTaken`, `OfferingNotFound`) instead of matching its wording.
* One query for both reminder sweeps.
* `_SQLITE_NOW` / `_POSTGRES_NOW` and `Config.JWT_ALGORITHM` were defined
  and never read; they are now the only spelling of what they name.
* Stale comments corrected, two misleading names (`sent`, `now`) renamed,
  `schedule.clear()` returns the DELETE's rowcount.

### Maintenance types

* **Corrective**: the eight bugs above.
* **Adaptive**: `actions/checkout` and `actions/setup-python` to v7.
  Python 3.10 reached end of life in October 2026 and is still in the CI
  matrix and the README badge; that is left for a decision.
* **Perfective**: errors as types rather than sentences.
* **Preventive**: the wrong-type probe turned into tests for every text
  field; a claim before every reminder that has no unique index behind it.

### Left for later

The earlier open items, re-checked:

* **The planner still treats a UK label as the browser's clock.**
  `localClock()` compares the label with `ukZone(date)`, so in Toronto a
  "10:00 BST" class is announced at 10:00 Eastern. The server side was
  fixed in the third pass. It is not fixed here because the rule cannot be
  changed alone: the event form's zone picker defaults to "BST" all year,
  so the server's offset rule would stop reminding about every event typed
  outside the UK, and already skips UK events typed in winter.
* **The write-up's bug list** still stops at the second pass.
* **The planner opens on September 2026**, now a past month on the public
  blank calendar.
* **`admin_update_user` ignores an unknown role**, and
  `test_a_nonsense_role_is_ignored_not_applied` pins that, so a 400 is a
  decision rather than a fix.
* `token_required` and a signed token without `sub`: unchanged.

---

## 2026-10-05: third pass

Baseline **527 passed, 0 failed**. After: **537 passed, 0 failed** (10 new
tests). flake8 (`E9,F63,F7,F82,F401,F811,F841,E722`) is clean before and
after; `build_static.py --prove` catches all 12 sabotages.

### Bugs fixed

| Bug | Kind | Test that covers it |
|---|---|---|
| **A zero-length booking was confirmed at any hour.** `is_slot_free("23:00", "23:00")` on a provider who works 09:00-17:00 returned True: with start == end the walk never runs and the closing `cursor == end_time` is true by default. `POST /api/appointments` answered 201 and stored it. | functional / logical, out-of-bounds | `test_calendar_logic.py::test_an_empty_or_backwards_span_is_not_free`, `test_appointments_api.py::test_an_empty_or_backwards_booking_is_refused_as_malformed` |
| **A backwards booking got the wrong error.** 12:00-11:00 came back as 409 "That slot is no longer available", telling the client to pick another slot when the request was malformed. Now 400 "start_time must be before end_time", the same rule `_window_problem` and `_block_problem` already apply. | functional | same API test (3 cases) |
| **Stored XSS in the planner through Import backup.** `colorKey()` put `e.color` / `e.type` into `class="..."` unescaped, in the month grid, the event list, the timeline and the countdown dots. A backup with `"color": "x\"><img src=x onerror=...>"` ran script. The CSP blocks requests but not top-level navigation, so a script could leave with the planner's contents in the URL. `colorKey()` now keeps only `[\w-]`. | security (XSS) | `test_planner.py::test_a_hostile_colour_in_a_backup_cannot_inject_markup` (real browser, file://; failed before the fix) |

The engine fix is in both `domain/calendar_logic.py` and its JavaScript port
`tools/static_src/js/slots.js`, and `docs/app/` was rebuilt, so the
Python-vs-browser comparison (363 answers) still agrees. The guard made the
`span-exact` sabotage equivalent (the closing comparison can now only be true
when reached), so `--prove` would have reported a hole. It is now
`span-empty`, which removes the new guard and is caught. The reasoning is in
the `build_static.py` docstring.

### Privacy / PII sweep (this is a public repo)

Every tracked text file was scanned for email addresses, UK and US phone
numbers, postcodes, street addresses and flight numbers. **No personal data
found.** Every email is on `.local`, `example.*` or a placeholder domain,
`seed_luke.py` uses only the author's public name and `luke@almanac.local`,
both seeds in `standalone/planner/` are invented or empty, and
`docs/planner.html` / `docs/calendar.html` match fresh builds of those seeds
byte for byte. Git history was not rewritten or audited past HEAD.

Gaps closed in the guard itself (preventive):

* `PERSONAL_SHAPES` only knew UK phone numbers. It now also has a **US phone
  shape** and US street abbreviations (St, Ave, Rd, Blvd). The negative
  control uses 555-0123, from the range reserved for fiction.
* `docs/calendar.html`, the published blank build, had **no tests**. It
  could drift from the sources, or be rebuilt from a real seed by mistake,
  and nothing would fail. It now gets a drift test and the personal-shape
  scan, like `docs/planner.html`.

### Checklist

* **Dispensables**: no dead code (flake8 F401/F841 clean). One stale
  sabotage (`span-exact`) replaced, as above. Comments match the code.
* **Bloaters**: radon still rates seven functions C (11-19), the largest
  being `schedule.import_payload` (19). Left alone: each is a validation
  sequence with tests on every branch, and splitting them would scatter the
  rules.
* **Abusers**: `my_appointments` switches on role for three SQL strings.
  Left alone, because three cases with different joins read better as code
  than as a table.
* **Couplers**: none new. The route still reaches `db` directly, which is
  how every route here works.
* **Change preventers**: the slot engine exists twice (Python and the JS
  port), so a rule change is shotgun surgery by design. `build_static.py`
  is what keeps that safe, and it caught the equivalent mutant this change
  created.
* **Global data / magic numbers / naming**: nothing new. The planner's
  default view is hard-coded to September 2026 (`var view = { y: 2026, m: 8 }`),
  noted below.

### Coverage (`python -m coverage run --branch -m pytest`)

| File | Lines | Branches (partial) |
|---|---|---|
| core/database.py | 97% (3 missed: Postgres branch 36-37, 213) | 3 partial |
| domain/coffee_chats.py | 100% | 1 partial |
| domain/pounds.py | 100% | 2 partial |
| notify/coffee_notifications.py | 99% (line 242) | 1 partial |
| notify/notifications.py | 100% | 1 partial |
| every other module (23 files) | 100% | 100% |
| **Total** | **1975 statements, 4 missed** | **454 branches, 8 partial: 99%** |

`tools/` and `scripts/` are omitted by `.coveragerc`. The planner's
JavaScript is tested only in headless Chrome from file://: notifications,
seeding, rendering, the empty-seed countdown and now hostile imported
colours. Export/import UI flows and the mailto handoff are checked by
reading the source, not by running them.

### Maintenance types

* **Corrective**: zero-length/backwards bookings, wrong 409, planner XSS.
* **Adaptive**: none needed. No deprecated calls found (`utcnow` was fixed
  in the first pass).
* **Perfective**: a backwards booking now gets a 400 error that says what
  is wrong.
* **Preventive**: US phone/address shapes, drift and PII tests for
  `docs/calendar.html`, the `span-empty` sabotage, and refreshed published
  figures (`tools/refresh_figures.py`).

### Left for later

* The planner always opens on **September 2026**. That's fine for the
  personal September build, but `docs/calendar.html` is a public blank
  calendar and will open on a past month from now on. Opening on today's
  month is a one-line change. It is left to the author because the comment
  says it is deliberate.
* `token_required` does `int(payload["sub"])`. A validly signed token
  without `sub` would 500. That is only reachable with the signing key, so
  it is not fixed.
* `admin_update_user` silently ignores an unknown `role` instead of
  returning 400.

---

Static analysis (flake8, radon), a 249-test suite, and a coverage report.

```bash
python -m pytest tests/ --cov=. --cov-report=term-missing
python -m flake8 . --select=E9,F63,F7,F82,F401,F811,F841,E722 --exclude=.git
python -m radon cc . -s -n C --exclude ".git/*,tests/*"
```

The first pass of this audit fixed what was cheap and listed what was not.
This is the second pass, which went back and did the listed part: the long
parameter lists, the 513-line module, the cross-module import of private
helpers, and the signing key. Everything under **Findings** is now *fixed*
rather than *noted*, and the four bugs found on the way down are in
**Bugs found by the refactor**.

## Coverage

**249 tests, 93%.** It was 82 tests and 73% after the first pass, and 0%
before it.

| Module | Cover | | Module | Cover |
|---|---|---|---|---|
| `config.py` | **100%** | | `routes/appointment_routes.py` | 93% |
| `email_render.py` | **100%** | | `scheduler.py` | 93% |
| `offerings.py` | **100%** | | `notifications.py` | 93% |
| `routes/auth_routes.py` | **100%** | | `routes/coffee_routes.py` | 92% |
| `routes/availability_routes.py` | **100%** | | `app.py` | 91% |
| `routes/email_routes.py` | **100%** | | `coffee_chats.py` | 90% |
| `auth.py` | 98% | | `coffee_notifications.py` | 89% |
| `calendar_logic.py` | 97% | | `mailer.py` | 86% |
| `routes/user_routes.py` | 97% | | `database.py` | 81% |

The three worst modules last time were `routes/appointment_routes.py` (46%),
`notifications.py` (48%) and `routes/email_routes.py` (45%). Those were the
oldest code in the project and the least looked at, which is the combination
worth testing first — and two of them hold permission checks, and a
permission check with no test is a permission check nobody has run.

What is still uncovered is deliberate: the Postgres half of `database.py`
(the suite runs on SQLite), the SMTP half of `mailer.py` (there is no mail
server in a test), and `app.py`'s `__main__` block.

## Bugs found by the refactor

**1. `login_page.py` could not log anybody in.** *(found in the first pass,
repeated here because it explains the rest)* It built a JWT with an integer
`sub`. RFC 7519 says that is a string and PyJWT ≥ 2.10 enforces it on
decode, so the standalone server issued tokens it then rejected. `auth.py`
had the fix and a comment explaining it; the copy never got it.

**2. `datetime.utcnow()` in `auth.py` and `login_page.py`.** Deprecated and
scheduled for removal, and it returns a naive datetime that only happens to
mean UTC. The same shape of problem as the one above: a library moved, and
this code has not. Now `datetime.now(timezone.utc)`; PyJWT converts aware
datetimes itself, so nothing changes on the wire.

**3. A console that cannot draw a dash marked every email as failed.** With
no `SMTP_HOST` — the documented local-development default — `mailer` prints
the message instead of sending it. The details block puts an en dash between
a start and an end time. Under `cp437` or a bare C locale, printing one
raises `UnicodeEncodeError`, `_process` catches it, and the email is
recorded as **failed** in `email_log`, in the mode where "sending" only ever
meant printing. Now degrades to whatever the console can show.
`test_the_failure_is_real_without_the_guard` pins the underlying encode.

**4. `login_page.py` looked users up by a string id.** Once `sub` became a
string, `WHERE id = ?` was being handed `'3'` against an INTEGER column.
SQLite coerces it and matches, so it worked by luck; `auth.py` had always
converted explicitly. Now both do.

**5. Two dead locals in `public_offerings`**, left over when `_price_range`
was extracted in the first pass. Flake8 F841 caught them the moment the file
was touched again.

**6. The planner's reminder switch needed two clicks and never looked on.**
Two faults in one control, both from the same cause — two readers of one
piece of state that did not agree. The click handler asked
`notifySettings.on`; the button rendered
`notifySettings.on && Notification.permission === "granted"`. Those diverge
whenever the stored flag outlives the permission, which is what Chrome
leaves behind for a `file://` page between sessions: the button read "off",
so the first click took the *turn-off* branch and cleared a flag that was
already displaying as off. Nothing visible happened, and only the second
click turned it on. Now one predicate, `remindersOn()`, serves both, a stale
flag is reconciled at load, and the handler neither re-asks for a permission
it already holds nor asks when it is already denied. Either half of that fix
alone stops the double click, so the mutation test has to revert both to
reproduce the bug; reverting one leaves the behaviour correct.

The other half was cosmetic and worse for it. Turning reminders on changed
only the label, in `--text-faint`, beside another faint underlined link — the
state was semantically true and invisible. It is now a lit accent pill with a
dot, and the hint leads with "Reminders are ON" rather than opening on
caveats about background tabs.

**7. The 30-minute email read another timezone's clock as the local one.**
`dueSoon` (the notifications) skipped events failing `localClock(date, e)`;
`startingWithin` (the email) did not, so an event stored on EST was
announced at its EST time as though it were local and the subject
over-counted. The gatherer now applies the same rule and, rather than
silently dropping those events, counts them and says so in one line — an
omission you are told about is a caveat, one you are not is a lie.

The seeded timetable is the same defect waiting to happen: `ukZone()` is
what `localClock()` compares against, so any generated row dated on or after
25 October has to carry `GMT`. A BST label on a December event un-reminds
it, silently. The generator derives the label from the date with the page's
own rule, and a check asserts all 122 rows agree with it.

**Not a bug, but it belongs here.** The planner cannot send mail. It has no
network access under its own CSP, so the "email me" control is a `mailto:`
handing a filled-in message to whatever client is already signed in as the
account. There is no send to exercise from here and no credentials to do it
with. Everything up to that click is testable, and that is what is tested:
the real `buildReminderMail()` driven across five scenarios, each result
parsed back out of the `mailto:` and checked for address, subject and body.

**A measurement trap worth recording.** Three probes reported that the
on-state styling was not applying, and all three were wrong — a screenshot
showed it rendering correctly. Under Chrome's `--virtual-time-budget` the
CSS animation clock does not advance, so every property under `transition:`
reports its *start* value indefinitely, even one just assigned inline. The
tell is a split result: `font-weight` and `padding` apply instantly while
`color`, `background-color` and `border-color` all read as unchanged, which
looks exactly like a failing `var()` and sent me through the whole CSSOM
first. Probes that measure computed style now inject
`transition:none !important` before reading anything.

## Findings

### Bloaters

**`notifications.py` was 513 lines** because it was doing three jobs:
deciding what to say, deciding how it should look, and deciding when to wake
up. Split into three modules that each answer one question.

| | Lines | Answers |
|---|---|---|
| `notifications.py` | 320 | what Almanac says, and on what occasion |
| `email_render.py` | 206 | how a message is laid out and how a date is worded |
| `scheduler.py` | 93 | when the background sweep runs |

**Long parameter lists.** All three are now one object each.

| Was | Now |
|---|---|
| `mailer.send(kind, to, subject, text, html, appointment_id, user_id)` | `mailer.send(Message)` |
| `offerings.create(provider_id, title, duration_min, price_cents, currency, category, summary, description, level, sort_order, conn)` | `offerings.create(provider_id, OfferingDraft, conn)` |
| `coffee_chats.create_invite(host_id, guest_email, guest_name, topic, message, duration_min, expiry_days, offering_id)` | `coffee_chats.create_invite(host_id, InviteRequest)` |

Eleven arguments in a row is a thing pretending to be a signature: they
always travel together, none of them means anything alone, and every call
site was already writing them in the same order and hoping. Both new classes
carry a `from_payload` classmethod, which is where the API shape (camelCase,
strings out of JSON) stops and the domain shape starts — so the two route
handlers that used to do ten lines of `body.get()` and integer conversion
now do one line and catch one kind of error instead of two.

`offerings.update` derives its patchable columns from `OfferingDraft`'s
fields rather than repeating them, so adding a field cannot leave a column
creatable but not editable.

### Couplers

**`coffee_notifications.py` imported six underscore-prefixed helpers from
`notifications.py`.** It worked, and it was still one module reading
another's privates — the import was load-bearing while the underscore said
"do not depend on this". Those helpers were never private in spirit, only in
name. They are now public in `email_render.py`, a module whose whole purpose
is to be shared, and the two notification modules are peers using it rather
than one burrowing into the other. The one genuinely appointment-shaped
helper, `_load`, is now `notifications.load_appointment`.

### Abusers

**Conditional complexity.** Nothing outside `login_page.py` now scores above
B. `create_invite` was C(20) — its validation moved onto `InviteRequest`,
and the offering lookup and duplicate check became named helpers. `book` was
C(14), and its guard chain is now `_open_invite_for` and `_parse_start`.
`get_free_slots` was C(14) doing four things in one function; it is now
`_windows_for`, `_busy_ranges` and `_tile`. `auth_routes.register` was C(14)
— four validate-and-return pairs wrapped around the part that registers
somebody, now `_registration_problem`.

**A string sentinel used as a permission result.**
`_load_owned_appointment` returned an appointment, or `None`, or the literal
string `"forbidden"`, and both callers compared a dict against it. Three
kinds of thing out of one return, and nothing in the signature says a caller
has to check for a magic string — missing it fails *open*, which for a
permission check is the wrong direction. Now `_load` and `_may_act_on`, and
`test_a_stranger_cannot_cancel` covers it.

### Dispensables

Dead assignments in `database.py` and `routes/offering_routes.py`, an unused
import in `coffee_chats.py`. All removed; flake8 F401/F811/F841 is clean
across the project.

### Inconsistent naming

**The API used to speak two languages depending on which handler you hit.**
Guest endpoints returned camelCase from hand-built dicts; host endpoints
returned `dict(row)` straight from SQLite, so `guest_email`, `duration_min`,
`price_cents`. Fixed in the first pass: `coffee_chats.host_view` and
`offerings.owner_view` are the single serialisers, and snake_case is now
confined to the database layer.

### Magic numbers

The tunable values that matter — expiry, nudge interval, nudge cap, slot
multiples — were already named constants with the reasoning written above
them. This pass named the rest that had crept in: `DEFAULT_DURATION_MIN`,
`DEFAULT_CURRENCY`, `MIN_PASSWORD_LENGTH`, `MIN_SECRET_BYTES`,
`MIN_INTERVAL_SECONDS`, `STARTUP_DELAY_SECONDS`, `MINUTES_IN_A_DAY`.

### Global data

Module-level `bp` blueprints, `log` loggers, and the `_queue` /
`_scheduler_lock` singletons in `mailer` and `scheduler`. All deliberate —
one process, one mail queue, one timer — and all lock-guarded.

## Security

**`SECRET_KEY` no longer has a usable production default.** It signs every
session token, and the development fallback is committed, so it is public: a
deployment that kept it was one where anyone could mint a valid admin token.
Local development still needs zero setup, so the rule is that the
placeholder is fine while `DEBUG` is on and **fatal** when it is not —
`config.check_secret_key` raises at boot rather than serving forgeable
tokens. The same check enforces a 32-byte floor, because HS256 with a key
shorter than the SHA-256 digest is weaker than the algorithm it names. (That
also removed 223 `InsecureKeyLengthWarning`s from the test run, which were
burying everything else the suite had to say.)

Otherwise unchanged and re-verified: passwords hashed with Werkzeug, JWTs
HS256 with an expiry, `@token_required` / `@roles_required` on every
sensitive route, SQL parameterised throughout. Two tests worth naming:
`test_nobody_registers_themselves_as_an_admin`, since admin is the one role
that can change every other, and
`test_guest_page_needs_no_auth_and_hides_internals`, since a leaked invite
link should cost one coffee chat rather than read access to a calendar.

New: `test_guest_text_reaches_the_html_escaped`. A host types the guest's
name and it lands in an HTML email, so `email_render.escape` is the only
thing between that and a mail client.

## Bug classes

| Class | Found |
|---|---|
| Syntax | none — flake8 E9/F63/F7/F82 clean |
| Runtime | **fixed:** the JWT `sub` type, which broke every login in `login_page.py` |
| Logical | **fixed:** `is_slot_free` rejecting every multi-slot booking, reported as "someone just took that slot" |
| Integration | **fixed:** the host received two emails for one booking |
| Portability | **fixed:** `strftime("%-d")` is glibc-only; and the en dash that failed on a narrow console |
| Security | **fixed:** the placeholder signing key now refuses to boot in production |

## Maintenance classification

**Corrective** — the JWT subject type, the string-id lookup, the dead
assignments, the unused import.

**Adaptive** — `utcnow()`, and the PyJWT `sub` rule before it. Both are the
same story: a library tightened, one copy of the code adapted, the other did
not. This is the argument against `login_page.py` existing at all, and it
stays only because it is documented as runnable alone with its own database
— its complexity is left as-is, since churning a standalone demo for style
is how the divergence that caused these bugs starts.

**Perfective** — the three-way split of `notifications.py`, the three
parameter objects, the complexity extractions. None of it changes behaviour;
all of it changes the cost of the next change. The 249 tests are what made
it safe to do: every one of them passed before the refactor started and
after it finished.

**Preventive** — the suite, and specifically the tests that pin failures
that already happened: `test_a_booking_longer_than_one_slot_is_free` and
`test_a_booking_cannot_straddle_a_taken_slot` both fail against the original
`is_slot_free`; `test_the_host_is_not_told_twice_about_a_coffee_chat` fails
against the original booking path; `test_production_refuses_to_start` fails
against the original `config.py`.
