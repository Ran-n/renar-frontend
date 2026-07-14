[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/10 13:55:42.679485 )
[//]: # (+ Revised: 	2026/07/13 08:41:01.324915 )
[//]: # ( ---------------------------------------------------------------------- )

# Backlog

Known gaps and follow-ups, not yet scheduled. Some entries are the frontend
half of a gap tracked in xoutaim-backend's `docs/backlog.md`.

## Performance / responsiveness

- **Make the app snappier; find and fix perceived delays.** Several
  interactions feel sluggish — view switches, opening title/episode pages,
  and anything that blocks on an API round trip before rendering. Audit
  where the UI waits synchronously on `api_client` calls, show cached or
  skeleton content immediately and fill in data as it arrives, batch or
  parallelize per-item requests (e.g. one request per row/poster), and
  cache images and rarely-changing lookups client-side. Backend-side
  latency has its own entry in xoutaim-backend's `docs/backlog.md`.

- **Minimize API calls; cache aggressively.** Don't re-fetch data the
  client already has: keep a client-side cache of API responses (library,
  profile, title/episode details, lookups) and reuse it when navigating
  back to a view instead of re-requesting everything; invalidate or
  refresh only what an action actually changed. Coalesce duplicate
  in-flight requests for the same resource.

## Next iteration: new trackable media types

- **Concerts and live events.** Track attendance at concerts/gigs,
  including multi-act events (festivals, package tours) with their own
  lineup. Doesn't fit the existing movie/series/book model: no TMDB id,
  no episodes/seasons, and status should be "attending/attended" rather
  than a watch/read status; needs venue + date fields instead of a
  release date. Candidate data source: **Ticketmaster Discovery API**
  (free self-serve key, 2 req/s / 5000 req/day, covers event/venue/date/
  lineup search) — see https://developer.ticketmaster.com/products-and-docs/apis/discovery-api/v2/.
  Songkick has richer gigography data but no longer issues hobbyist API
  keys (partnership/license fee required as of 2026). Setlist.fm has a
  free API but is post-hoc (setlists after the show) — useful as a
  secondary source once an event is marked attended, not for discovery.
  Bandsintown API keys are scoped per-artist, not usable as a general
  search API.

- **Museums and works of art.** Track visits to museums/exhibitions and
  individual works of art seen. Similar shape problem to concerts: no
  TMDB id, no episodes, a work of art may not have a fixed "release
  date" (e.g. undated or centuries-old pieces), and a museum visit may
  cover many works at once (visit-level vs. work-level tracking need to
  be reconciled). Needs its own data source for artwork/exhibition
  metadata (e.g. Wikidata/Wikimedia Commons structured data, or a
  museum-specific API such as the Rijksmuseum, Met, or Art Institute of
  Chicago APIs) — not yet researched in depth.

- **Monuments, landmarks, and cities visited.** Track travel-style
  "been there" items — monuments, landmarks, cities/places visited —
  same shape problem again: no TMDB id, no release date, and place-level
  data spans a huge range of granularity (a city vs. a single monument
  within it). Candidate data sources: Wikidata/Wikipedia (structured
  place data, coordinates, images) or OpenStreetMap/Nominatim for
  landmark lookup; not yet researched in depth.

## Features

- **Premium-only ranking/badges (TV Time-style).** UI half of the backend
  entry in xoutaim-backend's `docs/backlog.md`: a leaderboard/ranking view
  and a set of unlockable badges for premium users, based on watch activity
  (episodes/films watched, streaks, ratings, completions). Needs new UI
  surfaces (profile badge shelf, ranking/leaderboard view) distinct from the
  existing single premium/verified badge rendered via `branding.py`'s
  `badge_icon()`/`premium_icon()`. Blocked on the backend data model and
  scope decisions (global vs. friends-only ranking, fixed badge set vs.
  tiers) landing first.

## TV Time import (`views/import_view.py`)

- **A lost/failed import is rendered as success.** `poll_status()`
  ([import_view.py:30](../src/xoutaim_frontend/views/import_view.py#L30))
  treats any `finished: true` status with no `error` as a completed import
  and shows "Import complete ✓". If the backend process restarts mid-import,
  `/import/tvtime/status` falls back to `{"stage": "Never run", "finished":
  true}` (no error, no summary) — which renders as success with all-zero
  counts instead of prompting the user to retry. Needs the backend to
  distinguish "never run" from "lost mid-run" (see corresponding backend
  backlog entry) before this can be fixed correctly on this side.
