🤖 Intake agent: spec v3

**Status:** Complete, 0 blocking questions, 0 non-blocking
**Plan written by:** mixed (client brief, project manager spec and head developer notes), for information only

## 1. Summary
A mobile-first web app where students log caffeinated drinks (from a catalogue or their own custom drinks), see an estimate of the caffeine still in their body, and get told when it is likely safe to sleep and when they pass a daily limit. It also keeps a ranked list of each user's favourite drinks. It is for Thando and her friends first, then a campus pilot of about 30 students, and it solves the problem of not knowing how much caffeine you have had and lying awake because of it. Where the three plan documents contradicted each other, and where the architect found gaps, the suggested answers were accepted automatically in an autopilot run and are tagged `[assumed]` for a human to review.

## 2. Users and roles
| Role | What they can do | Source |
|---|---|---|
| User (student) | Has their own account and drink log. Logs, edits and deletes drinks, adds custom drinks, sees their caffeine estimate and curve, sets bedtime, rates drinks, sees top 5 favourites and the 7-day summary. Anyone who can open the app can sign up. | [plan] (open sign-up [assumed]) |
| Friend (another user) | Can be added by username. Once the request is accepted, both people see each other's top 5 drink names and average ratings, nothing else. | [plan] (accept rule, visibility and mutual sharing [assumed]) |

No admin role is mentioned in the plan. The catalogue is seeded, not user-managed. [plan]

## 3. User stories
| ID | As a... I can... so that... | Priority | Source |
|---|---|---|---|
| US1 | As a user, I can create an account and sign in with a username and password, so that I have my own drink log | Must | [plan] (method and account rules [assumed]) |
| US2 | As a user, I can log a drink from a catalogue with a size and a time (default now, can be set to earlier today), so that my intake is recorded (PM M1; client "log in a few taps") | Must | [plan] |
| US3 | As a user, I can add my own custom drink, saved to my account, so that I can log it again next time (PM M2) | Must | [plan] (fields [assumed]) |
| US4 | As a user, I can edit or delete a logged drink from today or yesterday, so that I can fix mistakes (PM M3; client "delete") | Must | [plan] (what an edit can change [assumed]) |
| US5 | As a user, I can see how much caffeine is in my system right now in mg, so that I know whether to stop (PM M4) | Must | [plan] (model [assumed]) |
| US6 | As a user, I can see today's caffeine curve with a bedtime marker and the estimate at bedtime, so that I can see how it wears off (PM M5) | Must | [plan] (model [assumed]; bedtime after midnight [assumed]) |
| US7 | As a user, I can set my own bedtime (default 23:00), so that the marker fits my day (PM M5) | Must | [plan] |
| US8 | As a user, I can see the time I am safe to sleep (the time the estimate falls below 50 mg), so that I know when to go to bed (PM M6) | Must | [plan] (model [assumed]) |
| US9 | As a user, I am warned when the day's caffeine reaches 400 mg, so that I can stop (PM M7) | Must | [plan] (threshold [assumed]) |
| US10 | As a user, I can see my top 5 favourite drinks, ranked by my average star rating, so that I know what I like (PM M8; client "top 5") | Must | [plan] (ranking rule [assumed]) |
| US11 | As a user, I can rate a logged drink from 1 to 5 stars after logging it, so that my favourites reflect what I like (PM S1; client) | Should | [plan] (kept in scope and per-entry rating [assumed]) |
| US12 | As a user, I can see total caffeine per day for the last 7 days (PM S2; client) | Should | [plan] |
| US13 | As a user, I can add a friend by username and see their top 5, so that we can compare (PM S3; client) | Should | [plan] (rules [assumed]) |
| US14 | As a user, I can see which drink I have most often, shown as a separate stat from the top 5 (client) | Could | [plan] (separate stat [assumed]) |

## 4. Acceptance criteria
**US1 Account**
- Each user sees only their own drinks, custom drinks and log. [plan]
- A user signs up and signs in with a username and password. The password is stored hashed. [assumed]
- There is no Google sign-in. [assumed]
- Anyone who can open the app can sign up. [assumed]
- A username is 3 to 30 characters, letters, digits or underscores only, unique, and not case-sensitive. [assumed]
- A password is 8 to 128 characters. [assumed]
- A sign-in lasts 30 days or until the user signs out. [assumed]
- There is no password reset in the pilot. [assumed]

**US2 Log a drink**
- The user can pick a drink from the catalogue and the caffeine amount fills in automatically from the drink and the size. [plan]
- The user chooses the size in ml, from preset sizes or by typing a size in ml; a 250 ml and a 500 ml serving of the same drink give different caffeine amounts. [plan] (preset sizes and typed size [assumed])
- A size is a whole number from 1 to 2000 ml. [assumed]
- Time defaults to now and can be changed to an earlier time today. [plan]
- Logging a drink takes a few taps on a phone. [plan]
- The caffeine amount stored for the entry is worked out from the logged size. [plan]

**US3 Custom drinks**
- The user can add a drink by entering a name, a serving size in ml and the caffeine in mg for that serving. [assumed]
- The name is 1 to 60 characters. The caffeine is a whole number from 1 to 1000 mg per serving. The serving size is a whole number from 1 to 2000 ml. [assumed]
- The app stores the drink as mg per 100 ml and works out the caffeine from whatever size is logged. [assumed]
- The custom drink is saved to that user only and appears in their list next time. [plan]

**US4 Edit or delete**
- The user can edit or delete a drink logged today or yesterday. [plan]
- Drinks older than yesterday cannot be edited or deleted. [plan]
- An edit can change the drink, the size and the time, and the caffeine is worked out again. [assumed]
- An edited entry stays on its original day (Africa/Johannesburg), and its time cannot be in the future. [assumed]
- After an edit or delete, the current estimate, curve and daily total update. [plan]

**US5 Caffeine now**
- The main screen shows the current estimated caffeine in mg. [plan]
- The calculation uses exponential decay with a half-life of 5 hours, summed over all of the user's drinks. [assumed]
- Amounts are shown in whole mg, but the 50 mg and 400 mg checks use the unrounded value. [assumed]
- Unit tests cover worked examples: one drink, two overlapping drinks, a drink logged in the past, and a drink logged just before midnight. [plan]

**US6 Curve and bedtime**
- A graph of today shows the estimate rising when a drink is logged and falling over the day. [plan]
- The graph has a bedtime marker, and the estimated mg at bedtime is shown. [plan]
- Bedtime is per user and defaults to 23:00. [plan]
- A user can set any bedtime. A bedtime from 12:00 to 23:59 is on today's date. A bedtime from 00:00 to 11:59 is on today's date if that time is still ahead, otherwise on tomorrow's date. [assumed]
- The graph runs from 00:00 to 24:00 today, and continues to the bedtime when the bedtime falls on tomorrow's date. [assumed]

**US7 Bedtime**
- A user can change their bedtime; a new user starts at 23:00. [plan]

**US8 Safe to sleep**
- The app shows the time at which the estimate falls below 50 mg. [plan]
- The time is shown in Africa/Johannesburg time. [plan]

**US9 Daily limit warning**
- A visible warning is shown when the caffeine logged today reaches 400 mg. [assumed]
- "Today" runs from midnight to midnight Africa/Johannesburg time. [plan]

**US10 Top 5**
- The user sees at most 5 drinks, ranked by the user's average star rating. [assumed]
- A drink needs at least 3 ratings from the user to be ranked. [assumed]
- Ties are broken by more ratings first, then by name A to Z. [assumed]
- The top 5 covers the last 90 days, because ratings are deleted with their log entries. [assumed]

**US11 Ratings** (Should, listed because US10 depends on it)
- After logging a drink the user can give it a whole-number rating from 1 to 5. [plan]
- Each log entry can have one rating. [assumed]
- The user can add or change the rating while the entry can still be edited (today and yesterday). [assumed]
- The rating stays with the entry if the entry is edited, and is deleted when the entry is deleted, including when it is deleted after 90 days. [assumed]

**Every estimate**
- Every estimate shown is labelled "rough estimate, not medical advice". [plan]

## 5. Business rules
- Caffeine decay model: exponential decay, half-life 5 hours. The 6-hour "completely gone" and linear-decay versions are dropped. [assumed]
- Safe-to-sleep threshold: 50 mg. [plan]
- Daily limit warning threshold: 400 mg of caffeine logged today. [assumed]
- Daily total = caffeine logged in the day, where a day is midnight to midnight Africa/Johannesburg time. [plan]
- Default bedtime 23:00, set per user. [plan]
- Bedtime date: 12:00 to 23:59 is today's date; 00:00 to 11:59 is today's date if still ahead, otherwise tomorrow's date. The graph runs 00:00 to 24:00 today and continues to the bedtime when it falls on tomorrow's date. [assumed]
- A drink can be logged at "now" or any earlier time today. [plan]
- Edit and delete only for today's and yesterday's drinks. [plan]
- An edit can change the drink, size and time, the caffeine is worked out again, the entry stays on its original day, and its time cannot be in the future. [assumed]
- Star rating is a whole number from 1 to 5. [plan]
- Each log entry has at most one rating. A rating is added or changed only while the entry can be edited, stays with the entry on edit, and is deleted with the entry. [assumed]
- Top list shows 5 drinks, ranked by average star rating, and a drink needs at least 3 ratings to be ranked. Ties: more ratings first, then name A to Z. [assumed]
- The most-logged drink is shown as a separate stat. Ties: the drink had most recently. [assumed]
- The top 5 and the most-logged drink cover the last 90 days. [assumed]
- Weekly summary covers the last 7 days, one total per day. [plan]
- The last 7 days means today and the 6 days before it, with 0 for days without drinks. [assumed]
- Catalogue seeded with about 20 common South African drinks, including the client's list (Red Bull, Monster, Score, Dragon, filter coffee, espresso, cappuccino, Coke, tea). [plan]
- Each catalogue drink offers preset sizes, and the user can also type a size in ml. [assumed]
- Sizes are whole numbers from 1 to 2000 ml. [assumed]
- Custom drink: name 1 to 60 characters; caffeine a whole number from 1 to 1000 mg per serving. [assumed]
- Caffeine per 100 ml for the seed drinks comes from manufacturer labels or published figures, and a human checks them before launch. [assumed]
- Catalogue caffeine is stored as mg per 100 ml; the caffeine for an entry is worked out from the size logged. Custom drinks work the same way. [plan]
- Amounts are shown in whole mg, but the 50 mg and 400 mg checks use the unrounded value. [assumed]
- Store all times in UTC, display in Africa/Johannesburg. [plan] [default]
- Data retention: log history is deleted after 90 days. [assumed]
- Expected users: about 30 students. [assumed]
- Account rules: anyone can sign up; username 3 to 30 letters, digits or underscores, unique, not case-sensitive; password 8 to 128 characters; a sign-in lasts 30 days or until sign-out; no password reset in the pilot. [assumed]
- Friend requests must be accepted by the other user. Once accepted, both people see each other's top 5 drink names and average ratings, and nothing else; before that, neither sees anything. [assumed]
- The receiver can decline a request, the sender can cancel it, and either person can remove the friend later. All three delete the friendship record, and a new request can be sent afterwards. [assumed]
- No paid services, no extra infrastructure. [plan]
- Not a medical app; a rough idea only. [plan]

## 6. Data
| Entity | Key fields | Source |
|---|---|---|
| User | id, username (unique, case-insensitive), password hash, bedtime (default 23:00) | [plan] (username and password, and rules [assumed]) |
| Session | user, sign-in lasts 30 days or until sign-out | [assumed] |
| Drink | id, name, owner (none for catalogue, a user for custom), caffeine in mg per 100 ml, preset sizes (ml) | [plan] (custom drink entry fields, limits and preset sizes [assumed]) |
| Log entry | id, user, drink, size in ml, time consumed (UTC), caffeine mg calculated from size | [plan] |
| Rating | one per log entry, stars 1-5, deleted with its log entry | [plan] (per-entry link and deletion [assumed]) |
| Friendship | requesting user, receiving user, status (pending or accepted); declined, cancelled and removed friendships are deleted | [assumed] |
| Retention | log history older than 90 days is deleted, with its ratings | [assumed] |

## 7. Screens
| Screen | Who uses it | What's on it | Source |
|---|---|---|---|
| Sign in / sign up | User | Username and password form, sign out | [assumed] |
| Home / now | User | Caffeine in system now (mg), safe-to-sleep time, daily limit warning, today's curve with bedtime marker and estimate at bedtime, "rough estimate, not medical advice" label | [plan] |
| Log a drink | User | Catalogue list, size, time (default now), save | [plan] |
| Add custom drink | User | Name, serving size in ml, caffeine in mg for that serving | [plan] (fields [assumed]) |
| Today's / yesterday's log | User | List with edit (drink, size, time) and delete, and star rating | [plan] (edit fields [assumed]) |
| Favourites | User | Top 5 drinks by average rating, most-logged drink stat | [plan] (rule [assumed]) |
| 7-day summary | User | Total mg per day for the last 7 days | [plan] |
| Friends | User | Add friend by username, accept or decline requests, cancel a sent request, remove a friend, see friends' top 5 | [plan] (rules [assumed]) |
| Settings | User | Bedtime | [plan] |

## 8. Platform and stack
- Platform: responsive, mobile-first web app that works on phones; no native app. [plan] [default]
- Backend: Python 3.12, FastAPI, one backend. [plan] [default]
- Database: SQLite via SQLAlchemy, Alembic migrations. [plan] [default]
- Frontend: React + Vite, TypeScript, one frontend. [plan] [default]
- Login method: username and password, hashed. No Google sign-in for the pilot. [assumed]
- Tests: pytest, including unit tests of the caffeine maths with the four worked examples in US5 [plan]; Playwright for end-to-end. [default]
- Packaging and CI: Docker + docker compose, GitHub Actions on every PR. [default]
- Cost: no paid services. [plan]
- Deployment: out of scope for the prototype. [default]

## 9. Out of scope
- Any medical advice. [plan]
- Payments. [plan]
- A native app. [plan]
- Notifications of any kind (push, email, SMS). The warning and safe-to-sleep time appear on screen only. [assumed]
- Barcode scanning. [assumed]
- Google sign-in. [assumed]
- Password reset. [assumed]
- Deployment. [default]

## 10. Open questions
None. All 17 questions so far were answered by the orchestrator's autopilot acceptance of the suggested answers (Q1 to Q11 in v2, Q12 to Q17, asked by the architect, now).

## 11. Changes since last version
All changes come from the second `🤖 Orchestrator (autopilot)` comment accepting every suggested answer to the architect's questions Q12 to Q17. Everything below is tagged `[assumed]`.
- Q12: bedtime can be any time. 12:00 to 23:59 is on today's date; 00:00 to 11:59 is today's date if still ahead, otherwise tomorrow's. The graph runs 00:00 to 24:00 and continues to a bedtime on tomorrow's date. Added to US6 and section 5.
- Q13: an edit can change the drink, size and time, with caffeine worked out again. The entry stays on its original day and the time cannot be in the future. Added to US4, section 5 and the Log screen.
- Q14: each log entry has one rating, which can be added or changed while the entry is editable, stays on edit, and is deleted with the entry (including after 90 days). So the top 5 and most-logged drink cover the last 90 days. Added to US10, US11, section 5 and the Rating data row.
- Q15: once accepted, both people see each other's top 5. The receiver can decline, the sender can cancel, and either can remove the friend; each deletes the friendship record, and a new request can follow. Updated sections 2, 5, 6 and the Friends screen.
- Q16: account rules added: open sign-up; username 3 to 30 letters, digits or underscores, unique, not case-sensitive; password 8 to 128 characters; 30-day sign-in or until sign-out; password reset out of scope. Added to US1, section 5, the Session data row and section 9.
- Q17: input limits, tie-breaks and rounding added. Sizes 1 to 2000 ml; custom caffeine 1 to 1000 mg per serving; custom names 1 to 60 characters; top 5 ties by more ratings then name A to Z; most-logged tie by most recently had; last 7 days is today plus the 6 before with 0 for empty days; whole-mg display with unrounded 50 mg and 400 mg checks. Added to US2, US3, US5, US10 and section 5.
- Section 10 is empty and no `[pending Q#]` tags remain, so the status stays Complete.

