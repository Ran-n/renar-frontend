<!--
+ Authors: 	Ran# <ran.hash@proton.me>
+ Created: 	2026/07/09 08:10:02.006265
+ Revised: 	2026/12/29 21:59:46.596593
-->

# Design decisions

[README](../README.md) · [User guide](user-guide.md) · [Development guide](development.md) · **Design decisions** · [The name and the mark](name-and-mark.md) · [Play Store listing](play-store-listing.md)

Non-obvious architectural and tuning choices, grouped by area, with the
reasoning behind each so future changes don't accidentally re-break the
original problem. Using the app is in the [user guide](user-guide.md); setup, builds and tests in the [development guide](development.md).

## Rendering & data loading

### Chunked ("lazy") list rendering instead of rendering everything up front

`views/lazy_list.py` renders `CHUNK_SIZE` (15) rows at a time, and appends
the next chunk when the user scrolls near the bottom (`_PRELOAD_PX` = 900px
early, so the next batch is ready before the user hits the end).

**Why:** a large library rendered and poster-fetched in one pass means a
slow first paint proportional to library size. Chunking bounds first-paint
work to a screenful regardless of how many items the user is tracking.

**Non-obvious edge case handled:** `on_scroll` only fires once the user
actually scrolls, so if the first chunk doesn't overflow the viewport
there'd be no scroll event to trigger loading the rest. `fill_chunked`
works around this by loading chunks synchronously up front until the
estimated content height exceeds the viewport, using a conservative
`_MIN_ROW_PX` (60px) lower bound so it doesn't over-fetch on a tall window
(the smallest real row across the views using it is a ~72px card). A
`GridView` row is estimated from its cell instead (`_estimated_row_px`: page
width / columns / `child_aspect_ratio`, times a 0.75 safety share): poster
cells are around 190px tall on a phone, and the 60px floor built 120 Library
tiles up front for a screen that shows about 15.

**Rows are update boundaries (`isolate`):** every row `fill_chunked` builds
is marked isolated, so Flet skips its inside when a parent updates.
`page.update()` (about 230 call sites, plus Flet's automatic update after
every event handler that didn't call one) diffs the whole page on the event
loop, including every screen still in the navigation stack. With 150 Library
tiles each diff took 70–120 ms on a desktop, several times that on a phone,
and nothing else runs meanwhile. Measured on a 150-item library, desktop:
scrolling the Library spent 7.6 s of an 8 s window in diffs before, 0.15 s
after; opening a title from it, 442 ms before, 53 ms after. The cost: a
change made inside a row after it is on screen needs that control's own
`update()`. Code that is handed a control without knowing where it lives
(`run_action`'s `busy_control`, Explore's add button) calls
`update_with_row(page, control)`, which does both. A new in-row change must
do the same, or it silently won't show.

**`CHUNK_SIZE` is 15, down from 30:** sending a step holds the event loop
for as long as its rows take to serialize (30 poster tiles: 70 ms on a
desktop, several times that on a phone). Half the rows per step halves the
longest pause while a list fills; the loop takes taps between steps. The
total work is the same, and page diffs between steps are cheap now that rows
are isolated.

**Lists that are not the scrollable fill progressively
(`fill_progressively`):** a season's episode rows sit in a Column inside
the title page's own scrolling body, so no scroll event can drive
`fill_chunked` there, and the rows were all built and sent in one block: 120
ms for 61 episodes on a desktop, and seasons run to hundreds. The first 20
rows are set at once and the rest follow from a worker thread, 20 per turn of
the loop. Returning from an episode restores the scroll offset right after
the build, which needs every row in place, so that one load passes
`first=len(eps)`. `cancel_fill(column)` stops a fill before something else (a
loading row, an error) is put in its place. Episode rows are isolated like
list rows; each row's callbacks send their changes with
`update_with_row(page, row)`. Checking an episode cost three whole-page diffs
of about 33 ms each on a desktop before, about 10 ms in total after.

**One changed item swaps one row (`replace_row`):** the Library's
favorite / status / next-episode actions rebuild only the affected tile.
Re-rendering the grid for it rebuilt and re-sent every tile on screen and
jumped back to the top. `replace_row` returns False when the list was
refilled or is mid-append, and the caller falls back to a full render; an
item that stops matching the active filter still re-renders, since the
rows after it shift.

**Generation counter:** each call to `fill_chunked` bumps a generation
number stored on the column. If the user switches a filter while a
background chunk-append is mid-flight (e.g. seconds into a network call),
the stale thread checks the generation before appending and bails instead
of splicing old-filter rows into the new list.

**Server-side pagination via `load_more`:** `fill_chunked` originally only
chunked an already-fully-fetched `items` list. The library and
following/followers views now hold libraries too large to fetch in one
call, so `fill_chunked` accepts an optional `load_more` callback: when the
locally-held `items` run out, it's called from a background thread (safe
for a blocking network request passing `limit`/`offset`) to fetch the next
page from the backend; an empty/falsy return means the server has nothing
left, and no further calls are made. `suffix` controls append once,
after the real items are fully exhausted — used instead of tacking a
trailing control onto `items` itself, since `load_more` results get
appended to the end of `items` and would land past a control placed there.

**Grid column count must check `runs_count` before `max_extent`:** a
`GridView` can size its columns either from a fixed `runs_count` (Library)
or by fitting as many `max_extent`-wide tiles as fit (Explore). The
end-of-list row-padding logic (`_gridview_columns`/`_end_tile_row`) needs
the real column count to know how many filler tiles to pad a short last
row with and to center the end-of-list tile within its own row; checking
only `max_extent` silently returned 0 columns for a `runs_count`-based
grid, so Library's trailing row padding never applied. Both of
`lazy_list.py`'s end-of-list append sites (the chunked scroll-completion
path and the short-list-that-never-overflows tail path) must call the
same `_end_tile_row()` helper — the two were once out of sync because a
find/replace only matched one call site's exact indentation.

### Home view fetches a ceiling, but renders a height-derived count

`home_view` fetches up to `_MAX_FETCH` (20) "watching" items, but only
renders as many hero-adjacent/plain rows as `_visible_row_count` estimates
will fit above the fold, given `page.height` and a set of measured/estimated
row heights. It re-renders (not refetches) off the already-fetched list on
`page.on_resize` — a rotate, window resize, or desktop drag changes how many
rows fit without needing another round trip.

**Why:** a fixed row count (previously 5/6) either wastes space on a tall
screen or forces a scroll to reach "See full library" on a short one. Flet
gives no pre-layout measurement, so the row/hero/footer heights are
estimates rather than exact — `body`'s own scroll stays as the safety net
for a screen shorter, or a row taller, than assumed.

### Home's first load: auto-retry on failure, plus a defensive re-paint kick

Two mitigations in `home_view.py`, both added without a reproduced
stack trace (a black-screen-on-first-load report with no Python-side
exception anywhere in the console) — safety nets against the observed
*symptom*, not confirmed fixes for a root cause that's still unknown:

- If the very first fetch fails (backend mid-restart, a dropped
  connection right as the app starts) and nothing has ever rendered,
  `refresh()` retries automatically with backoff (2s/5s/10s). If all
  three attempts fail too, `body` is repainted with a "Cannot reach
  server" error state instead of the loading spinner — a 2026-09-30 fix,
  since the retry alone still left the spinner up forever once its own
  budget ran out. Previously the only way out was the user noticing and
  manually navigating away and back, which happens to force a fresh
  `build_view()` call and thus a fresh fetch.
- The first successful `render()` schedules one extra `page.update()`
  ~400ms later. Guards against a possible client-side (Flet/Flutter
  canvas) first-paint race that Python has no visibility into — the
  fetch succeeded and `render()`/`page.update()` ran normally by every
  Python-side signal, so if this class of bug recurs despite the kick,
  the next step is reproducing it live (Playwright against the web
  renderer) rather than another blind mitigation.

### Every loading placeholder must be repainted on every exit path, including early returns

Every `api_client.py` call is bounded by the shared client's 15s httpx
timeout, so no single HTTP call can hang a screen forever — the only way
a view gets permanently stuck on its `loading_row()`/loading-overlay
state is a *frontend* bug: an exception escaping a `page.run_thread`/
`page.run_task`-dispatched function uncaught, or a caught exception whose
handler forgets to swap the placeholder for real content/an error state
and call `page.update()`. A 2026-09-30 audit (prompted by two real
incidents — see `episode_nav.py`'s `go_to()` season-boundary early
returns, and Home's retry-exhaustion case above) swept every screen that
shows a loading placeholder plus every dialog, every `busy`-flag, and
every `run_action()` call site for this exact shape, and fixed two
confirmed gaps and one adjacent one (`list_custom_themes()` in
`branding/themes.py` could raise on corrupted stored JSON outside its own
try/except, silently killing an awaiting caller's coroutine).

**Why this is worth a standing rule, not just two bug fixes:** the
failure mode is easy to introduce and easy to miss in review — a
plausible-looking early return (`notify(...); return`) reads as complete
because it *does* inform the user, just transiently (a snackbar), while
leaving the persistent UI (the spinner) untouched. Any new background-load
function should audit every one of its exit paths — not just the happy
path and the "main" error case — for whether the loading placeholder gets
replaced.

### Per-view result cache: stale-while-revalidate, and no rebuild when fresh data is identical

`ApiClient` keeps the last-good result per view/query key
(`cache_get`/`cache_set_changed`). A view paints the cached result
instantly on open, fetches fresh data in the background, and only rebuilds
its controls when `cache_set_changed` reports the fresh payload actually
differs from what's already on screen.

**Why:** switching tabs used to mean a loading spinner for data the user
had already seen; painting the cached list first makes navigation feel
instant. The change check matters just as much: most background refreshes
return byte-identical data, and rebuilding a few hundred controls (plus a
full page update) to display the same pixels is wasted CPU and a visible
flicker. Error paths deliberately keep the stale-but-valid render instead
of replacing content the user is reading with an error message.

### Every view returns its `ft.View` before any `api_client` call resolves

No route factory in `main.py`'s `routes` dict blocks on the network: each
one builds its controls (static content plus a `loading_row()` placeholder
for anything data-dependent) and returns immediately, then kicks off
`page.run_thread(load)` (or `page.run_task` for async work) to fetch and
repaint. `home_view.py` goes further with the stale-while-revalidate
pattern described above; most other views just show `loading_row()` where
the fetched content will go.

**Why:** `route_change()` calls the view factory synchronously and expects
an `ft.View` back — a factory that blocks on `api_client` would freeze
navigation itself, not just the content inside the new view. This was
already the convention almost everywhere; the two screens found not
following it, `export_data_view.py`'s status banner and
`import_view.py`'s source picker, showed either nothing or an empty
bordered box for the round trip instead of the shared spinner. Both now
seed their container with `loading_row()` and swap in the real content
once the first response lands, matching every other view.

### Posters and avatars load by URL, not fetched-and-embedded server-side

`ApiClient.poster_src`/`image_src` build an absolute, client-fetchable URL
(catalog pictures are Renar's own `/images/...` routes, so they are same-origin;
backend paths get the base URL prefixed) and every `ft.Image`
uses that URL directly as `src`. Flet's own client fetches, decodes and
caches each image itself.

**Why:** an earlier version fetched every poster's bytes server-side
(Python), base64-encoded them, and inlined the resulting string into the
control tree (`ft.Image(src=<base64>)`). That meant every `page.update()`
for a chunk of rows had to serialize and transmit the full image bytes as
text — for Explore/Library's `w342` posters, up to ~1.2 MB of base64 per
30-row chunk — and the client still had to decode it into a bitmap. This
cost was paid on every render, even with a warm server-side cache, since
the bottleneck was the embed-and-retransmit step, not the fetch. Routing
through the same-origin proxy instead of TMDB's own domain keeps the
original base64 approach's main benefit (no third-party-domain CORS/ad-block
exposure) without paying the transport/decode cost on every chunk.

### A poster's icon waits behind its image

`ft.Image` shows nothing while its URL loads and has no on-load event.
`poster_image()` (`views/ui.py`) draws the fallback icon under the image in a
`Stack`, so a slow, stuck or failed fetch shows the icon, and the image covers
it whenever it arrives. The icon is positioned and the `Stack` passes its
constraints through, so the image still fills the tile exactly as if it were
its only child.

**Why not a timer:** one used to swap the image for the icon 15 s after a
network fetch began. With no load event it couldn't tell a stuck fetch from a
finished one, so posters that had loaded fine turned into icons.

### Latest click wins: stale fetch responses never render

Views with user-switchable filters (library, explore, upcoming) stamp each
refresh with a token (`latest["token"] = object()`) and re-check it after
the fetch; a response belonging to a superseded click is dropped without
rendering or notifying.

**Why:** rapid filter/tab clicks fire overlapping background fetches that
can complete out of order — without the guard, a slow stale response
repaints *over* the newer one, which looks like the app "remembering" the
previous click and applying both. This complements `fill_chunked`'s
generation counter, which protects chunk appends within one fill but not
two competing fills. Searches (Social, relinking a title) follow the same
rule, failures included. A failed later page is not the end of a list: the
next scroll asks again.

Upcoming's history (`views/home/upcoming_history.py`) also drops rows it
already has, and asks for the oldest day again: a server that cuts a page in
the middle of a day would otherwise lose the rest of it.

### One tap sends one request (`views/single_action.py`)

A control that creates something (a comment, a review, a list, a rewatch)
runs through `SingleAction`, which ignores a call while the previous one is
still running.

**Why:** disabling the button isn't enough: the second tap is already on its
way when the first is handled, and it posted everything twice.

### A dialog is closed by name (`views/ui.py: close_dialog`)

No view calls `page.pop_dialog()`: each closes its own dialog (a test checks
it).

**Why:** Flet keeps dialogs and SnackBars in one list and `pop_dialog` closes
the last one open. A failed save shows its error over the dialog, so the retry
that worked closed the error and left the dialog open, and saving once more
made a second list.

### Deleting for good asks first (`views/confirm_dialog.py`)

Deleting a comment, a review, a list or every notification, and unmarking a
whole season or show, opens the same question, closed by its first answer. Removing one watch from its history asks
inside its own row, as it is already in a dialog.

**Why:** none of these can be undone, and their buttons sit next to harmless
ones.

### The next episode is marked, not counted (`views/next_episode.py`)

Home's card and the library's menu mark the episode itself (`set_episode`),
then read the show back. The server alone finishes a show, with one exception:
a count kept by hand (the episodes aren't known, or weren't marked one by one),
whose reaching the total of a show that has ended sends `completed`. On one that
may go on, a message says that was the last episode known so far.

**Why:** they used to send only the counter, so the watch had no history row,
counted in no statistic, and a still-airing show turned "Finished". The
server's recount only knows marked episodes, so a counter typed in by hand is
sent back when it would fall, and a paused show goes back to watching.

### An ended session's answers are dropped

Every request remembers the session it was sent in (`ApiClient._send`). When
the account signed out meanwhile it raises `StaleSessionError` instead of
answering; `handle_401` swallows that one silently. A 401 for a token replaced
meanwhile in the same session (a password change) is sent again once, with the
new token.

**Why:** a slow answer that landed after signing out refilled the result cache
the sign-out had emptied, so the next account's first paint showed the
previous one's data, and a late 401 of the old token signed the new one out.

**In the Rust app** a 401 also waits for a password change that is under way
(`Memory::renewal`, `rust/crates/platform/api/src/session.rs`), because the
server refuses the old token before the new one has arrived. The server's news
open again with the new token in the same way. Only the change itself doesn't
wait: its own 401 is a mistyped password.

### Comment threads load after the embedding page paints

`build_comments` returns immediately with a spinner and fetches the thread
on a background thread; the title/episode page never waits on the comments
round-trip before painting the header, details and episode list it already
has.

### Rating changes patch the comment thread's cache in place, not a refetch

`build_comments` exposes `refresh_my_rating(value)`, which walks the
already-fetched `latest_cms` (including replies), sets `author_rating` on
whichever comment(s) have `mine: True`, and repaints — no `GET /comments`
round trip. `episode_watch_handlers.py` and `title_view.py` call it from their
rating-save callbacks whenever `cached["comments"]` has already been built.

**Why:** rating happens through a separate widget
(`rating_widget.py`/`open_rating_dialog`) with no path back into the
comments thread's own state, so without this the viewer's own comment (and
any share card generated from it) would show a stale grade until the
thread happened to reload on its own (see "Comment threads load after the
embedding page paints" above) — e.g. navigating away and back. A full
refetch would also work but costs a round trip to re-fetch data the
frontend already has: the new rating value is already known at the
callback site, and the only reader of a *different* user's rating on the
same title is a different comment entirely (`mine` scopes the patch
correctly since the backend keys `author_rating` per-commenter, not
per-viewer).

### Genres arrive as `list[str]`, never a comma-joined string

Every API payload that carries genres (`/media` entries, `/catalog/{title_id}`)
uses a JSON list; the UI renders chips directly from it and passes it
through opaquely when creating library entries.

**Why:** the backend normalized genres into their own table (see the
backend's design-decisions "Normalized schema" entry), so the string form no
longer exists anywhere — parsing/joining on commas in the frontend would
just reintroduce a format the data model deliberately removed (and broke on
genre names containing commas).

### Persistent on-disk image cache (`image_disk_cache.py`)

`image_disk_cache.init()` is called once at startup (non-web only, via
`ft.StoragePaths().get_application_cache_directory()`) and writes fetched
images under a `posters/` subdirectory keyed by `sha256(url)`. `warm(url)`
submits a background fetch to a bounded 4-worker pool backed by a shared
`httpx.Client`; `cached_path(url)` returns the local `Path` if the file is
already on disk, or `None`. `poster_image()` in `views/ui.py` checks
`cached_path` first and, on a hit, passes the local file path as `src`
instead of the network URL.

**Why a separate module instead of staying in `ApiClient`:** the old
`ApiClient`-embedded image cache mixed two concerns — the image fetch
*strategy* (pool size, connection reuse) with the API *client contract* (URL
building, auth, result caching). Extracting it lets `views/ui.py` call
`warm()` directly at the point of `ft.Image` construction without coupling
the view layer to `ApiClient`'s internals, and keeps `ApiClient` focused on
the API transport layer.

**Why a bounded pool instead of one thread per image:** a cold Explore grid
(30-40 posters) would otherwise open that many simultaneous TCP+TLS
connections to the backend's image proxy — measurably slowing the very load
the cache is meant to make faster next time. Four workers + a shared client
with connection reuse bounds the burst while still warming the cache promptly.

**Why disk-path `src` on a hit instead of base64:** reading the file and
base64-encoding it would reproduce the exact bottleneck the URL-based image
approach was introduced to remove (see the "Posters and avatars load by URL"
section above). The local file path is a valid `src` for `ft.Image` on
desktop/mobile; Flutter's `FileImage` backend handles it natively.

**Why writes go through a temp file + `os.replace`:** `Path.write_bytes()`
truncates the destination at `open()` time, before any bytes land — a
process killed mid-write (or a concurrent `cached_path()` read) could see
or later load a zero-byte/partial poster file. Writing to a
`.<name>.<uuid>.tmp` sibling and renaming into place is atomic on both
POSIX and Windows, so a reader only ever sees the old file or the
complete new one, never a partial one. The temp file is deleted if the write
fails.

**What is kept:** only a `200` answer whose content type is an image. A Wi-Fi
sign-in page also answers `200` and would stay as a broken image for good. The
folder is capped at 200 MB (about 5,000 posters): at start and every 200 saved
images `_prune` deletes the oldest files over the cap, and temp files older
than ten minutes left by a process that died.

### Logo animations use frame-by-frame PNG playback, not embedded animated GIF/WebP

`drawing_logo()` (self-drawing reveal, plays once then holds) and
`animated_logo()` (continuous spin for loading states) step through stacks
of PNG frames loaded from packed binary assets
(`logo_draw_frames_{dark,light}.bin`, `logo_spin_frames_{dark,light}.bin`).
Each asset is `[u16 count][u32 PNG length][u16 duration ms][PNG bytes]...`,
parsed by `_load_frames()` and stored as `(data-uri src, duration_ms)` tuples.
The Python control swaps `ft.Image.src` and sleeps `duration_ms / 1000` per
frame on an asyncio task, using `gapless_playback=True` to suppress the blank
frame that would otherwise flicker between each swap.

**Why not GIF:** Flutter's `GifImage` renders frame-disposal transparency as
opaque black instead of clearing to transparent — the spiral's transparent
background becomes solid black on every frame transition.

**Why not WebP ANIM:** the `loop` count in an ANIM chunk (`loop_count=1` for
"play once") is not reliably honored by Flutter's `NetworkImage`/`MemoryImage`
backends — in testing, a single-loop WebP still looped indefinitely.

**Why not `ft.Rotate` with `on_animation_end`:** `ft.Rotate`'s CSS animation
performed one silent 360° turn back to start position and then stopped; the
`on_animation_end` callback to restart it never fired reliably enough for a
smooth continuous spin.

Frame-by-frame under Python control is the only approach that gives a
guaranteed "play once and hold" and a guaranteed continuous spin, on both
desktop (native Flutter) and web (CanvasKit/Skwasm), across dark and light
themes.

### Requesting TMDB's smallest poster bucket for list rows

`_tmdb_resize()` rewrites poster URLs to request TMDB's `w92` bucket
(~4 KB) instead of the stored `w342` (~40 KB) for the 44×66 thumbnails used
in list rows — roughly a 10x reduction in first-load image traffic. It only
rewrites URLs that are actually posters: TMDB's size buckets differ by image
kind (profile photos and episode stills use a different set entirely), so
blindly requesting a poster-only size for those would 404.

## App structure

### `main.py` does env/logging/branding setup before importing Flet or the views

Environment loading (`.env`), logging configuration, and `flet_web` asset
branding (see below) all happen at module scope in `main.py` before `import
flet` and the view modules. This is why `main.py` has a linter exemption for
`E402` (import not at top of file) in `pyproject.toml`.

**Why:** `flet_web`'s default favicon/PWA icons need to be overwritten in
`site-packages` before Flet's web server starts serving them, and the
random per-process `FLET_SECRET_KEY` (needed for signed upload URLs; see
below) must exist before `ft.app()` is called.

### The UI loop is kept responsive, and watched (`ui_responsiveness.py`)

Everything the app draws and every tap it handles goes through one asyncio
loop, and every `update()` diffs controls on it. Whatever holds that loop
freezes the whole app for as long. Three things keep that from coming back
unnoticed:

- **Continuous events never trigger the automatic page update.**
  `ui_responsiveness.install()` (called from `main.py` next to
  `flet_thread_safety.install()`) wraps `BaseControl._trigger_event` and
  `Session.after_event`: for `scroll`, `hover` and the drag/scale update
  events it turns Flet's auto-update off for that one event. Flet otherwise
  runs a whole-page update after every handler that didn't call `update()`
  itself, and these events arrive many times a second: a title page's
  scroll handler, which only records the offset, cost a 33 ms page diff per
  event on a desktop. A handler for one of these events that changes a
  control must update it itself (all five existing ones do). Done centrally
  so a scroll handler added later is covered without anyone remembering to.
- **A watchdog logs every hold.** `ui_responsiveness.watch(loop)` (started in
  `main()`) runs a daemon thread that pings the loop ten times a second. A
  ping unanswered for 250 ms or more is logged as a warning with how long
  the loop was held and the stack it was running, sampled mid-hold. A wait
  during which the watchdog thread itself hardly ran is the process having
  been suspended (phone asleep, app in the background) and is ignored. So
  is a slow answer from a loop sampled waiting in its selector: nothing in
  the app held it, the machine was too busy to run its thread (a test run
  with the CPU pinned at 99% by other programs showed such waits of up to
  5 s). A hold that begins within 15 s of the watchdog starting is marked
  as startup: a cold process loads Flet and the first screen's code on the
  loop under the splash (1.1 s on a cold desktop), which is start-up time,
  not a freeze in use. It is still logged, and the tests' limits leave it
  out. With
  `RENAR_STALL_LOG` set, each hold is also appended to that file as JSON.
- **Tests enforce a budget.** `tests/integration/conftest.py` gives every
  test web server a stall log, and its autouse `no_ui_freeze` fixture fails
  any browser-driven test during which the loop was held over 1 s.
  `test_e2e_responsiveness.py` walks the busiest paths with a 120-title
  library (every tab, the whole Library scrolled, a title opened over it,
  rapid tab switching) and fails on any hold over 400 ms. With row isolation
  and the continuous-event rule switched off, that test fails with holds of
  up to 2.3 s; with them on, the same paths peak at about 100 ms. Its budget
  starts once the app is up: a cold process loads Flet and the first screens
  under the splash, which is startup, not a freeze after an action. Every
  run ends with a "UI loop holds" summary of the longest ones, so a hold
  creeping toward the limit is visible before it fails anything.
- **A page that stops answering fails its test.** Playwright's mouse and
  keyboard calls have no timeout, so a page caught in an endless loop once
  held a whole run for seven hours. `tests/integration/watched_browser.py`
  ends the browser when one test takes over 10 minutes and starts a new one
  for the next test.

**Logging runs on its own thread (`async_logging.py`).** The first real
catch of the watchdog under test: an error logged with its traceback from
the UI loop held it for 2.1 s, because formatting a traceback reads the
source file of every frame from disk, and the disk cache was cold.
`main.py` calls `async_logging.configure()` where it called
`logging.basicConfig()`: the root logger's only handler puts the record on a
queue, unformatted, and one listener thread formats and writes in order. The
stock `QueueHandler` formats before queueing (so the record can be pickled
for another process), which is the slow part, so `_EnqueueOnly.prepare`
skips it. Like `basicConfig`, it does nothing when the root logger already
has handlers (pytest's). An `atexit` hook drains the queue on every normal
exit; a process the OS kills outright can lose its last few lines, which a
synchronous handler would not.

Uvicorn goes through the same queue. Its default config gives its loggers
handlers of their own, which write on the event loop that serves every
visitor: when a browser tab closed with an error, uvicorn's traceback held
that loop for 6.2 s and 4.5 s in the rendered tests of 2026-11-23. So
`serve_web.run()` passes `log_config=None` while `async_logging.is_running()`:
uvicorn adds no handlers, its records (access log included) go up to the
root logger and come out in the app's format and order. When async logging
isn't running (`configure()` found handlers already) uvicorn keeps its own.

**The HTTPS certificates load once per process, off the UI loop.** Every
`ApiClient` used to build its `httpx.Client` in `__init__`, and each one read
and parsed the whole trusted-certificate list: 924 ms on a cold disk, on the
UI loop, again for every web visitor and added to a phone's start. Now
`api_client._tls_context()` builds httpx's default context (certifi,
hostname and certificate checked, exactly as strict as before) once behind
a lock, `main.py` starts it on a `tls-warm` thread at import, and the pooled
client is a property built on the first request with that context. A
failure is not cached: the first request raises it and the next one tries
again. `set_base_url` only drops the built client; the next request builds
one for the new address with the same context.

**Why a budget and not a rule:** the freezes came from several unrelated
places (page diffs growing with list size, an echo-triggered reload, imports
on the loop) and none was visible in a code review or on a fast desktop. A
measured limit catches the next cause whatever it is.

### Flet session writes are routed onto the event loop (`flet_thread_safety.py`)

`main.py` calls `flet_thread_safety.install()` before any session exists. It
wraps Flet's `Session.patch_control`, `schedule_update` and `error`: on the
event loop they run unchanged; from any other thread the call is handed to the
loop with `call_soon_threadsafe` and the worker waits for it (polling that the
loop is still running, so app shutdown can't strand a worker).

**Why:** views update the UI from worker threads everywhere (`page.run_thread`,
`threading.Timer`, `run_action`), but Flet 0.85 only supports updates on its
loop. `patch_control` diffs the tree, rewrites the session's control index and
calls `asyncio.Queue.put_nowait`, none of it thread-safe. Concurrent updates
(quick tab switching starts several loads at once) corrupted the index and
left patches unsent until the next event, which froze or crashed the app on
Android. Fixing it at Flet's single write chokepoint covers every call site,
present and future, instead of rewriting ~60 of them to use `page.run_task`.
A direct stress test against unpatched Flet showed hundreds of overlapping
sends; `tests/test_flet_thread_safety.py` pins the patched behaviour. Revisit
on a Flet upgrade: drop the patch once Flet makes `update()` thread-safe.

### A browser may leave the web server at any moment (`web_disconnect.py`)

`serve_web.run()` calls `web_disconnect.install()`, which replaces `FletApp`'s
send loop (a browser gone mid-send ends it quietly, and its session is marked
as disconnected like any other) and stops it for a browser that never
registered. Mid-send departures used to keep the whole session in memory, log a
traceback and give the returning browser a new session; the other kind left a
task waiting for good. `tests/test_web_disconnect.py` drives Flet's own class.
Revisit on a Flet upgrade.

### A closed tab releases its session at once (`session_exit.py`)

Flet 1.1 reports a browser tab leaving as `Page.on_disconnect` and a session
expiring as `Page.on_close`, which by default comes an hour later
(`FLET_SESSION_TIMEOUT`, 3600 s). Only `on_close` was handled, so every closed
tab kept its `ApiClient` (pooled connections, up to 32 cached results) and its
events stream for that hour. `release_session()` now stops the stream and calls
`ApiClient.close()` on both ends; `on_connect` calls `ApiClient.reopen()` for a
session that comes back, and restarts the stream when signed in. While closed
nothing is pooled: a call still made gets a one-off connection, closed when its
request ends. A desktop window close (`prevent_close` set, never on web) also
cancels a running update download (`UpdateController.cancel_download` only signals it, so a click never waits; the
app's close waits up to 2 s for the thread); the `.part` file stays, and so does it at the next start
(`cleanup()` keeps the current release's), so the next Update asks only for
the missing bytes (HTTP Range, `app_update_download.py`). A download that fails on the network after its last
retry, or runs past its 30-minute limit, keeps its `.part` the same way; only a damaged file or a bad signature
deletes it. Flet 1.1 has no event for
an Android activity being destroyed, so Android is not covered. Tests:
`tests/test_session_exit.py`, `tests/test_api_client_close.py`,
`tests/test_app_update_download.py`.

### Reopening the app in the process Android kept (`android_restart.py`)

Back on the first screen closes Android's window, not the process; so does
Android itself to an app in the background when it wants the memory. Opening the
app again starts a new Flutter client, and Flet swaps its bridge server and
runs `main()` again. `android_restart.install()` gives each of those servers
its own thread pool.

**Why:** Flet 1.1 builds them all with one pool and shuts it down when it
closes the old server, so in the reopened app every `page.run_thread` raised
"cannot schedule new futures after shutdown" and Home kept loading for good.
`tests/test_android_restart.py` drives Flet's own swap, with and without the
patch; the second test fails when Flet fixes it, and the module goes then.
State that outlives a session has to survive the second `main()`:
`app_update.init_controller` keeps the controller, so a reopened app can't
delete the file the first one is downloading.

### `launcher.py` bridges `.env`'s port setting to Flet's `--port` flag

The `flet` CLI only accepts a port via `-p`/`--port` — it ignores
`FLET_SERVER_PORT` and any pyproject setting, and picks a random free port
if no flag is given. `uv run app` / `uv run web` (defined in
`[project.scripts]`) load `.env`, then re-invoke `flet run` with
`--port <RENAR_FRONTEND_PORT>` inserted, so the app consistently serves
on a predictable port without every developer needing to remember the flag.

The default port lives in `local_port.py`, not in `launcher.py`: main.py
reads it too, and main.py runs on the phone, where launcher.py's imports of
the installed `renar_frontend` package don't resolve (the packaged app is
the bare folder of modules). 0.27.1 imported it from launcher.py and
stopped at start. `tests/test_packaged_imports.py` follows every import
main.py and the screens can reach and fails on `renar_frontend.*` or
`launcher`.

### `uv run web` builds the ASGI app itself instead of shelling out to `flet run --web`

`launcher.py`'s `web()` used to insert `--web` into `sys.argv` and hand off
to the Flet CLI, same as `main()` does for desktop/mobile. `serve_web.py`
replaces that for the web target: it calls `ft.run(..., export_asgi_app=True)`
to get the same FastAPI app the CLI would have built, attaches
`AbuseGuardMiddleware` (`anti_abuse.py`), then runs `uvicorn` itself.

**Why:** the Flet CLI's web-server subprocess gives no hook to attach
middleware to the ASGI app it constructs internally. `export_asgi_app=True`
is the one place `flet.run()` hands the app back before serving it, so
that's the only way in short of reimplementing Flet's own mounting logic.
`--port`/`-p` are now parsed directly in `launcher.web()` (previously the
CLI did this), since there's no more CLI in the loop to do it.

### `serve_web.py` adds Cross-Origin-Opener-Policy / Cross-Origin-Embedder-Policy headers

`CrossOriginIsolationMiddleware` in `serve_web.py` sets
`Cross-Origin-Opener-Policy: same-origin` and
`Cross-Origin-Embedder-Policy: credentialless` on every response.

**Why:** Flutter's skwasm renderer (the multithreaded CanvasKit variant that
`WebRenderer.AUTO` picks by default on supported browsers) requires
`SharedArrayBuffer`, which browsers gate on cross-origin isolation. Without
both headers the engine never finishes booting — the loading spinner spins
forever, with no console error, no crash, just silence. First caught while
driving the web renderer headlessly with Playwright for
`tests/integration/test_ui_e2e.py`.

Since 0.25.1 the app no longer uses skwasm (next section), and CanvasKit
doesn't need these headers. They stay because switching back without them is
the silent hang above.

**Why `credentialless` instead of `require-corp`:** the pictures the app
loads come from Renar's own `/images` routes (same origin), but an image
that a host serves without a `Cross-Origin-Resource-Policy` header and
without credentials would be blocked by `require-corp`. `require-corp` would block them; `credentialless` allows
no-credentials cross-origin resources while still enabling isolation (and
therefore `SharedArrayBuffer`) for first-party content.

### The web version is drawn with CanvasKit, never skwasm

`serve_web.py` passes `web_renderer=ft.WebRenderer.CANVAS_KIT`. Flet's own
pick (`AUTO`) is skwasm in Chrome and Edge and CanvasKit everywhere else.

**Why:** skwasm draws on a second thread, and now and then the page locked up
for good. A debugger attached to the frozen page (1 run in 5 of
`test_large_library_never_holds_the_ui_loop`, flet 1.1.2) always found it in
the same place: `paragraph_layout` → HarfBuzz → `FT_Load_Glyph` →
`af_glyph_hints_reload`, FreeType's auto-hinter, which must not run on two
threads at once. Nothing on the Python side was held, so the watchdog
saw nothing, and the tab had to be closed. CanvasKit draws on the page's only
thread, and Flet documents it as the faster one at the byte transfers every
update makes. `test_the_page_is_drawn_without_skwasm` keeps it that way.

### The frontend's web server runs its own scaled-down anti-abuse guard

Unlike `uv run app` (desktop/mobile), `uv run web` is directly internet-facing
and gets scanned independently of the backend API — the backend's own
`AbuseGuardMiddleware` has no visibility into traffic that never reaches it.
`anti_abuse.py` mirrors the backend's guard (see
`renar-backend/docs/anti-abuse.md`) but scaled down: honeypot paths still
earn an instant permaban (zero false-positive risk), and floods still record
a strike, but there's no login-backoff or probe-detection logic since this
server has no auth endpoints and Flet's SPA fallback answers `200` for
almost any path (so 404-based probe counting wouldn't mean much here).

The shared-ban secret (`RENAR_INTERNAL_SECRET`, sent as `X-Internal-Secret`) goes
over `https://`. Plain http (to loopback, or to a private-network or link-local IP literal, a backend on the LAN) is
used only from a source checkout; a built copy takes https only, since the request hook of the client factory refuses
plain http to any address, loopback included. The first plain-http use is logged once at WARNING. For any other
`RENAR_API_URL` (a public plain-http address, or a hostname) the secret is not
sent: the call raises `InsecureBackendError` and logs at ERROR; the permaban and
strike reports then fall back to the local ban, and the startup preload raises so
the misconfiguration is loud (`anti_abuse._secret_headers`).

**Why not give the frontend its own ban database?** This process has no
database of its own at all — every ban decision is persisted on the backend
instead, over `/svc/bans` and `/svc/strikes` (`RENAR_INTERNAL_SECRET`, must
match the backend's `RENAR_INTERNAL_SECRET`): honeypot hits go straight to
`/svc/bans` (permaban, zero false-positive risk), floods go to `/svc/strikes`
and go through the backend's own escalating strike logic (temp ban →
doubling on repeat offenses → permaban past the threshold) rather than a
flat local ban. Both permabans and active temp bans are preloaded from the
backend before the web server starts: `serve_web.run` calls `load_shared_state()` and hands the result to
`AbuseGuardMiddleware(state=...)`, because Starlette builds the middleware on the first request, on the event loop, and a
slow backend must not stall that visitor. The middleware never calls the backend itself, and an unreachable backend
starts the server with no shared bans. That keeps one shared, persisted ban/strike state
without the frontend needing direct Postgres access, and means an IP banned
or struck on either surface is blocked on both. If the secret is unset, or
the backend is unreachable at the moment of a ban, the guard falls back to a
local, in-memory-only ban so the defense still works — it just isn't
persisted or shared until connectivity is back.

A report to the backend that is refused (any HTTP error) counts as a failed
one, like an unreachable backend.

### On web, the server address can't be changed

The sign-in screens' hidden Server field and the saved `renar.server` address
only work in installed apps. On web the API calls come from the web server
itself, so the field let any visitor make it connect to any address it can
reach, including ones inside its own network. `RENAR_API_URL` sets it there.

### Built copies talk https only

In every built copy (the APK, the Play bundle, the Windows, Linux and macOS
downloads, the iOS builds, the web build; `release_channels.py`), the hidden
Server field refuses an address that isn't `https://` ("Use an https://
address") and hints at one, and a plain-http address saved by an older version
is ignored at startup with a WARNING. The address baked in at build time is
checked at startup too: a plain-http one raises an error instead of being used,
and a plain-http `RENAR_API_URL` is logged at ERROR and ignored. Sign-in sends
a password, so a copy people install must never send it unencrypted. Only a
source checkout keeps plain http, and its hint, for a backend on the computer
or the local network.
`launcher.py` refuses to build any target (an unset target included) against a
plain-http `RENAR_BUILD_API_URL`, before it stamps anything. This reverses the
earlier exemption that let a desktop build keep a plain-http address for local
testing: a copy built that way would have sent its users' passwords in the clear.

Every HTTP client the app makes is built by one factory, `api_client.new_http_client` (and
`new_async_http_client` for the events stream), whose request hook refuses a plain-http address in a built copy,
redirect hops included. That covers the API, the image and share-card downloads, the update check and download,
the events stream and the anti-abuse calls. Only `launcher.py`, the build and publish tool, makes its own client. Its `--publish` upload sends the admin token and
the Cloudflare Access secret. A `--publish` build refuses plain http before it starts (`_check_release_api_url`). The
publish without a build (the development guide's one-liner calls `_publish_credentials` and `_publish_apks` directly) takes https,
or plain http to 127.0.0.1, ::1 or localhost, by `_check_publish_url`, which runs before any credential is read or
request is made, in both functions.

### Web uploads are size-limited

`FLET_MAX_UPLOAD_SIZE` (bytes, read by Flet's web server) caps what a browser
can upload before the app sees it; `.env.example` sets it to the backend's own
200 MB import limit. Without it one visitor can fill the server's disk.

### The signed-out screens and the tour keep clear of the system bars

Login, register, the code screen and the tour's text have no app bar, so their
content is in a `SafeArea`. The tour's mock bars stay edge to edge.

### A picked file is stored under a name the server chose, and read off the UI loop

`views/file_intake.py` (`FileIntake`) is the only way a view takes a file:
image pickers and imports both use it. On the web each upload lands under a
random name drawn on the server; the name in the browser's upload event is
only compared with the uploads that picker started, never used as a path, and
the file is deleted once read. Reading happens on a worker thread.

**Why:** the upload folder is shared by every visitor and the event comes from
the browser, so a forged name could otherwise read and delete any file the
server can reach, and two visitors' equal names would collide. An export can
be many megabytes: reading it on the event loop froze the app.

An empty file is refused before its upload: Flet's client counts progress in
the chunks it reads, so one without any never reports that it finished.

### The web guard believes a forwarded address only from a trusted proxy (`forwarded_client.py`)

`uv run web` counts each visitor by address, and its loopback exemption is for this machine's own callers. A reverse
proxy or a Cloudflare Tunnel on this machine connects from loopback, so every visitor would look exempt. The guard
therefore takes the visitor's address from `CF-Connecting-IP`, else the right-most `X-Forwarded-For` entry that is not
a trusted proxy, but only when the connection comes from one of `RENAR_TRUSTED_PROXIES` (default loopback). Any other
peer is its own address. A trusted proxy whose right-most `X-Forwarded-For` entry is not an IP (such as `ip:port`) gives
no usable address: the visitor is counted under the fixed key `unknown-forwarded`, and never exempt as the proxy's own loopback
address would be. That key is never permabanned or flood-banned (one ban would lock out every such visitor at once):
a honeypot hit still gets the 404 and the flood still gets the 429, and the key is only throttled by the rate limit.
The first such answer is logged once.

**Why:** a header from any peer would let a direct client claim an exempt address (127.0.0.1) or put a victim's address
on the ban list. This is the rule the backend follows (`users/proxy_networks.py`). uvicorn also rewrites the address
from `X-Forwarded-For` for a loopback peer (`FORWARDED_ALLOW_IPS`, default loopback), so both lists are documented in
the README together.

### `launcher.py` deletes `build/<platform>/` before every dev run

`_clear_stale_build_output()` removes `build/windows` (or `build/macos` /
`build/linux`) at the start of `main()`, before `flet run` is invoked.

**Why:** `flet_desktop`'s client resolution always prefers a binary under
`build/<platform>/` — left over from a `flet build windows`/`macos`/`linux`
run — over its own versioned client cache, with no `flet run` flag to
disable this. A stale build artifact therefore silently shadows every
subsequent dev run with old code (discovered as a "black screen" after the
0.28→0.85 Flet migration: the packaged exe was still running pre-migration
code and couldn't talk to the new dev server). `flet run` is dev-mode
only — testing an actual packaged build is a separate manual step — so
clearing this build output before every dev run is always safe.

### `launcher.py` kills orphaned dev-server processes before every dev run

`_kill_stale_dev_processes()` runs at the start of `main()`, before
`_clear_stale_build_output()`. On Windows, if no `flet.exe` window is
currently open anywhere, it tasklist/wmic-scans for `python.exe` processes
running the compiled `app.exe` entry point, excludes the current process's
own ancestor chain (uv's trampoline re-execs itself once, so the very first
call already sees two `python.exe`s with an identical command line — this
process and its own parent), and `taskkill /T /F`s whatever's left.

**Why:** `flet run`'s file-watcher supervisor never verifies its own child
app process actually started, and never exits itself when the visible window
is closed by anything other than Flet's own graceful shutdown — killing
`flet.exe` alone leaves the underlying `python.exe` server running (this is
why a "restart" can silently keep serving stale code). A supervisor whose
child died on launch (e.g. the port already in use) or whose window got
closed the blunt way is left orphaned indefinitely — still "watching" files,
holding no port, doing nothing — and a later `uv run app` has no way to tell
whether it's about to collide with one; the actual visible window can end up
talking to whichever process happens to win the port race. Only sweeping
when no `flet.exe` window exists anywhere means every matching `app.exe`
process at that point is provably orphaned (a real running instance always
has a visible window attached), so this can never kill something the user is
actively looking at. Windows-only (`platform.system() != "Windows"` skips
it) — no equivalent zombie-supervisor failure mode has been observed on
macOS/Linux.

### `uv run build` wraps `flet build` to auto-clear a stale `build/flutter` template

`build()` in `launcher.py` (added alongside `main()`/`web()`) stamps the
`flet` version that last regenerated `build/flutter` in
`build/.flet_build_version`, and wipes `build/flutter` + `build/.hash`
whenever the installed `flet` version no longer matches the stamp, before
handing off to `flet build`.

**Why:** `build/flutter` is a cached checkout of Flet's Flutter bootstrap
template that persists across builds with nothing tying it to the `flet`
version that created it. After the 0.28→0.85 migration, `flet build apk`
failed because the stale cached template's `build.gradle` (AGP 8.3.1,
Kotlin 1.9.24) sat next to a newer `build.gradle.kts` (AGP 8.11.1, Kotlin
2.2.20) that a later partial build had dropped in — the mismatched,
half-upgraded pair broke a plugin (`battery_plus`) whose Gradle script
needed a Kotlin Gradle Plugin API only the newer version has. Version-
gating the wipe (instead of clearing on every build) avoids paying the
Flutter template re-fetch cost when nothing has actually changed.

### `uv run build` also unconditionally clears `build/.hash/package`

`_clear_package_hash()` in `launcher.py` deletes `build/.hash/package`
before every `flet build`, regardless of whether the `flet` version changed.

**Why:** `flet build`'s packaging step skips reinstalling Python
dependencies (`--skip-site-packages`) whenever this file's stored hash
still matches the current pip args, and it's otherwise only cleared by
the version-gated wipe above — never on a plain `pyproject.toml`
dependency edit. This bit in practice: adding `certifi>=2025.6.15` to
`project.dependencies` (see the comment on that line) didn't actually
reach a shipped APK — the stale hash kept short-circuiting the
reinstall, so certifi was pinned in source but never present in
`build/apk/*.apk`, and the app crashed on device with
`ModuleNotFoundError: No module named 'certifi'` despite rebuilding.
Deleting just this one file (not all of `build/.hash`) forces a real
pip resolve/install of the project's small pure-Python dependency set
on every build, which is cheap — unlike the Flutter template rewipe
above, there's no expensive re-fetch being guarded here.

### Android builds don't allow cleartext traffic

Earlier builds added `android:usesCleartextTraffic="true"` to the generated
manifest's `<application>` tag, so the register screen's Turnstile WebView
(`turnstile_field.py`) could load a plain-`http://` backend page: Android
blocks cleartext WebView traffic by default since API 28, and the server
field's hint invited typing a LAN `http://` address. Neither holds any more:
every apk and aab build targets an https backend (`launcher.py`'s
`_check_release_api_url`, now every target), and built copies refuse an `http://` server
address and show an https hint (`release_channels.py`). So the permission
only widened what the app may send in the clear. `_patch_android_manifest()`
now removes it from a manifest an older build patched (`build/flutter` is
reused across builds), in the same build-then-patch-then-rebuild-if-changed
pass as `_patch_android_signing_config()`. A plain-http backend on the
computer or the LAN stays reachable from a source checkout (`uv run app`).

### Android release signing reads the upload keystore from env vars, never a checked-in file

Google Play requires a signed `.aab` (`flet build appbundle`), not the
debug-signed `.apk` used for ad-hoc/Telegram distribution — flet's own
generated `build/flutter/android/app/build.gradle.kts` ships with
`// flet: android_signing` / `// flet: end of android_signing` marker
comments around a `buildTypes.release { signingConfig = signingConfigs.
getByName("debug") }` block specifically as an extension point for a build
step like this to hook. `launcher.py`'s `_patch_android_signing_config()`
does that hooking, in the same build-then-patch-then-rebuild-if-changed
pass as `_patch_android_manifest()` — idempotent, so a no-op on every build after
the first one that needed it, and a no-op *entirely* (build stays
debug-signed) when the four `RENAR_ANDROID_*` env vars below aren't all set
(some set and some not logs a warning). With all four set, an `apk` or `aab`
build whose Gradle file lacks Flet's markers stops with an error: carrying on
would hand over a debug-signed package no installed app accepts as an update.

**Why env vars, not a `key.properties` file:** the upload keystore is a
real, irreplaceable credential — losing it blocks all future updates to the
same Play listing, so it must never land in the repo or under
`build/flutter` (wiped/regenerated freely, see the template-cache entry
above). The generated `signingConfigs { create("release") { ... } }` block
reads `RENAR_ANDROID_KEYSTORE_PATH`/`RENAR_ANDROID_KEYSTORE_PASSWORD`/
`RENAR_ANDROID_KEY_ALIAS`/`RENAR_ANDROID_KEY_PASSWORD` straight from the
environment via Kotlin's `System.getenv()`, so no secret ever touches disk
anywhere in the working tree — same "empty = disabled" convention as
`brevo_api_key`/OneSignal's REST key.

**Done, outside this patch's scope:** the upload keystore is generated
(`keytool -genkeypair`, never inside a working tree) and
`uv run build aab` — not the raw `flet build aab`, which skips
`_patch_android_signing_config()` entirely and silently produces a
debug-signed bundle — has been confirmed to produce a correctly
release-signed `.aab` via `jarsigner -verify -certs`. The Play Console
developer account is also created ($25 paid).

### The signup checks the username as it is typed (decided 2026-12-08)

`views/auth/username_check.py` puts a line under the signup's username field:
"Checking…", then "Available" (the theme's green, with a check icon), "Taken"
or the server's own reason for an invalid name (translated through the same
table as every server detail). It asks renar-backend's
`GET /auth/username-available` 0.5 s after the last keystroke, for names of 3
or more characters, so a pause in typing costs one small request; the backend
gives the route its own per-IP budget, apart from sign-in and registration.

- **Why live:** before, a taken name came back only after **Create account**,
  as "Username or email already taken" under the whole form, without saying
  which field; people guessed and submitted again. The owner chose a check as
  the name is typed, like GitHub's signup, after weighing that load.
- **Why only the username:** the e-mail field is never checked live, so the
  screen can't be used to find out who has an account.
- **Why failures stay quiet:** a failed check (no network, 429, an older
  backend without the route) empties the line and logs a WARNING. The submit
  checks the name anyway, so a missing hint blocks nobody, and the line never
  disables **Create account**.
- **Stale answers:** each keystroke bumps a counter; a check that wakes from
  its pause or comes back after a newer keystroke drops its answer.
- A draft restored from `_auth_draft` is checked once when the screen opens.

### Sign-in asks for the authenticator code (decided 2026-12-07)

renar-backend gives an account one authenticator, shared by the admin panel and the
app. After a right password, `POST /auth/login` answers `401 code_required` for an
account that has one, or `403 authenticator_required` for an account with a role
(an admin) that has none, each with a short-lived `challenge` instead of a token.
`ApiClient` raises `LoginChallenge` for those two; the login and the
confirm-email screens keep the challenge in the page's session store
(`views/auth/login_challenge.py`, never on disk) and open `/login/code` or
`/login/authenticator`.

- **Code screen** (`authenticator_views.code_view`): 6 digits or a recovery code,
  with the one-time-code autofill hint. A wrong code shows the server's reason and
  keeps the screen; Back returns to the password and drops the challenge.
- **Set-up** (`authenticator_setup.py`): the same steps at sign-in (with the
  challenge) and in Profile › Security (with the session): a new secret as a QR
  code and as a key in groups of four, the first code, then the ten recovery codes
  shown once with Copy and "I saved them".
- **Why the QR code is black on white in both looks:** scanners expect dark
  modules on a light ground; an inverted code fails on many of them. `segno`
  draws it (pure Python, so it builds for Android too).
- **Profile › Security:** on/off, the recovery codes left, new codes and turn
  off, each asking for a current code in place (no dialog). An account with a
  role can't turn it off, so that button is replaced by a line saying why.
- **Why a wrong code there is not a 401:** a 401 on a signed-in call means the
  session ended and the app signs out (`handle_401`); renar-backend answers a
  wrong code on those routes with 400, and only `/auth/login/code` with 401.
- Without a pending challenge (it expired after ten minutes, or the app
  restarted) both screens say "This sign-in has expired; sign in again".
- **Change password** asks for the authenticator code too (a field shown only
  when `/auth/me` says `authenticator_enabled`): renar-backend refuses a new
  password on the old one alone for such an account.

### Desktop Turnstile opens the system browser instead of an inline WebView

`turnstile_field.py`'s `configure()` embeds the Cloudflare Turnstile widget
page in a `flet_webview.WebView` on Android/iOS/macOS/Web, but Windows/Linux
desktop builds have no WebView at all (`flet_webview` has never supported
desktop — flet-dev/flet-webview#17, open since the package's early days).
On those platforms, `configure()` instead calls `webbrowser.open()` on the
same widget URL the WebView would have loaded, and shows an "Open
verification" button as a manual fallback in case the OS didn't focus a
browser window. The token poll (`_poll_for_token`) is unchanged either way —
it was already a plain HTTP poll against `/auth/turnstile-token/{session_id}`
with no WebView event handlers involved, so it doesn't care whether the
widget page is rendered inline or in a separate browser tab.

**Why:** the previous behavior silently skipped the widget on desktop
(`_log.info(...); return`), so toggling `site_settings.turnstile_enabled`
on had no visible effect there, and registration would 400 with no
client-facing explanation if `TURNSTILE_SECRET_KEY` was set server-side.
Reusing the existing poll loop instead of skipping means desktop can
actually complete registration — at the cost of a context switch out to
the browser and back, since there's no way to embed the page inline
without upstream WebView support (see the Superseded-by note below).

**Superseded by:** `flet_webview` gaining real Windows/Linux support, which
would let desktop drop the browser-tab fallback and render inline like
every other platform. Tracked upstream, not in this repo's control.

### Inline WebView explicitly enables JavaScript after mount

`configure()` calls `await webview.set_javascript_mode(JavaScriptMode.UNRESTRICTED)`
right after `page.update()` mounts the WebView, guarded to Android/iOS/macOS
only (`self.page.platform in _INLINE_WEBVIEW_PLATFORMS`).

**Why:** `webview_flutter`'s Android/iOS/macOS backend leaves JavaScript
disabled unless the app explicitly turns it on — Flutter's own default,
never set by `flet_webview` (checked its Dart source directly:
`webview_mobile_and_mac.dart`'s `initState()` never calls
`controller.setJavaScriptMode`). The Turnstile widget page still loaded
fine (a plain HTTP GET doesn't need JS — confirmed 200s in the backend
access log matching real device sessions), but Cloudflare's
`<script src=".../api.js">` never executed, so the checkbox never
rendered — just the "Verifying you're human…" placeholder text, forever,
with zero errors anywhere (no JS ran at all, so nothing logged). This
looked identical to a domain/cert/CSP misconfiguration and cost a full
debugging pass chasing those (Turnstile widget recreation, dashboard
domain edits, SAN cert expansion) before `adb logcat` showing zero
JS/console activity after a confirmed page load pointed at JavaScript
being off rather than anything server-side.

Not applied on Web: `webview_web.dart` maps the control to a real
browser `<iframe>`, which already has JS on and doesn't even implement
`set_javascript_mode` — calling it there would hit an unimplemented
Dart method for no reason.

### The Windows app's company is Breren, and its data folder moved there

`pyproject.toml`'s `[tool.flet]` names `company = "Breren"`. Up to 0.27.x it had
none, so Flet used its placeholder: the exe's Properties → Details said "Your
Company", and Flutter, which names a Windows app's folders after the company in
the exe's version resource, kept the data in `%APPDATA%\Your Company\Renar`
(`shared_preferences.json`, with the window size and position, and the splash
colour cache) and the log in `%LOCALAPPDATA%\Your Company\Renar`.
Now they are `%APPDATA%\Breren\Renar` and `%LOCALAPPDATA%\Breren\Renar`, and Flet
writes the copyright line "Copyright © <year> Breren" from the same key. `org`
and `bundle_id` are unchanged: the Android applicationId must never change.

**Why now:** after 1.0, moving the folder means moving real users' data, so it
moved before.

**The move:** `platform_data.move_old_company_folder()` runs when `main.py` is
imported, before the first paint reads the splash cache (it is read
synchronously, so the move can't wait for an awaited task) and before the page
connects, so it never holds the UI loop. Only the packaged Windows app moves
anything: its data folder (`FLET_APP_STORAGE_DATA`) lies under the Breren folder,
which no dev run, web server or phone has. Every file of the old folder moves
(`os.replace`, not a copy, so no stale twin stays) to the same place in the new
one, which Flutter may already have created; a file the new folder already has
wins and the old copy stays. Emptied old folders are removed, and the "Your
Company" folder too when nothing else is in it. A failed move is a WARNING and
the app starts with the new folder: the worst case is one first-launch look.
The old log folder isn't moved: the log starts afresh on every run.
Checked on a 0.27.5-based Windows build (2026-12-09): the exe says Breren, and
both files arrived under `Breren\Renar` on its first start, log line
"moved 2 file(s) of app data".

### `uv run build` stamps the app version into `_version.py`

`_stamp_app_version()` in `launcher.py` writes `project.version` from
`pyproject.toml` into `src/renar_frontend/_version.py` (gitignored,
regenerated on every build) before handing off to `flet build`.
`frontend_version()` in `api_client.py` reads, in order: installed dist
metadata → `pyproject.toml` at the checkout root → the `_version.py` stamp.

**Why:** `flet build` packages only the app dir (`tool.flet.app.path`,
flattened) plus pip-installed *dependencies* — on device there is neither a
`renar-frontend` dist-info nor a `pyproject.toml`, so both dev-side
sources fail and packaged builds (APK etc.) showed "unknown". flet does
write `project.version` into the Android `versionName`, but that's manifest
metadata the Python side can't read. The stamp is deliberately *last* in
the chain so a stale leftover `_version.py` in a dev checkout can never
shadow the live `pyproject.toml` value; single source of truth stays in
`pyproject.toml`.

### `uv run build` also stamps the packaged build's API URL into `_api_url.py`

`_stamp_api_url()` in `launcher.py` freezes `RENAR_BUILD_API_URL` (from
`.env`, default `http://127.0.0.1:8000`) into `src/renar_frontend/_api_url.py`
(gitignored, regenerated on every build), the same trick as
`_stamp_app_version()` above.

**Why:** `.env` lives at the project root, outside `tool.flet.app.path`, so
it never reaches the packaged build — there is no runtime environment
on-device to read `RENAR_API_URL` from either, and `main.py` would
silently fall back to its localhost default. `RENAR_BUILD_API_URL` is a
separate setting from the dev-side `RENAR_API_URL` specifically so a
build can point at its https backend without touching the value used for
local runs. (It used to allow a phone-reachable LAN IP; builds now take https
only, so a LAN address needs a certificate or stays a source-checkout setting.)

### `uv run build` stamps the build channel into `_build_channel.py`

`_stamp_build_channel()` in `launcher.py` writes the build target (`apk`,
`aab`, `web`, …) and the short commit it is built from (`git rev-parse --short
HEAD`, `"unknown"` when git can't say) into `src/renar_frontend/_build_channel.py`
(gitignored). `api_client.build_channel()` reads the target (`"source"` when
unstamped) and `api_client.build_identifier()` the commit: Profile → About shows
both beside the version.

**Why:** a Play (`aab`) install must only ever update through Play, and at
runtime there is no way to tell an `aab` install from a sideloaded `apk` one.
The stamp is what lets the in-app updater run only on sideloaded builds.

### No bridge release for the old Android package (decided 2026-12-10)

v0.23.0 renamed the Android package from `com.breren.renar_frontend` to `app.renar`. A bridge release that only
old-package copies would receive was planned and dropped: v0.22.x and v0.23.0 send byte-identical update requests
(same path, headers and httpx version, no package name), so neither the backend nor a release feed can serve one copy
something different from the other. A copy on the old package keeps updating through its own updater; moving to the
new package is a fresh install of the current APK.

### The GitLab projects are public (decided 2026-12-10)

The updater's second source is `https://gitlab.com/api/v4/projects/Ran-n%2Frenar-frontend/releases/permalink/latest`.
It answered 404 to anyone signed out while the GitLab projects were private, so `renar-frontend` and `renar-backend`
on GitLab were made public, like their GitHub copies, and the feed now answers without an account.

### The Android launcher icons open the app through a separate entry

`flutter_packages/icon_theme_switcher` has a light and a dark launcher icon
(`activity-alias`) and keeps enabled the one that matches the device. Both
open `IconLaunchActivity`, which draws nothing, opens the `AppEntry` alias of
`MainActivity` and ends.

**Why:** Android finishes every activity that was opened through an alias
being disabled (`wm_finish_activity … disabled-package`, about 10 s after the
swap; `DONT_KILL_APP` only spares the process). With the icons targeting
`MainActivity`, as they did up to 0.25.1, the app closed itself after the first
start on a device in light mode and at every switch between light and dark.
`AppEntry` is never disabled, so nothing closes. `tests/test_icon_theme_switcher.py`
checks the manifest for it; the behaviour itself needs a device: install, start
in light mode, switch modes with the app open, and it must stay open.

The plugin syncs the icon at three moments: on a cold start, on a
configuration change, and on every resume of the activity. For a configuration
change it reads light or dark from the new `Configuration` that Android passes
in. Until 0.29.0 it read the activity's own resources instead, and while the
app is in the background those still hold the old mode. On a Redmi Note 8 Pro
(2026-12-22), switching the phone to dark with Renar in the background left the
light icon on until the next cold start. The resume check covers a switch that
reached no callback at all.

`IconLaunchActivity` is out of the recent apps (`excludeFromRecents`), and Android writes that on its intent as
`FLAG_ACTIVITY_EXCLUDE_FROM_RECENTS`. `AppEntry` is opened with a copy of the intent, so the copy must drop the flag.
Up to 0.28.0 it didn't: the app was listed only while it was the last one used, and Android removed it soon after
(`wm_destroy_activity … recent-task-trimmed`, seen on a phone on 2026-12-20). To check on a device: open Renar, open
two other apps, and Renar must still be in the recent apps.

### The Android package name is `app.renar`

`[tool.flet] bundle_id = "app.renar"` sets the applicationId (and the iOS and
macOS bundle id). Without it Flet builds `<org>.<project name>`, which was
`com.breren.renar_frontend`.

**Why:** a package name is the app's identity on Google Play and can never be
changed after the app is created there. The convention is a domain you own,
written in reverse: the app lives at `renar.app`, so `app.renar`. The
`-frontend` suffix only names the repo. Any later app can take
`app.renar.<name>`, because Android treats package names as unique strings
with no hierarchy.

### Web server memory per visitor is bounded (`test_web_memory.py`)

`tests/integration/test_web_memory.py` opens 10 warm-up sessions, then 100
more (each signs in, opens Home, the Library and a title, and closes its
tab) against its own web server, and reads the server's private memory with
`psutil`. The limit is 50 MB of growth for the 100.

Measured, private memory of the web server:

- 2026-11-30, before any release of closed tabs: 100 MB after the warm-up, 245 MB after the 100 (+145 MB).
- 2026-12-01, closed tabs released, session timeout 300 s: 94 MB, then 158 MB (+64 MB).
- 2026-12-01, after the fixes below: 93 MB, then 133 MB (+40 MB) and, on the second run in a row, 93 MB then
  135 MB (+42 MB). Both pass.

Found with `tracemalloc` and `gc` counts taken inside the server (a `sitecustomize` hook, not kept in the repo):

- **Reconnect window.** Flet keeps a closed tab's session for `FLET_SESSION_TIMEOUT`, and each one holds its page,
  its controls and its `ApiClient`. At 300 s and about 10 s a visit, about 25 closed tabs were held at the end of the
  test. Now at most `web_disconnect.MAX_RETAINED_SESSIONS` (8) closed tabs are kept; the oldest is released at once,
  through `FletAppManager.delete_session`. The time limit stays at 300 s. A size limit was chosen over a shorter time
  limit because the reconnect of a recently closed tab keeps working as before; a tab that is 9th or older among the
  closed ones gets a new session when it comes back. The owner confirmed the size limit on 2026-12-01.
- **Tasks that outlive their tab.** The pulsing and spinning logos run `page.run_task` loops that end only on
  `will_unmount`, which never runs for a closed tab. Flet drops every update to a disconnected session, so
  `img.update()` never raises and the loop runs for ever, holding its page. `session_exit.track_page_tasks()` records
  each session's `run_task` futures; `session_exit.end_session()`, run when a session is deleted, cancels those still
  running. A task that a remount starts for a deleted session is cancelled at once. A closed tab keeps its tasks,
  so a reconnect still animates.
- **Pages kept by deleted sessions.** Flet's own close event does not reach the page of a session that is already
  gone, so the deleted session's events stream and `ApiClient` are released by `end_session()` as well, and its
  page's views are cleared (`session_exit._release_deleted_session`).
- **TLS per events connection.** `EventsListener` made an `httpx.AsyncClient` without `verify`, so every connection
  built a new TLS context and loaded the certificate store again. It now uses the process's one context
  (`api_client._tls_context()`). This alone took the growth from +54 MB to +40 MB.

Not yet attributed: after these fixes the Python objects that stay after the test are the 8 retained sessions
and their tasks (checked with `gc` counts). Growth by `tracemalloc` over the first 30 visits was about 2 MB, so
most of the rest is memory the allocator keeps, not objects Python can name. The test holds the limit; finding that
allocator share is open.

B23 (release the `ApiClient` on a closed tab) is done in `session_exit.py` (see the section above). The result cache
keeps `_RESULT_CACHE_SIZE` = 32 entries, least recently used first.

Tests: `tests/integration/test_web_memory.py` (slow, `-m ui`); `tests/test_web_disconnect.py` (the cap and the
release on delete); `tests/test_session_exit.py` (task tracking and cancel, release on delete); `tests/test_events_stream.py`
(shared TLS context); `tests/test_api_client.py` (the 32-entry result cache, least recently used dropped first).

### APK updates carry a minisign-format release signature

`uv run build apk --split --publish` signs each APK (`release_sign.py`,
`uv run renar-sign`) with the signing key, decrypted in memory from the
GPG-encrypted file that `RENAR_RELEASE_KEY` names, and sends the
`.minisig` text as the upload's `signature` field. The app
(`update_signature.py`) offers an update only when that signature is a
built-in key's statement of this version, this APK's file name
(`renar-<version>-<abi>.apk`) and the BLAKE3 hash the server announces, and
after the download checks the signature's first half against the BLAKE2b-512
hash of the bytes received; any other answer means no offer and a WARNING
naming why.

**Why BLAKE2b and not BLAKE3 on the phone:** there is no blake3 wheel for
Android and pure-Python BLAKE3 over a 40 MB APK takes minutes. minisign's
prehashed mode signs BLAKE2b-512, which `hashlib` has, so checking the
signature over the received bytes proves them without BLAKE3; the BLAKE3 in
the trusted comment is still checked as part of the statement. Ed25519 is
pure Python (`ed25519.py`, RFC 8032) for the same reason: no `cryptography`
wheel on Android. Measured on the dev PC on 2026-11-30: 4 ms for a signature
check and 61 ms for BLAKE2b over 40 MB.

### Comments, notifications, the feed and profiles page by offset

The server returns 100 top-level comments, 50 notifications, 50 feed
entries and 100 titles of another user's library a page, newest first, and
takes `offset` for the next. `views/offset_pages.py` (`OffsetPages`) asks
for the next page from where the last ended; a page shorter than the
server's page size is the last. The feed, notifications and another user's
library hand it to the lazy list as `load_more`, so scrolling to the end
loads more, and a failed page shows the lazy list's retry tile. Deleting a
notification moves the next page back by one (`removed()`), or the entry
that slid into the gap would be skipped.

The lists (`GET /lists`) and blocked users (`GET /users/blocked`) take
`limit` (1 to 500; 60 when omitted, sent as `LIST_PAGE_SIZE` and
`BLOCKED_PAGE_SIZE`) and `offset`, and return a bare array with no total.
The lists overview and the blocked users screen page them like the feed,
and unblocking a user moves the next page back by one. The add-to-list
picker is the exception: "New list…" sits below every list, and a partial
set would hide some, so `ApiClient.all_lists()` fetches every page (a short
page is the last) before the picker is drawn.

Comment replies have no paging of their own. `GET /comments` nests each
page's replies under their roots, and the server keeps at most 1,000
replies a page (`THREAD_REPLY_CAP`), dropping the newest past that with no
continuation or count in the response. The app cannot fetch the rest: a
thread with more than 1,000 replies under one page of 100 roots needs a
backend change (a replies endpoint, or a `has_more` flag).

**Comments use a "Load more comments" button, not the scroll:** the thread
sits inside the title page's own scrolling column, so it never scrolls by
itself and the lazy list's scroll hook can't fire. A failed page leaves the
thread and the button, to try again. Posting reloads the first page and
keeps the later pages already loaded (minus any now in the first), so a new
comment shows at the top without losing what was read; a comment that a new
one pushed onto the next page is not shown twice.

### The Android build number comes from the version

`uv run build apk|aab` passes `--build-number` = major × 10000 + minor × 100 +
patch (0.25.2 → 2502, 1.0.0 → 10000) unless one is given; a minor or patch of
100 or more stops the build.

**Why:** Android tells versions apart by this whole number, not the version
text. Before, nothing set it, so every release was build 1: Play refuses a
second upload with a versionCode it has seen, and a phone can't tell an
older APK from a newer one. Working it out from the version needs no stored
counter, and it rises with every version while minor and patch stay under
100. With `--split`, Flutter adds 1000/2000/4000 per ABI; a phone keeps its
ABI, so each ABI's numbers still rise. Two ABIs of nearby versions can share
a number, but only the universal files and the AAB go to Play.

### `uv run build` refuses output that carries the user's folder name

After the build, the output (zips inside zips included) is searched for
`Path.home().name` in any case (names under four characters only as a whole
path component); a hit stops the command before `--publish` and `--tg`,
naming up to five files and never the name. `RENAR_BUILD_TMP` points `TMP`
and `TEMP` at a folder outside the user's own.

**Why:** every release up to 0.24.1 carried the build machine's Windows user
folder: compiled Python keeps each module's source path (about 700 files
per APK) and Flutter the project's path. Building from a neutral folder
fixes it, but only a check makes the next build do the same.

The files of 0.22.0, 0.23.0, 0.23.1, 0.24.0 and 0.24.1 were deleted from
GitHub and GitLab on 2026-12-24 for the same reason; Codeberg had none left.
Their releases, tags, notes and dates stay. They were not rebuilt, because
that would publish new files under old versions.

### Sideloaded APKs update in-app; Play builds never do

On Android with `build_channel() == "apk"`, `app_update.py` asks the backend's
`GET /app-releases/latest` for this device's ABI at startup and on every
Profile load (cached 10 minutes), and Profile → App version offers an
**Update** button. The APK downloads into the app cache's `updates/` folder
and is handed to Android's installer by the local `flet_apk_installer`
extension (`flutter_packages/flet_apk_installer/`: Python `Service`, Dart
`FletService`, Kotlin `FileProvider` + `ACTION_VIEW` intent). `aab`
builds get `REQUEST_INSTALL_PACKAGES` stripped from the merged manifest
(`_patch_install_permission()`, a `tools:node="remove"` line).

**Why:** Google Play policy forbids apps from updating themselves outside
Play, and restricts `REQUEST_INSTALL_PACKAGES`; sideloaded installs had no
update path except fetching a new APK from Telegram by hand. The extension is
a local Python package (not a bare Flutter path dependency like
`icon_theme_switcher`) because `flet build` only registers a Dart
`Extension()` for packages it finds as `site-packages/flutter/<name>/` inside
an installed Python dependency; it is installed non-editable so that folder
really lands in `site-packages` for `_stage_flutter_extensions()`.

**Play and sideloaded copies can't replace each other.** The APKs and the AAB
are both signed with the upload key (cert
SHA-256 `38e49582e033bfc8f78c18dd7681f249985997651540af8874fbe802a5cb5b15`),
but Play App Signing re-signs what it delivers with Google's own key. Android
refuses an update whose signature differs, so moving a phone from one channel
to the other needs an uninstall, which loses the local data. The first AAB
uploaded to Play fixed it as the upload key.

### The startup update notice is a banner that stays, not a SnackBar

When a newer APK is published, the app shows a banner at the bottom of the
screen (`views/update_banner.py`, in `page.overlay`) instead of the old
8-second SnackBar that jumped to Profile. Its **Update** button downloads in
place and the banner shows "Downloading… N%" with the spinner, as the Profile
tile does; both use the same tap logic in `views/update_actions.py`. Only its
✕ closes it, and closing it is what marks that version as seen (per version, in
SharedPreferences), so it comes back at the next start until closed and again
for every newer version.

**Why:** the user wanted the notice to stay after tapping Update and show the
download, like Profile does; a SnackBar disappears on its own and doesn't
reliably take in-place updates once it has been on screen a while.
`page.overlay` covers only the body above a View's navigation bar, so a 12 px
bottom margin puts it just above the bar.

### Google Play Protect can block a verified update, so the app says how to get past it

On 2026-12-22, on a Redmi Note 8 Pro (Android 11, MIUI 12.5, Play Protect on),
the in-app update from 0.28.0 to 0.29.0 downloaded, passed the size, SHA-256 and
signature checks, and opened Android's own "install an update" dialog. After
**Install**, Play Protect showed **"Harmful app blocked · This app may be
harmful"** with **Got it**, and **Install anyway** under **More details**, which
asks for the phone's fingerprint or screen lock. With that, the update
installed and MIUI's own scan passed it ("Passed security tests").

What was ruled out:

- **A new permission.** 0.28.0 and 0.29.0 ask for the same ones
  (`aapt2 dump permissions`), and each is used: CAMERA for the book barcode
  scanner, REQUEST_INSTALL_PACKAGES for this updater (removed from the Play
  `aab`), INTERNET and ACCESS_NETWORK_STATE for the API.
- **The automatic block of sideloaded apps.** Google applies that one to apps
  that ask for RECEIVE_SMS, READ_SMS, a notification listener or an
  accessibility service, and that block shows a different dialog ("App blocked
  to protect your device"). Renar asks for none of these.

"Harmful app blocked" is the dialog for an app that Play Protect has classed
as a Potentially Harmful Application or as mobile unwanted software. Google's
pages don't say what this classification looks at. The likely signals are an
app from an unknown developer that installs APKs itself, and native code loaded
from the bundled Python. The `adb install` of 0.28.0 never showed the dialog,
because installs over adb skip that scan.

So:

- **In the app:** once a verified APK is waiting, the update banner and the
  Profile line say "Checked and ready. If Play Protect blocks it, tap More
  details, then Install anyway." (`views/update_actions.py` `ready_text`, every
  locale).
- **With Google:** the owner files an appeal at
  https://support.google.com/googleplay/android-developer/contact/protectappeals.
  It needs the package `app.renar` and the signing certificate's SHA-256
  (`apksigner verify --print-certs`;
  `38e49582e033bfc8f78c18dd7681f249985997651540af8874fbe802a5cb5b15`). It also
  needs the release page and the explanation that the app installs only its own
  signed updates, after checking them. TODO 88 holds the status.

Sources:
https://developers.google.com/android/play-protect/warning-dev-guidance,
https://developers.google.com/android/play-protect/client-protections.

### On-device update verification: size, SHA-256 and the release signature

Before an update is offered, its minisign-format signature must be a
built-in key's statement of this version, file name and BLAKE3 hash (see
"APK updates carry a minisign-format release signature" above). After the
download the phone checks the APK's size and SHA-256 against the release
record and the signature against the BLAKE2b-512 hash of the bytes received
(`app_update_release.file_problem`); any mismatch marks the file damaged
and it is never installed. The backend stores BLAKE3 too, as its canonical
hash; the phone takes it only from the signed statement.

**Why:** Python's stdlib `hashlib` (SHA-256, BLAKE2b) is always there on
Android; `blake3` has no published wheel for the Android targets this app
ships to. The checksum alone would only prove the file matches what the
server says; the signature proves the release came from the signing key.

A release record without a usable size, hash and link is logged and not
offered. A download stops at the first byte past the announced size, and a
newer release found while one downloads waits for it: the file being written
belongs to the release it was started for. Old downloads are only cleaned up
after a check that succeeded, so starting offline never deletes the verified
APK waiting to be installed.

### Why the app was written again in Rust (decided 2026-12-24)

Flet draws from Python, and the freezes that were measured came from that layer. The rule was written before any number
existed: Rust passes if its median cold start is at least 30 % shorter, its slowest start beats Flet's fastest, and a tap
to a title's page takes at most 10 % longer. On a Redmi Note 8 Pro (Android 11), signed in, five starts of each in turns,
both asking a test server on the PC over USB (`rust/bench/time_apps.py`):

| Median (range) | Flet 0.30.0 | Rust | Rust is |
|---|---|---|---|
| Cold start, window opening to the settled Library | 3.07 s (3.03 to 3.27) | 0.70 s (0.67 to 0.78) | 77 % shorter |
| Tap to the settled title page | 0.62 s (0.55 to 0.63) | 0.22 s (0.22 to 0.23) | 65 % shorter |

The test version had no writes, no other languages and no update check, which flatters it. It ran on the phone and not on
the emulator the rule named, because the PC was never quiet, and an emulator draws without a graphics chip. What Flet
could have won without a rewrite (a spinner of at least 0.4 s, requests one after another) doesn't close a gap of 2.4 s.

**Rejected:** Flutter with Dart. The admin app stays in Kotlin: it is native around the server's page already.

### A release is built for one server, and published only as it was signed

`PRODUCTION` in `rust/packaging/stamps.py` is the only place with the server's address, and a build for another needs
`--trial`. The address is compiled in: a release for the wrong server would send everybody's sign-in there, and only show
once people had it. So each script looks for it in the finished program too, as it looks for this PC's paths, and
`publish_forges.py` does again. An installer is packed whole, so its program is looked into before. `--unsigned` is apart
from `--trial`, because GitHub builds the real Windows files without the signing key.

Publishing can be run again after an upload that was cut off. On GitHub the files wait in a draft, whose hashes say what
is missing or broken. GitLab has no drafts and tells no hashes, so it only gets what GitHub has already published, which
never changes. A published release is never touched.

### The installer is tried on a machine that is thrown away

`rust/packaging/windows/try_installs.py` installs the released 0.31.1, the new version over it, and uninstalls, for one
user and for all. It changes the computer, and a developer's has their own Renar on it, so it refuses any but GitHub's
Windows runners. Those run as an administrator without asking, so Windows' question is still a person's to answer (TODO
74).

### The Rust app on Windows updates by running its signed installer

**What:** the installed copy downloads the new release's installer, checks it and runs it without a window. A copy for all
users first starts its own program again with administrator rights (`rust/crates/platform/update/src/install/windows/helper.rs`),
which reads the installer once, checks its name, its version and its signature again, writes the checked bytes beside the
program and runs them from there. A portable copy only says that there is a new version.

**Why:** the downloads folder belongs to the user, so any program of theirs could change the file between the check and the
administrator prompt. The folder of a copy for all users can only be written by an administrator, so nothing can change
there. Program Files is such a folder; in one anywhere else, which would take the drive's rights, the installer takes
everybody else's right to write away before it copies a file (`KeepToAdministrators` in
`rust/packaging/windows/update.iss`). It does so at each update too, so a copy installed by 0.31 is put right by its next
one. It leaves a folder that isn't called Renar and holds other things alone, since those may be somebody else's, and the
administrator step doesn't refuse a folder others can write in: that would shut existing copies out of every update. What
somebody put in the folder before its rights changed stays there. The Flet app's updater (next section) swapped the whole folder instead, and a swap that failed halfway left the app
in a folder with another name.

**A check that half fails:** the forges are asked for the release, then for its hash and its signature. When any of that
can't be read, the version already on offer stays, with its download, unless one as new was found. While a file is being
handed over, no check changes the offer or deletes a download.

**Closing:** the installer waits a minute for the app to end. The app takes at most 30 seconds of it for the writes under
way, then writes its settings and ends. A window that is closed by hand hides at once and goes on for at most 4 seconds,
less than a new start waits for it.

### Signed out, nothing stands between the reader and an update (Rust app)

On Windows a skipped version and turned-off checks count only while somebody is signed in. Signed out, the notice shows a
skipped version and the app asks for new ones (`banner_shows` and `asks_by_itself` in `rust/crates/ui/update/src/state.rs`);
the notice's ✕ hides it for that run alone. After signing in the choices count again: neither is erased.

**Why:** the row that checks, offers a skipped version again and turns the checks on is in Profile. Somebody whose version
can no longer sign in would have had no way to the one that can.

### The Android app's libraries are a checked-in list, which Gradle must agree with (Rust app)

`rust/packaging/android/libraries.json` names every library with a file in the release app's runtime classpath, with the
license its POM names. `rust/scripts/gradle_licenses.py` makes the reader's list from it, so an ordinary build needs neither
Gradle nor a network. `libraries.py` writes it, and the two packaging scripts resolve the classpath again and stop when
it differs, versions included.

**Why:** the list used to name what the app asks for by hand, while dx asks for three more and each brings others along:
64 in all. CameraX also holds Google's libyuv, whose BSD license wants its own text shown.

### WebView2 is asked for, never fetched (Rust app)

On a computer without Microsoft's WebView2 runtime no window can open. The installer looks for it where
[Microsoft says](https://learn.microsoft.com/microsoft-edge/webview2/concepts/distribution), and the app, the portable
one too, asks its window library at each start. Both say what is missing and open Microsoft's page if the reader agrees.

**Why:** the runtime can be installed silently, but Windows 11 has it and nearly every Windows 10, and a program that
downloads and runs another without a word is what this one promises not to be. The installer goes on without it, and an
update that runs without a window only logs it.

### A crash is logged without what it was about (Rust app)

`rust/crates/app/renar/src/crash.rs` logs each panic with its place and its backtrace; what then becomes of the program is as without it. A
message is cut where it starts to quote: an error's own text can hold the address of a search, and a text cut in the wrong
place is quoted whole, which may be a comment. A release has no names in its backtrace, so the address of one known
function goes along. A release prints the cut message too, and not Rust's own whole one: on Android what is printed is in
the phone's log.

### Nothing of the app goes to Google's backup (Rust app)

`rust/packaging/android/activity.py` sets `android:allowBackup="false"`. The session and the account are in Android's
no-backup folder, which no backup takes; the settings are a plain file, and Android would copy them to the owner's Google
account by default.

**Why:** the privacy page says that the settings stay on the device, and home-made themes are that device's by design. The
price is that a new phone starts without them; a theme can be exported and imported. Some phones still copy them when one
is set up from the other by cable or Wi-Fi: Android leaves that to the maker.

### The desktop updater reads the forges and swaps the whole installed folder (Flet app)

Windows, Linux and macOS copies (`src/renar_frontend/update/`) check for, verify and install updates from inside
the app. The Android updater (`app_update*.py`) keeps its own path, unchanged.

- **The forges, not the backend.** A check asks GitHub (`/repos/Ran-n/renar-frontend/releases/latest`) and GitLab
  (`/projects/Ran-n%2Frenar-frontend/releases/permalink/latest`) at once, over HTTPS only, and takes the newer
  answer. The GitLab project is public, so its feed is read anonymously. One failing forge is ignored while the other
  answers; both failing is "couldn't check", with each reason in the log.
- **The proof before the download.** The release must carry `renar-<version>-<target>-portable.zip` with its `.b3`
  and `.minisig`. The `.minisig` must state this version, file name and the `.b3` hash, signed by a built-in key
  (`release_sign.py` signs desktop assets as it signs APKs; no second tool). After the download the BLAKE3 must equal
  the `.b3` and the first signature must hold over the zip's BLAKE2b-512.
- **A folder, not one exe.** The Flet desktop build is a folder (runner exe and data), so the zip holds the folder's
  files at its root. The updater unpacks it beside the install folder as `<name>.new`, moves the installed folder to
  `<name>.old-<time>`, moves the new one into place, and moves the old one back if that fails. Leftovers older than
  40 minutes are removed at the next replacement and at each start of the app (not on an install folder that needs administrator rights to change, which only an elevated update can sweep), but only folders the updater made: it writes a `.renar-update-folder`
  mark inside its `<name>.new` and each folder it moves aside (the mark code is in `update/marked_folders.py`), clears the mark from the installed copy, and deletes
  only marked folders. An unmarked `<name>.new` with files in it is refused with a logged error and left
  alone; an empty one (a stop between removing the mark and the folder) is removed, and a link (symlink or junction)
  is never taken as marked, so nothing is deleted through it. Unpacking
  refuses a zip whose declared size, or the bytes actually written, goes past 2 GiB.
- **The helper runs outside the folder it replaces.** Windows cannot rename a folder a running exe lives in, so the
  app copies its own folder to a temporary folder and starts that copy's exe with
  `--replace-installed <install-dir> <download> <blake3>`, then exits. The helper retries the swap for up to 60 s
  while the app closes, starts the installed exe again through Explorer (so it never keeps administrator rights),
  and exits 0 (installed), 1 (failed; the old folder is back in place) or 2 (refused; the download is not the one asked
  for, nothing changed). If the old folder cannot be moved back either, it stays at `<name>.old-<time>` unmarked, so no
  sweep deletes it, the install folder is absent until the copy is moved back by hand, and the ERROR log names both paths.
- **All-users installs.** When the folder beside the install cannot be written (Program Files), the helper is started
  with `runas`, so Windows shows its prompt; a refused prompt is "no permission" and nothing changes. The helper reads
  the download once into memory (refused past 200 MiB, `MAX_RELEASE_BYTES`), checks its BLAKE3 and unpacks those same
  bytes. It never opens the file again: the zip sits in the user-writable cache, so a same-user process could swap it
  between a check and an unpack, and an elevated helper would install the swapped bytes. Reading once closes that
  window. Only the checked bytes are unpacked, and a mismatch is refused as before (exit 2, nothing changed).
- **Restart.** "Update and restart" starts the helper and closes the window. "Busy" means the app has writes in flight
  (`ApiClient.writes_in_flight()`, the Setup's `busy` check). A restart asked for while busy waits: the banner and
  Settings say "Renar {version} is installed. It starts when you close Renar.", and `on_app_exit` starts the helper
  when the window closes (`session_exit.py`).
- **Checks.** 60 s after start, then every 24 h after a success or every hour after a failure; "Check for updates
  automatically" can stop them. Skipping a version hides its banner until "Stop skipping". The banner closes for the
  run only. A newer server version starts a check at once, whatever the setting says (`schedule.ServerWatch`, fed by
  every `server_info()` answer, the `GET /` version). The newest version seen is saved in the choices file (`server`),
  so an upgrade made while the app was closed triggers a check on the next run; the very first answer only sets the
  baseline. This is the backend's version, not a data schema version: no server answer carries one yet, so "data
  written by a newer version" is approximated by it.
- **One rule picks the updater.** `update/runtime.update_kind(platform, channel, target)`: a sideloaded Android apk
  runs `app_update`, a Windows, Linux or macOS release copy runs this updater, and every other build runs none.
  `start_updater` starts it.
- **A replacement that failed says so on the next start.** The app is closed before the helper swaps the folder, so
  the helper's exit code (1 or 2) is left in `last-install.json` beside the download. The next start reads it once and
  deletes it (`update/last_install.py`). The banner shows "Renar {version} was not installed" with a Releases link from
  the start of the run, until its own ✕, while no download or restart is under way. Its ✕ never hides the offer behind
  it: that offer (if any) then shows, and the offer has its own ✕ (`views/update_desktop_banner.py`). A restart asked
  for "when Renar closes" that can't start the helper (the prompt refused, or the helper failed to start) writes the
  same file from the closing app (`DesktopUpdater._record_missed_install`), so it is named on the next start too.
  A helper that dies before it has an outcome (a broken copy, an import error) would otherwise leave nothing, so the app
  first writes `pending-install.json` (the new version, the version it replaces, the time) and the helper deletes it
  once the outcome is known (replaced by `last-install.json` on failure). A marker still there at the next start, older
  than 5 minutes (`PENDING_GRACE_S`, longer than the helper's 60 s wait for the app to close), with the running version
  still the one it replaces, is named as not installed (`take_abandoned_install`). A younger marker is left alone, as the
  helper may still be waiting for the app to close or for an administrator's answer.
- **The helper runs on Windows only, so far.** It runs in the interpreter `helper_interpreter.py` ships, and only
  Windows builds ship one (`python.exe`); a Linux or macOS copy's install ends in `START_FAILED`. On macOS the folder a
  replacement swaps is the `.app` bundle (`update/runtime.install_dir_of`). The rest (an interpreter per platform, the
  bundle's exe path, the macOS zip layout) was never built, and no Linux or macOS copy was published.
- **An older all-users copy can be removed.** The all-users record's `InstallLocation` names another folder, its
  `DisplayVersion` is older, and its `UninstallString` program lies inside that folder: Settings offers "Remove the
  old copy". The uninstaller runs elevated (`elevation.run_elevated_and_wait`, ShellExecuteEx and a wait for its exit
  code) and the result is reported: removed, refused (no permission), the exit code, or not started
  (`update/removal.py`). The record stays until the uninstaller removes it; a folder already gone is not offered.
- **Slow downloads are logged, not stopped.** A first byte more than 60 s after the request, or an average under
  20 KiB/s after the first 10 s, logs one WARNING to `renar::update` each. The download goes on. The 60 s read timeout
  (STALL_S) still ends a download with no data for 60 s, as before: the limit is unchanged.
- **BLAKE3 needs the `blake3` package in the desktop build.** The package has no Android wheel, so it is not a
  runtime dependency of the shared app. `flet build` bundles every `[project].dependencies` entry into every target,
  and also the `[tool.flet.<platform>].dependencies` list of the target being built (read by the installed `flet_cli`
  in `commands/build_base.py` `package_python_app`, platforms `windows`, `macos`, `linux`, `android`, `ios`, `web`).
  Without `blake3` a desktop copy refuses every download with "this build can't check downloads". The decision: it is
  listed under `[tool.flet.windows]`, `[tool.flet.macos]` and `[tool.flet.linux]` only (`blake3>=1.0.11`), and the
  shared list and the Android, iOS and web targets never carry it. `uv.lock` gets nothing from it.
- **Stored choices** (automatic checks on or off, the skipped version) are a small JSON file in the updates folder.
- **Real-build finding (2026-12-10): the packaged runner never reaches the helper.** On a real Windows build
  (`build/windows`, `renar-frontend.exe`) the replacement helper started as `<exe> --replace-installed ...` opened a
  visible window and never ran its Python: `renar-update-helper.log` was never created, and the process stayed alive.
  The cause is in the Flet host's `main.dart` (`main(List<String> args)`): any argument on a desktop build sends the
  app into the developer-mode branch (`_args.isNotEmpty && isDesktopPlatform()`), which takes `args[0]` as a page URL
  and never starts Python. The Windows runner (`windows/runner/main.cpp`) also creates its window before Dart runs,
  so the window cannot be avoided from Dart alone.
  **Decision: the helper runs without the runner.** The build copies its own Python interpreter, `python.exe`, into the
  Windows folder (`helper_interpreter.py`, a step after the last flet pass). The copy loads the app's runtime DLL,
  and the build stops unless the copy reports the same Python version as the build's own. The helper is started as
  `python.exe -I -c <bootstrap> --replace-installed <install-dir> <download> <blake3> <runner exe name>` from the
  temporary copy of the install folder, with `CREATE_NO_WINDOW`. The runner's name is passed explicitly, since
  `sys.executable` is now the interpreter. Why not a runner patch: the runner's early exit would need the serious_python
  entry point with the app's `main.py`, which is not documented, and the Dart host would still need a change.
  Observed on the real build (0.27.5 then 0.27.6, copies in a neutral folder): argv reached Python (log line with the
  full argv), `sys.executable` was the temporary copy's `python.exe`, the helper showed no visible window in any
  run (0 visible top-level windows of its process), a successful run swapped the folder to 0.27.6 (old copy kept at
  `Renar.old-<time>`, the zip deleted, restart by Explorer, exe version 0.27.6), and a run where the new folder could
  not be put in place (a file held open in the staged folder) exited 1, restored the old folder unchanged and wrote
  `last-install.json` `{"version": "0.27.5", "code": 1}`. A missing or refused download exited 2 and restarted the
  installed copy. Known leftover: the staged `<name>.new` folder stays when it is held open at cleanup time (the
  cleanup logs that error and keeps the folder's mark, so the 40-minute sweep removes it). Not yet seen: the banner click and the UAC prompt.

**Why:** the Android updater asks the backend, and the house rule is that every app updates in every install mode.
A desktop copy has no store, and the owner wants the forges to be the source of truth. Swapping the whole folder
matches how the Flet build is shipped; swapping one exe would leave the data and runner out of step.

### The updater removes superseded downloads, and stamps a swapped-out folder with the swap time

After each successful update check, the downloads of older releases go: Android's APKs and `.part` files, and the
desktop `renar-update-*` zips and `.part` files. The offer the app shows (ready, downloading or installing) is kept.
A declined or failed install keeps its download until the next successful check removes it; with automatic checks
off, that waits for a manual check. The start is never a sweep: another copy of the app may be using its zip. Only update-download names are touched: the choices and the record of a missed
install are never removed.

Update checks may overlap (the automatic one, a server version change, "Check now"). The check started last is the one
whose answer is kept: an older answer that finishes later is dropped, and a failed check keeps a release already on
offer. The keep list and the deletions run under the controller's lock, so a download started meanwhile keeps its
`.part`. The offer being checked, downloaded or ready is always kept.

The desktop swap stamps the folder it moves aside with the swap's time. A rename keeps the folder's old modification
time, and the 40-minute leftover sweep reads modification times, so without the stamp the copy just replaced would be
deleted at once.

**Why:** a release is up to 200 MiB and nothing removed the older ones, so they piled up on disk.

### `--publish` authenticates with the backend's API token, keyed by host

`uv run build apk --split --publish` sends `Authorization: Bearer
<ADMIN_API_TOKEN>` to `<ADMIN_PATH>/app-releases`. Both values come from the
OS keyring (service `renar-backend-admin`), under keys named after the API
host the build targets: `<host>:api_token` and `<host>:admin_path`. Neither
has a default; a missing one stops the command before the build.

**Why:** the backend's panel sign-in needs an authenticator code, which a
script can't type, so it accepts a separate token on the upload routes only.
Dev and prod have different tokens and admin paths, and a build can target
either, so one shared key would upload with the wrong one. The admin path
can't default to `/admin`: a server that renamed it treats `/admin` as a
honeypot and permanently bans the caller's IP.

### `flet_web` asset re-branding runs automatically, every start

`brand_flet_web.py` overwrites Flet's default favicon/PWA icons/splash
screen with Renar's own, copying into `flet_web`'s `site-packages`
install. It runs on every app start (idempotently — only writes files that
differ) rather than once at install time.

**Why:** a `flet` package upgrade or a fresh virtualenv would silently
restore the generic Flet logo, since those assets live inside the
dependency's install directory, not the app's own source tree. Running it
on every start means there's no manual "remember to re-brand" step, and a
read-only install (where the copy fails) just falls back to Flet's
defaults instead of crashing.

### Random per-process `FLET_SECRET_KEY`

`main.py` sets `FLET_SECRET_KEY` to a random value once at startup if unset or blank (a blank `.env` value counts as unset).
Flet's web build signs upload URLs (used for profile picture uploads) with
this key; without it, uploads fail silently.

**Why random-per-process instead of a fixed key:** the same process signs
and verifies its own upload URLs within a single run, so there's no need
for the key to be stable across restarts or shared across processes —
generating it fresh avoids a secret that would otherwise need to be
distributed/rotated for no benefit.

### View modules are imported lazily on first navigation

`main.py`'s `_view(module_path, attr)` helper returns a builder that calls
`importlib.import_module("views." + module_path)` only on the first navigation
to that route; `importlib` caches the module thereafter so repeat visits don't
re-import. All ~30 view builders are registered this way.

**Why:** all view imports ran unconditionally at startup before this change.
Each import pulls in flet, the views' own helpers, and anything else they
reference at module scope — across ~30 files that's a meaningful chunk of
Python's cold-boot interpreter time. That time was dead-screen time: the
multi-second gap before Flet even connects to Flutter, covered by the generic
native/startup-screen splash (see "Branded boot screen" above). Deferring them until the route is first used
shrinks that gap proportionally to the number of views the session never visits.

**Pre-imported in the background after startup (`prewarm_views`):** the
deferred import runs inside `route_change`, on the event loop, so the first
tap on a screen froze the whole app while its module loaded: 1.2 s for
Explore on a desktop (it pulls in `flet.canvas`), seconds on a phone. Three
seconds after startup a worker thread imports every registered view module,
pausing 50 ms between modules so taps keep getting a turn. The cold boot stays
as fast, and by the time a screen is opened there is nothing left to import.
A module that fails to import is logged and skipped; the route's own import
raises the same error where the user sees it. Code: `prewarm.py`.

- **Flet's own modules too:** Flet imports a control's module the first time
  `ft.<Name>` is used, so a screen whose module was already loaded still held
  the loop for 5.7 s on a busy disk. `prewarm.py` takes the names from each
  app module's compiled code (no list to keep in sync, and the sources aren't
  needed) and touches the ones Flet exports.
- **The logo's animation frames too** (`branding.load_frame_sets`): the first
  screen showing one read up to 2.8 MB on the loop. A device loads only its
  own look's sets, a web server all six, and first.
- **On web it starts with the server**, once per process: there is no cold
  boot to keep short there. The rendered tests wait for its log line, so any
  hold of the loop after that is a freeze and fails them.
- **Writes follow the same rule:** the splash colour cache is written from a
  worker thread (it held the loop for 13.7 s), and not at all on web.

### Token stored in OS keystore, not `SharedPreferences`

`main.py` stores and retrieves the login token via
`flet_secure_storage.SecureStorage` (Keychain on iOS/macOS, Android Keystore
on Android, Windows Credential Manager on Windows) rather than Flet's `SharedPreferences`.

Sign-out removes the token in the background, tried twice (`secure_removal.remove_secret`): a failed first try is a
WARNING with its traceback, a failed second try an ERROR, and the sign-out goes on. A token left behind is read again
at the next start, which signs back in, so the ERROR says so. A refused saved session (401) is cleared the same way
but without a retry: each removal's failure is a WARNING, and the start still shows the sign-in screen.

**Why:** `SharedPreferences` is plaintext (an `NSUserDefaults` plist on iOS,
a plain XML file on Android). A token stored there is readable by anyone with
filesystem access to the app's data directory, which on a rooted Android device
or a macOS sandbox escape is trivially attainable. The OS keystore gives
hardware-backed encryption at rest with no meaningful usability cost (same
async API, same single-field round-trip).

**The Rust app** writes to the store on one thread of its own, in the order asked
(`rust/crates/platform/vault/src/queue.rs`): Windows takes about 25 ms to save a secret, which held up the screen, and
with a single queue a slow save can't come after the sign-out that followed it. Closing the app waits for the queue
(`Settings::flush`). A token that can't be deleted is tried again after a moment and then replaced by an empty one,
which counts as none (`Secret::erase`), so a failed sign-out no longer signs the next start in.

Windows takes at most 2,560 bytes for one secret. A session's token has 189 with the largest numbers its claims can hold,
and the account kept for a start without the server about 1,940 with a name of 50 characters of four bytes and two
addresses of 254. Neither needs to be split.

### Session restore: 401 clears the token; network errors do not

`main.py`'s saved-session restore catches `ApiError` and `Exception` separately.
An `ApiError` with `status_code == 401` means the server explicitly rejected
the token (expired, revoked, or the user was deleted) — the token is cleared.
Any other exception (network unreachable, DNS failure, timeout) leaves the
token intact.

**Why:** a user who's offline when the app starts has a valid token that can't
be verified right now. Clearing it would silently log them out, requiring a
fresh username/password entry the next time they're online. Only the server's
explicit 401 (`{"detail": "Invalid or expired token"}`) is evidence that the
token itself is bad and should be discarded; a transport failure is not.

An unreachable server opens the usual first screen when the last `/auth/me` answer for this sign-in is kept on
the device (`views/auth/saved_account.py`; `current_account.py` decides when). The answer is kept in the secure storage under `renar.account`
(`session_keys.py`), as JSON with the account and a SHA-256 digest of the token it was asked with: never the token,
never plain preferences, never a log line. It is written whenever the newest question about the account succeeds, after a profile or
e-mail save (under the sign-in the last answer, or the offline start, named), and removed at sign-out, on a refused token (401) and at account deletion (which does not sign out, so the next start
online keeps a new one). Offline, the app sets the account id (which scopes every saved filter), applies the language
and title names, opens the first screen and shows "Cannot reach server". An answer that can't be read is ignored with a
warning; one that belongs to another sign-in is ignored too. With no answer the sign-in screen shows the notice and the
token is kept, as before. An offline start with an answer keeps asking `/auth/me` in the background, after 5 s, 15 s,
30 s, 60 s, 120 s and then every 5 min (about 40 minutes in all). The first answer applies a changed language and
reloads the screen, as an online check does. A sign-out or another sign-in stops the retries, and closing the session
cancels them. A 401 on that answer signs out as usual.

The theme follows the account (decided by the owner on 2026-12-23; until then each device kept its own). The picker
saves a pick on the account and on the device; `branding/account_theme.py` applies the account's at sign-in and at
every answer about the account, and saves it here so the next cold start paints it at once. Offline, the screens use
the device's own. Three things keep the device's theme: a theme the user built, which lives only on that device; a
name this version doesn't know (a newer app's theme); and a premium theme once premium has ended, since the server
keeps the pick for a renewal. A device where nobody picked a theme shows the default, which is not a pick of its own.

**Why:** the language, the title names and Home's styles already followed the account, and a theme picked on the phone
that never reached the desktop read as a bug.

### No tray, hide button or start at logon on the desktop

Decided by the owner on 2026-12-23: Renar's desktop app is an exception to the owner's app-wide hidden-mode standard
(tray icon, hide button, close to tray, start at logon, `--minimized`, single instance).

**Why:** the standard is for apps that work in the background. All Renar does while nobody looks is ask once an hour
whether there is an update, which the next start does as well. A tray icon and a start at logon
would take the user's space for nothing. New background work (reminders of new episodes, say) reopens this.

### A bypassed account's email verification is offered, never enforced

`profile_view.py` shows a "Verify email" tile only when `/auth/me` reports
`email_confirmation_bypassed` (the backend auto-confirmed the account
because registration didn't require it at the time — see renar-backend's
`docs/design-decisions.md` on `email_confirmed` vs.
`email_confirmation_bypassed`). Tapping it routes into the same
`confirm_email_view` used by login-gate reminders, in session mode, with a
distinct `confirm_reason: "voluntary"` — deliberately worded as an offer
("you can verify it here anytime, but there's no obligation to"), not the
grace-period/cleanup warnings the other entry points show, since nothing
is actually at risk for this account.

**Why:** the account is already fully functional — `email_confirmed` is
already `True`, nothing in the app is gated on it. Reusing the grace-period
copy here would manufacture urgency around a decision (whether to prove
ownership of an address the backend already trusts) that has no deadline
and no consequence either way.

### Branded boot screen: a Flet 1.1 extension, not build-time patches

Flet 1.1 names its boot screens: `[tool.flet.boot_screen] name = "renar"` in `pyproject.toml` makes the build ask the
`flet_apk_installer` extension for a screen called `renar`. Its `createBootScreen`
(`flutter_packages/flet_apk_installer/src/flutter/flet_apk_installer/lib/src/extension.dart`) returns
`RenarBootScreen` (`lib/src/boot_screen.dart`), which runs before Python starts and covers both boot stages (the
first-run unpack and the start-up). Before Flet 1.1 the launcher patched Flet's checked-out `main.dart` and its pub-cache
`loading_page.dart` instead; Flet 1.1 has neither any more, so those patches did nothing and the app showed Flet's stock
spinner. They are gone.

The screen reads `renar.theme` / `renar.custom_theme` straight out of `SharedPreferences`, the same keys and storage
`branding/themes.py` writes, and picks the matching background and accent. The table it needs, the two keys and the
two marks (`icon_small.png` for a dark ground, `icon_small_light.png` for a light one, base64) are generated from
`THEMES` by `launcher._stamp_boot_screen()` on every build, into the staged extension
(`build/flutter-packages/flet_apk_installer/lib/src/boot_themes.dart`); the Dart never copies them by hand. A theme with
no explicit bg of its own (built-in seed-only themes, every custom theme) falls back to Material's own "no seed"
default, the same literal `main.py`'s `splash_bg` uses, so the two never drift apart. The accent is each theme's own
"yellow" role, since Dart cannot reproduce Material's HCT algorithm from a seed; Midnight and Light, whose accents are
named Material colours, show a neutral grey bar. A boot error is handed to Flet's own `FletBootScreen` error view.

With no theme picked on the device, the first screen has a look of its own: signed out or on the welcome tour it
follows the OS (Gruvbox light or the dark default, on the signed-out tonal surface); signed in it's the default theme.
The theme keys can't tell those apart, so `branding/boot_look.py` records which one the app showed under
`renar.boot_follows_os` (a bool, written once per change from `match_signed_out_theme`), and the boot screen paints
`kSignedOutLight` / `kSignedOutDark` (the OS's brightness) or the default to match. A first launch has no record and
is signed out, so a missing key counts as "follows the OS". Before this, 0.27.2 painted the dark default before a
light sign-in screen on every fresh install; the Flet 1.0 loading page had the same gap.

Verifying it takes a real cold start on the emulator (light, dark and a custom theme): the Dart can only be compiled by
`uv run build apk --split`, which needs the Android SDK and Flutter.

**Android 12+ needs its own, more padded splash icon.** `assets/splash.png`
/`splash_dark.png` fill ~85% of their canvas, which is right for a full-bleed
centrepiece but wrong for API 31+: `windowSplashScreenAnimatedIcon` renders
into a much smaller, masked area that expects adaptive-icon-style padding, so
the unpadded mark reads as barely-there. `branding-tools/
gen_logo_splash_android12.py` generates `assets/splash_android.png`
/`splash_dark_android.png` with the content at ~60% of canvas, and Flet's
`customize_splash_images()` picks those up by filename convention
(`splash_android.*`) and wires them to `flutter_native_splash.android_12.image`
/`image_dark` automatically.

**Verified** on an API-34 emulator: the native splash draws the padded mark
centred and clearly legible. Worth recording because it was long-suspected
broken and is easy to mis-test — the physical test device is Android 11
(SDK 30), one level below the SplashScreen API, so it takes the
pre-Android-12 `launch_background.xml` path and exercises none of this. Any
future check of this needs API 31+ hardware or an emulator.

**The shipped loading screen is the design; this spec is the reference.**
It was originally built from a mockup on a web page that no longer exists, so for a while the backlog
carried a "doesn't match the design" item measured against something nobody
could open. Owner confirmed (2026-08-13) the current look is what's wanted, so
the spec lives here instead of behind a URL that can rot:

- Background: the saved theme's own `bgcolor`, falling back to Material's "no
  seed" default (`#fffbfe` light / `#141218` dark) for the many themes that
  carry none.
- Mark: 72px, centred, breathing (scale 1.0→1.08, cosine, 1800ms cycle, 24
  baked frames), no opacity ramp.
- Bar: 130×3px, indeterminate, `year2023` style, in the theme's own "yellow"
  accent over a 14%-opacity track of the same color.
- Layout: single centred column, mark above bar, 12px gap, no status text, no
  percentage, no app name or version.

The bar is deliberately indeterminate and textless: nothing here can honestly
measure how far along an interpreter cold boot is, so a moving-but-unquantified
bar is the truthful signal and a percentage would be invented.

**On mobile there is exactly one loading screen, and it is the Dart one.**
`loading_page.dart` renders the brand whenever there is no *error* to show —
not only while Flet's `isLoading` is set — and `main.py` paints no splash of
its own on Android/iOS, leaving `page.views` empty until the real destination
is known. So the branded screen simply stays up for the whole wait and there
is exactly one transition, into the app itself.

**Why:** there used to be two — the Dart one covering Python's cold boot,
then a pixel-identical Python one covering session restore — and the hand-off
between them was visible. Flet clears `isLoading` the moment the client
registers, which is long before Python has painted anything, and with no
views yet Flet renders the loading widget empty; then it fades a
newly-added `View` in over ~300ms. Measured on-device (Redmi Note 8 Pro,
Android 11, screen capture stepped frame by frame): **~190ms of blank screen
followed by a ~730ms fade-in of a screen identical to the one it replaced.**
That is the "it reloads the loading screen near the end" report. Keying the
brand off "no error" and dropping the second screen removes both: the same
capture after the change shows 18.2s of uninterrupted loading screen and a
single 215ms transition into the app.

**Two traps in that Dart condition.** `message` is not an error channel: while
`isLoading` is set Flet passes `appStartupScreenMessage` ("Starting Renar…")
through it, so keying purely off `message == ""` renders that perfectly normal
status text in the red error box — which is exactly what the first attempt
shipped to the device did. The condition has to be `isLoading || message ==
""`. And the widget must keep rendering *after* `isLoading` clears, which is
the entire point: that window is where the blank used to be.

**Desktop and web still paint their own splash.** `flet run` and the web build
use a prebuilt client whose `loading_page.dart` is Flet's own, so the patch
never reaches them and skipping the splash there would leave a genuinely blank
screen. That splash paints before `main()` awaits anything, for the same
reason as above, and takes its colors from the cache below.

**The breathing mark is phase-locked to the wall clock on both sides.**
Neither side derives the breath's phase from how long it has been on screen:
the Dart side reads `DateTime.now()` and Python's `pulsing_logo()` reads
`time.time()`, both reducing it modulo the same 1800ms cycle and quantising to
the same 24 steps `gen_logo_pulse_frames.py` bakes the frame set at, with the
same cosine curve. Pinned to one absolute clock rather than to their own start
times, both draw the mark at the same size at any given instant, so the mark
survives a remount — including the desktop splash's own re-skin — without
restarting its breath.

**Why:** the Dart side originally ran its own `AnimationController`
(`repeat(reverse: true)`, a linear ramp) while Python restarted its frame
playback from frame 0 on mount. This was found while chasing the hand-off
artifact above and is no longer load-bearing for it — mobile no longer has a
hand-off at all — but it is kept because the two implementations should draw
the same animation, and because anything that remounts the mark would
otherwise visibly restart it. The Dart side also animated opacity (0.88→1.0),
which the baked frames deliberately don't carry (see `pulsing_logo()`'s
docstring), so the logo jumped in brightness; that ramp is gone rather than
reproduced. The Dart side is quantised to the frame set's 24 steps rather than
drawn continuously for the same reason: drawn smoothly it would sit up to half
a frame ahead of whatever frame Python was about to show, which is a visible
twitch at a swap even
though it looks better in isolation.

**Why these two separate patches:** `main.dart` lives inside `build/flutter`
(the checked-out template, re-used across builds of the same flet version) and
covers the gap after the native OS splash is dismissed until Python finishes
cold-booting. `loading_page.dart` lives in Dart's global pub-cache (keyed by
flet version, shared by every project on the machine) and covers the Dart
pub-solve + Flutter framework initialisation phase inside that same gap.
Neither file has a `flet build` flag or `pyproject.toml` key that reaches it.

The layer before both of these — the native OS-level splash itself — *does*
have a `pyproject.toml` key (`[tool.flet.splash]`, baked into the OS
launch-screen resource at build time) and genuinely cannot read anything at
runtime, so it uses a fixed, theme-neutral grey rather than trying to guess
the saved theme. Its two literal colors are kept identical to
`_LOADING_PAGE_BG_LIGHT`/`_LOADING_PAGE_BG_DARK` above (`#fffbfe`/`#141218`)
on purpose: those are exactly what `loading_page.dart` falls back to for a
theme with no explicit bg of its own, which is most themes (every built-in
seed-only theme, every custom theme). Keeping the two values in sync means
the one unavoidable flash — native placeholder to real theme — isn't
doubled by a second flash between two different greys that both only ever
mean "no theme resolved yet."

The Android manifest and signing patches are idempotent, and `build()` runs a
second `_run_flet_build()` only when one of them changes a file, because the
first build compiled from the unpatched files. The boot screen needs no such
pass: its Dart is written into the staged extension before the first build.

### Startup-screen changes are verified by measuring a real cold start

Any change to the startup sequence is checked by recording a cold start on a
real device and stepping through the frames, not by reasoning about the code.
This is written down because doing it the other way cost four failed attempts
on one bug: the loading screen visibly "reloaded itself" near the end of every
cold start, three fixes were shipped from source-reading alone, and none of
them touched the real cause. Connecting a phone and measuring found it in one
pass. The recipe:

```bash
adb install -r build/apk/renar-<version>-arm64-v8a.apk
adb shell am force-stop app.renar                     # cold start, NOT pm clear
adb shell monkey -p app.renar -c android.intent.category.LAUNCHER 1
adb shell screenrecord --time-limit 30 /sdcard/cold.mp4
adb pull /sdcard/cold.mp4                              # then ffmpeg -i cold.mp4 f_%04d.png
```

Classify each frame by its median background color and its "ink" (share of
pixels differing from that background): a blank screen is ~0% ink, the loading
screen ~0.5%, a real screen >20%. That turns "it flickers" into numbers — the
bug above measured as **190ms blank + a 730ms fade-in of an identical screen**,
and the fix as **18.2s uninterrupted + one 215ms transition**. Run it twice:
the first launch after an install extracts `app.zip` and writes caches, so only
the second is a representative cold start.

**Traps this sequence has produced before, all of which cost a build cycle:**

- **Never test startup with a bare `flet build apk`.** Flet's template ships
  `showAppStartupScreen`/`showAppBootScreen` as `"False"` and it is
  `launcher.py`'s `build()` that flips them on and brands the screens, *after*
  `flet build` returns. A bare `flet build apk` produces an APK whose entire
  pre-Python phase is blank — which looks exactly like a broken splash. Always
  `uv run build apk`.
- **`message` is not an error channel.** While `isLoading` is set, Flet passes
  `appStartupScreenMessage` ("Starting Renar…") through the same field a real
  error arrives in, so a condition like `message == ""` renders normal status
  text in the red error box.
- **`await` before the first `page.update()` is time on an empty screen.**
  Flet clears `isLoading` when the client registers, before `main()` runs, and
  every `await` in `main()` is a client round-trip — including ones that look
  local, like a `SharedPreferences` read.
- **Repainting in a different theme is not free.** MaterialApp *animates* a
  theme change, so "paint a fallback, correct it later" plays as a ~300ms
  cross-fade of the whole screen.
- **Deleting `build/flutter` by hand corrupts the build.** `build/.hash/
  template-*` still claims the template is current, so `flet build` skips
  "Creating app shell" and then fails with `NotADirectoryError: [WinError
  267]`. Delete it together with `build/.hash`, which is what
  `_clear_stale_flutter_template()` already does.
- **`flet build --arch arm64` is broken for Android.** It writes the literal
  `"arm64"` into Gradle's `ndk.abiFilters`, which the NDK rejects with
  `[CXX1201] ABIs  are not supported for platform`. Use
  `uv run build apk --split`.
- **A leftover Gradle daemon holds locks under `build/flutter`,** making a
  later delete silently incomplete and the next build fail in
  `lintVitalAnalyzeRelease`. Kill the stray `java.exe` first.
- **Check the API level before trusting a splash test.** The Android 12+
  `windowSplashScreenAnimatedIcon` path only runs on API 31+; the physical
  test device is Android 11, so it silently exercises the old
  `launch_background.xml` path instead. Use an emulator for that layer (an
  API-34 AVD is what verified it).

### `launcher.py` stages Flutter extensions before the first pub solve

`_stage_flutter_extensions()` copies installed Flutter extension packages
(e.g. `flet_webview`'s Dart package) from every `site-packages/flutter`
directory on `sys.path` into `build/flutter-packages` before `dart run
serious_python:main package`.

**Why:** Flet 0.85 writes path dependencies such as `flet_webview` into the
generated pubspec, but copies those packages from the Python environment only
*after* its own first pub solve. A fresh `build/.hash` (clean checkout or
hash change) therefore fails — Dart's pub solver can't find the path
dependencies referenced in pubspec before Flet has staged them. Staging them
up-front via `BaseBuildCommand.run`'s monkey-patched hook (triggered only at
the `serious_python:main` invocation, not on every subprocess) lets a clean
build succeed in one pass.

### `_verify_android_dependencies_bundled()` catches silent APK build failures

After `flet build apk` finishes, `_verify_android_dependencies_bundled()`
opens each output APK with `zipfile` and checks for the bundle the Gradle task
that packs third-party Python packages writes — `assets/sitepackages.zip` since
Flet 1.1, `lib/<abi>/libpythonsitepackages.so` before it; either is accepted —
and that `certifi` is present inside it.

**Why:** the Gradle task that bundles third-party deps silently no-ops instead
of failing when its ABI filter matches nothing (e.g. `--arch arm64` instead of
the real ABI name `arm64-v8a`) or when `build/.hash/package`'s stale-hash bug
short-circuited the reinstall. `flet build` reports success either way and
produces an APK that crashes on-device with `ModuleNotFoundError` — with no
build-time signal at all. The post-build check raises `SystemExit` with a clear
diagnostic message rather than letting a broken APK reach a device.

### `lazy_list.py` applies all UI mutations from the page's event loop thread

`_commit(page, mutate)` schedules mutations to `column.controls` and calls to
`page.update()` onto the page's own asyncio event loop via `page.run_task`
(which uses `asyncio.run_coroutine_threadsafe` under the hood) instead of
calling them directly from `fill_chunked`'s worker thread.

**Why:** Flet's control tree and `page.update()` are only safe to call from
the loop that also dispatches incoming events (taps, scroll, navigation). A
direct call from a `ThreadPoolExecutor` worker races that dispatch loop and can
wedge the whole page: every further tap and scroll callback silently does
nothing, with no traceback or error. The same hazard exists for `page.navigate`
and is handled the same way by `views/ui.py`'s `navigate_safe`.

The worker waits for the commit with `flet_thread_safety.wait_for`, which
gives up once the loop has stopped: a worker blocked forever would keep a
quitting app from exiting.

### `branding/__init__.py` loads frame sets lazily via PEP 562 `__getattr__`

`DRAW_LOGO_FRAMES`, `SPIN_LOGO_FRAMES`, `PULSE_LOGO_FRAMES` and their
light-variant counterparts are not decoded at import time. Instead, a module-
level `__getattr__(name)` (PEP 562) decodes the `.bin` asset file on the
first access and caches the result in `globals()` so later accesses hit the
plain module global (no overhead after first use).

**Why:** `branding` is imported unconditionally at startup (for
`pulsing_logo()`, used in the startup splash). Before this change, all six
frame sets — ~150 PNG frames combined — were decoded and base64-encoded on
every cold boot, including logged-out sessions that never reach the About page
or the drawing reveal. Moving to lazy loading means only the screens that
actually need a given frame set pay that cost.

### `pulsing_logo()` plays pre-rendered frames instead of a live scale/opacity transform

`pulsing_logo()` originally drove the splash's breathing logo via a live
client-side `animate_scale`/`animate_opacity` transform on an `ft.Container`,
toggled from a self-timed server loop. It now plays back `PULSE_LOGO_FRAMES`
frame-by-frame instead — the same mechanism `animated_logo()`'s spin and
`drawing_logo()`'s reveal already use.

**Why:** the live transform produced a visible snap/jump at every rest/grown
turning point. First suspected as a timing race (the server's toggle
interval landing before the client's ease had settled), so the server-side
sleep was padded beyond the ease's own duration — that made no difference,
still snapping. Combined with `animated_logo()`'s own docstring already
noting `on_animation_end` doesn't reliably fire for this app's implicit
animations (found while building the spin indicator's `ft.Rotate`
attempt), the snap looks like the client-side retargeting itself isn't
trustworthy here, not a Python-side timing bug. Frame swapping sidesteps
implicit animation entirely — each tick just sets `img.src` to a
pre-rendered PNG — the same operation the spin/draw indicators already use
without this artifact. Trade-off: the frame set only varies scale, not
opacity, so the live version's dim-to-bright fade is gone, not just
re-encoded (see gen_logo_pulse_frames.py).

### `title_view.py` preserves scroll position across episode-toggle rebuilds

`body.on_scroll` tracks the current pixel offset into a `scroll_state` dict.
After any rebuild that replaces `body.controls` wholesale (e.g. an episode
toggle's `refresh_item_status()` → `load_season()`), `body.scroll_to(offset=
scroll_state["pixels"], duration=0)` is scheduled via `page.run_task` to
restore the position.

**Why:** `body.controls` replacement (not insertion) resets the scroll offset
to zero — Flutter treats it as a brand-new list. Without the restore, every
episode checkbox tap visibly jumps the screen back to the top. `duration=0`
makes the restore instantaneous (no animation) so the jump-then-snap isn't
visible, same technique as `upcoming_view.py`'s history-insert scroll
correction.

### A still-airing show is never "Finished"

`media_labels.allowed_statuses()` / `status_options()` drop `"completed"`
for a `tv_show` whose `show_status` is known and not in
`SHOW_ENDED_STATUSES`, so neither the title page's status dropdown nor the
library tile's "Mark as …" menu offers "Finished" for it. The backend keeps
an up-to-date airing show under `watching` (see the backend's
design-decisions.md, "An airing show is never completed"), so there is no
"Caught up" status any more; `status_label()` is a plain
status → label lookup. The Rust app shows being up to date on the
progress bar instead, see "Being up to date is a colour and a word, not a
status".

**Why:** "Finished" (or the old "Caught up" variant of it) for a show still
airing hid it from every "In progress" view, e.g. the Upcoming tab's
default filter, while new episodes were still coming. An unknown
`show_status` keeps "Finished" available (no evidence the show is airing).

### Progress counts only what has aired (Rust app)

`model/api/src/progress.rs` is the one place that works out how far a reader
is, for the library card, Explore's card, the title page, Home's series
figure, other people's libraries and the feed. A series' share is
`(episodes_aired - episodes_left) / episodes_aired`, and the title page adds
how many announced episodes are still to air, except for a series that has
ended. From a server that doesn't send those two numbers the app takes the
older share, `episodes_watched / total_episodes`; `LATE` in
`rust/scripts/wire.py` names the fields that an older server lacks and a
newer one always sends. A series of which nothing has aired has no bar.

A write answers only the status and the count of episodes watched, so
`Entry::move_to` estimates what is left until the entry itself is read
again, a moment later.

**Why:** `total_episodes` includes announced episodes, so a reader who had
seen everything looked behind.

### Being up to date is a colour and a word, not a status (Rust app)

With every aired episode seen, the bar of a series in progress takes the
"Finished" colour (the reader's own with Premium), and the status doesn't
change. A paused or dropped series keeps its own colour: the reader put it
away. The bar tells a screen reader "Up to date", and the title page writes
it. Finished titles have the same colour, on the title page too, whose bar
was always the theme's main colour. The colours are in one place,
`ui/shared/src/progress.rs`. On the page itself they are moved in lightness
until they stand out from the bar's trough at 4.5 to 1; over a poster they
are as chosen.

**Why:** an airing show stays in progress when caught up, so its bar never
changed and nobody saw that they were done for now.

### One way out of the library, on every screen (Rust app)

The library's menu, the pages of films, series and books, and the tick on
Explore's cards share the question (`AskToRemove`) and the removal
(`remove_from_library`), both in `ui/shared/src/removing.rs`. The removal
goes on when the screen closes, and tells every screen. An entry that
another device removed first counts as removed, and a title's page that
finds its entry gone offers to add the title again.

Explore knows its titles from `GET /media/keys`, which doesn't say whether
one is graded, so there the question always warns that progress and rating
go too, unless the title was added or changed since the list came. A key
without its entry's id, from an older server, keeps a tick that does
nothing.

### Upcoming offers no finished or dropped titles (Rust app)

The chips are All, In progress, Planned and Paused. A saved filter of
Finished or Dropped opens as In progress.

**Why:** nothing is to come for a title somebody finished or gave up.

### Frontend/backend version shown to every user, no admin role gate

Profile → About shows the frontend version (via `importlib.metadata`,
falling back to `pyproject.toml` for un-installed dev checkouts, then to
the build-time `_version.py` stamp inside packaged builds) and the backend
version, fetched from the already-public `GET /` (`{"version":
app.version}`).

**Why:** version numbers aren't sensitive, and the backend already exposes
its version unauthenticated at `/` for reachability checks. The backend's
`/admin` panel (HTTP-Basic, not tied to user accounts) already covers real
admin needs; adding a per-user admin role to the `User` model just to gate
a version string would be schema/auth churn for no security benefit.

### A word only a newer server knows doesn't lose the answer (Rust app)

Kinds of title, statuses and the like are enums, and one unknown word used to make a whole library unreadable. In a
field that always has one, such a word is `Unknown`: the row is shown as "Other", with a plain icon, and it is in no list
of choices. In a field that may be empty (where something was watched, how its date is known) it is none. The
row stays because pages are counted by their rows. `rust/scripts/wire.py` (`GROWS`) names the enums; those of answers
the app doesn't read have none of this.

## Navigation

### Manual view-stack management instead of relying on Flet's route history alone

`route_change` in `main.py` distinguishes three cases explicitly: replaying
the same route (e.g. after a `view_pop`-triggered `page.go`), the first
authenticated screen after login (clears history so "back" can't return to
the login screen), and normal forward navigation (push onto the stack).

**Why:** Flet's default view stack doesn't know about the login/logout
boundary — without clearing `page.views` on login, the Android back button
would let a user navigate back into an authenticated session's history
after logging in fresh, or back to a stale login screen after already
being authenticated.

### Leaving the app takes two presses of Android's back button (`exit_guard.py`)

The first view of the stack has `can_pop=False` and an `on_confirm_pop` that
shows "Press back again to exit" and lets go on a second press within 2 s.
Android app only.

**Why:** `page.on_view_pop` never fires for the last view, and
`page.window.destroy()` does nothing on phones, so the check that used to be
there never ran: one press closed the app.

Flet starts every page with a blank `/` view. On phones nothing is painted
before the first screen, so that view was still there, and a restored session
put Home on top of it: Back went to `/`, which showed Library.
`main.py`'s `_NOT_IN_HISTORY` lists the routes the first signed-in screen
replaces, `/` included.

### All AppBar back buttons use the history-aware `back_button` helper

Every screen's AppBar back arrow uses `views/ui.py: back_button(page,
fallback=route)`, which pops the Flet view stack (like the Android hardware
back button) and only falls back to a fixed route when the stack is empty.
Raw `page.navigate(route)` as a back action is a bug: it pushes a new entry
onto the stack rather than popping it, so repeated back presses grow the
stack unboundedly instead of returning the user to where they came from.

The `fallback` route is the screen's natural single parent (e.g.
notifications → `/profile`). The public user profile (`/user`) is the
canonical example: reachable from the social feed, people search, the
following list, and comment authors on title/episode pages — all via the
shared `views/ui.py: open_user_profile` helper — so its `fallback="/social"`
is correct for the case when no prior history exists.

**Why:** a history-pop is always correct regardless of where the user came
from; a hardcoded route silently works only when the navigation is linear.

### Double-press-to-exit on Android hardware back

At the root of the view stack, the first back-button press shows a
"press back again to exit" snackbar and starts a 2-second timer instead of
closing the app immediately; a second press within that window exits.

**Why:** matches the platform convention most Android apps follow, and
prevents an accidental single back-press (common when navigating a deep
stack) from exiting the whole app instead of just going up one screen.

### Episode swipe navigation is guarded by a `busy` flag, not debounced by time

`episode_nav.py`'s prev/next swipe handler (`on_swipe_end`) drops any new swipe while a
navigation is already in flight (`state["busy"]`), cleared only once `load()`/`go_to()` fully
settles — not a fixed-duration debounce.

**Why:** `load()` is a multi-request round trip run on a background
thread; a drag-end gesture can fire more than once, or a second swipe can
land before the first finishes, and both calls read/mutate the same
`season`/`episode` closure variables. A time-based debounce would still
let a swipe through mid-request and reintroduce the race (episode jumps
then snaps back). Gating on "is a navigation still in flight" instead of a
clock closes the actual race regardless of how long any given `load()`
takes.

### "About Renar" and "Legal" are separate screens

`views/profile/about_view.py` (brand story: name, mark, palette) and
`views/profile/legal_view.py` (TMDB/TheTVDB attribution, Privacy Policy /
Terms of Service links) used to be one screen — the legal content was a
card at the bottom of About. They're now two Profile tiles under the
"About" section, each with its own route (`/about`, `/legal`).

**Why:** the brand story is written to be read start-to-finish and ends
on a deliberate emotional beat (the palette/mark section); compliance
boilerplate sitting right after it undercut that, and the two audiences
(someone curious about the name vs. someone looking for the privacy
policy) don't overlap. Splitting also means TMDB's required attribution
sentence — left untranslated, in the exact English wording their API
terms specify — doesn't sit awkwardly amid otherwise-fully-localized
prose.

### TMDB logo on the Legal screen: solid fill on the path, not a CSS class

`assets/tmdb_logo.svg` (the official square mark from
themoviedb.org/about/logos-attribution, embedded base64 into `legal_view.py`
next to the required attribution sentence, same pattern as
`assets/badge_premium.svg`/`badge_verified.svg`) ships with `fill="#01b4e4"`
set directly on the `<path>` element, not via a `<defs><style>.cls-1{fill:…}`
class selector the way TMDB's downloaded SVG defines it.

**Why:** the class-selector version rendered solid black in Flet's web
canvas — no error, no warning, just the wrong (default) fill — because
Flet's SVG renderer doesn't resolve `<style>`-block class selectors, only
presentation attributes/inline styles on the element itself. TMDB's SVG
also ships the mark as a gradient (`fill:url(#linear-gradient)`) between
three brand colors; that gradient reference has the same problem, so the
fix collapses it to a single solid blue rather than trying to get a
gradient `<defs>` reference working too.

**How to apply:** any future SVG asset dropped into `assets/` — if it
comes from a class-selector or `<defs>`-referenced fill (common in
Illustrator/exported brand SVGs), flatten it to a `fill="#hex"` attribute
directly on each shape before trusting it renders correctly here; verify
with an actual screenshot; a black silhouette where a colored mark was
expected is the tell.

### About section rows and the third-party licenses page

Profile → About ends with the build, the author, the Breren mark, the app's
license, the third-party licenses and a way to report a problem
(`views/profile/profile_view.py`, `about_rows.py`, `license_view.py`,
`third_party_licenses_view.py`).

**Why the notices are stamped at build time:** the packaged app has no
`pyproject.toml`, no `pubspec.lock` and no pub cache to read. `launcher.py`
`_stamp_licenses()` collects them while it builds (`licenses.py`, with
`license_python.py` and `license_flutter.py`) and writes `_licenses.json`, which
ships with the app, and the app's own license to `_app_license.json`: the About
title reads that small file alone, never the whole notice stamp. A source checkout reads the Python list live and shows no
Flutter list. A Python package with no license text stops the build by name before the
slow flet pass starts, because the notices of MIT, BSD and Apache-2.0 packages
must travel with every copy. A Flutter package is checked only after the first
pass, because `pubspec.lock` (which names the Flutter packages) exists only once
that pass has run.

**Why a flet pass may run twice:** `pubspec.lock` only exists after the first
`flet build` pass, so on a clean `build/` the launcher stamps the Flutter list
after that pass and runs one more pass, which packs it into the app.

**When the lock before the pass is trusted:** a `pubspec.lock` left in
`build/flutter` by an older build can name package versions the pub cache has
since moved past (seen 2026-12-06: `android_file_picker 2.1.6` while the cache
held 2.2.2), and reading it stopped every build. Before the first pass,
`_stale_flutter_lock()` looks for any hosted package of the lock missing from
the pub cache; if one is, the stamp waits for the fresh lock the pass writes,
and the stamp after the pass is the one that must find every license (a
package without license text still stops the build there). `uv run build
--help` (or `-h`) goes straight to flet and stamps nothing.

**Where a notice text has to come from:** flet's wheel declares Apache-2.0 but
ships no text, so the standard Apache-2.0 text is bundled
(`assets/licenses/apache-2.0.txt`). The project's own packages
(`flet-apk-installer`, `icon_theme_switcher`) carry the project's LICENSE.

**Why only public links are shown:** all three forges are private today, so
no source, release or changelog row is shown. "Report a problem" is a `mailto:`
link with the version in its subject.

**Why the Breren mark is two files, with its colours on each element:** the
dark and light copies (`assets/breren-logo-dark.svg`, `-light.svg`) are the
original mark, unchanged geometry, with the colour of each rampart's stroke and
each hut's fill written as an attribute of that element. flutter_svg ignores the
original's `@media (prefers-color-scheme: dark)` block, and it also ignores the
`<style>` class rules (the same finding as the TMDB logo above), so a copy that
only changed the `<style>` block rendered as black dots. The app picks the copy
by the theme's brightness, not by the OS.


## Localization

### English source strings are the translation keys — no key namespace

`i18n/__init__.py`'s `tr(page)` returns a function that looks up the literal English
string in the current language's table (`translations.py`); an untranslated
or brand-new string just falls through and displays in English.

**Why:** avoids maintaining a separate symbolic key (`"library.title"`) for
every string on top of the English text itself — the English string *is*
the key, so adding a new UI string never requires touching the translation
tables, and a missing translation degrades gracefully instead of showing a
raw key like `library.title` to the user.

### No text for a reader has a dash for punctuation

No key and no translation has "—" in it. Only "—" alone is used, for "no
value", and "–" between two years or days. The server's own errors have some: `server_details.py` gives each of those an
alias without it, keyed by the words the server really sends.

**Why:** a comma, a colon or a full stop reads better in all six languages. `rust/crates/model/i18n/tests/texts.rs` and
`tests/test_translations.py` refuse new ones.

### The Galician words are settled, one for each thing

The RAG's and DRAG's norm, never Spanish adapted. When two words are correct, the app uses this one:

| Thing | Word | Not |
|---|---|---|
| film | filme | película |
| poster | cartel, carteis | póster, cartaz |
| rating, to rate | valoración, valorar | puntuación, puntuar |
| première | estrea, estreas | estreo |
| tab, of the app and of a browser | separador | pestana, lapela |
| app | app | aplicación |
| computer | computador | ordenador |
| to show, to hide | amosar, agochar | mostrar, ocultar |
| try again | Téntao de novo | Inténtao, reintentar |
| default | predeterminado | por defecto |
| an episode's picture | imaxe de episodio | fotograma |
| rewatch | repetición | revisionado |
| what a reader asks of Renar (verification, an export) | solicitude, solicitar | pedido |
| a request between the app and the server | petición | pedido |
| settings | configuración | axustes |
| banned | expulsada | suspendida (that is "suspended") |

An instruction speaks to the reader as "ti": "Introduce o código", not the infinitive. Quotation marks are "".

**Why:** the tables grew screen by screen, and the same thing had two or three names. A new text takes its words from
here.

### One place says what a status, a day or an episode is called

`renar-ui-home`'s `wording` (statuses and their verbs, a show's state and counts, days, what is out) with its
`episode_label` and `next_episode` is what every other screen uses; `renar-ui-watch`'s days and `renar-ui-share`'s facts
only fit them to their own types. Work that goes on after its screen closed runs through `renar-ui-shared`'s `outlive`.

**Why:** upcoming, library, share, title, watch and social each had a copy, and a change to one left the others behind.

### Genres are translated in the app, and only TMDB's

The server sends genres as TMDB names them in English, and a book's as Open Library's readers wrote them. The app says
TMDB's 27 (`rust/crates/model/i18n/src/genres.rs`) in the reader's language; any other stays as it came.

**Why:** TMDB's list is short and hardly changes, and TMDB has no names in Esperanto, so asking it for each language
would still need a table here. Only words on the list are looked up, because a book's subject can be the same English
word as a text of the app with another meaning.

### Account settings sync across open sessions — pushed via SSE, not polled

Changing a rendering-affecting account setting (language, theme,
show_original_titles, home_hero_enabled, home_progress_style,
episode_label_style, avatar, background, or any of the premium style
picker's colors) on one device is pushed to every other currently-open
session on the same account, which re-renders the screen it's showing
within about a second — no navigation or app-resume required on the
receiving end.

**How:** the backend (`renar-backend`'s `routers/events.py` +
`events.py`) exposes `GET /events`, a Server-Sent-Events stream per
session; `PATCH /auth/profile` and `PATCH /premium/style` publish a
`settings_changed` event to it after committing. `events_stream.py`'s
`EventsListener` keeps one such stream open for as long as the account is
signed in (auto-reconnecting with backoff if it drops) and, on receiving the
event, calls `check_remote_settings(force=True)` immediately: it re-fetches
the profile, applies the language if it changed, and compares a snapshot of
every rendering field listed above against the last-seen one — if *any*
differ, it calls `reload_views()` to rebuild the screen currently on
screen. `SharedPreferences` only caches the language for the pre-login
screens and offline starts.

Signing out closes the stream and the next sign-in opens its own, with its own
token. A refused token (401) ends it instead of retrying forever. The server
sends a heartbeat every 25 s, so 60 s without a byte means a dead connection
(a phone that slept, a network change) and it reconnects; with no read timeout
such a stream looked open for good. A failure while handling an event is
logged as that and doesn't drop the connection.

A throttled fallback (`check_remote_settings(force=False)` from
`route_change`, at most once per 15s) stays in place for when the SSE
connection itself is unavailable (proxy blocking streaming responses,
brief backend restart) — it runs *after* `page.update()` for the
navigation already in flight so it can never swallow/interrupt the tap
that triggered it; if it does find a change, that lands as a second,
separate re-render of the screen already reached. `AppLifecycleState` →
`RESUME` also forces an immediate check, for the same reason as before.

**Why SSE, not a WebSocket:** the `websockets` package (needed for
FastAPI's `WebSocket` support) has no prebuilt wheels for this app's
Android/iOS build targets — the same class of problem the flet-web
dependency-group comment above documents for `uvicorn[standard]`'s native
extras. SSE is a plain streamed HTTP GET, so it works over `httpx`, a hard
dependency already shipped on every platform.

**Why polling wasn't enough on its own** (kept only as a fallback):
startup/login sync alone doesn't help — Android keeps the app process
alive in the background for long stretches, so a change made elsewhere
wouldn't show up until the process was killed. `RESUME` alone isn't enough
either: desktop window managers don't reliably fire
`AppLifecycleState.RESUME` on window refocus, so a desktop session left
open could go its entire lifetime without ever re-checking, and even the
navigation-triggered poll only caught a change once a screen change
happened to occur, or after up to 15s of throttling.

**Not covered by this channel:** actual data — watch status, library
additions, comments, notifications — none of that goes through `/events`.
This is account-settings sync only; see `TODO.md` for the
data-sync gaps ("Watch Next" staleness, Explore's stale "added" state,
etc.), which are a separate problem.

**Same-session echo suppression:** `publish_event` fans a `settings_changed`
event out to *every* open session on the account, including the one whose
own PATCH triggered it — there's no session-affinity exclusion on the
backend side, by design (it's simpler, and the sync is meant to be
symmetric across devices anyway). Left unhandled, a page that makes its
own optimistic, no-reload edit to a rendering field (e.g.
`home_progress_style_view.py`'s color/style pickers) would still get
`reload_views()`'d out from under itself moments later once its own PATCH
echoes back over SSE — reliably on mobile, since `RESUME` firing on nearly
every touch interaction forces the same check independently of the SSE
round-trip; rare on desktop, where window managers don't fire `RESUME`
that readily (see above), which is why this symptom was mistaken for
already-fixed Flutter-reconciliation churn until reproduced on-device (see
git history for the full round-by-round diagnosis). `main.py` exposes
`page.note_own_settings_change(user)` for exactly this: called with a
PATCH's own fresh response, it updates `check_remote_settings`'s
last-seen snapshot immediately, so the self-echo that follows compares
equal and no-ops instead of reloading. Call sites making an optimistic
edit to a rendering field should call it; call sites that already do a
full `reload_views()`/re-render of their own accord (the language dialog
above) don't need to.

**The same echo for data events:** `library_changed` and `comment_changed`
come back to the session that caused them too, and the events listener
answered with `reload_views()`. Every Library or Home action (favorite,
status, next episode) and every comment or like on a title therefore rebuilt
and refetched the whole screen right after the screen had applied the change
itself, the main reason the app stalled after an action on a phone. These
events carry no payload to compare, so the rule is time-based:
`ApiClient._request` tracks this session's non-GET requests, and
`wrote_recently()` is true while one is in flight or finished less than
`_OWN_ECHO_WINDOW_S` (3 s) ago; `_event_reloads_view` skips the reload then.
The event is published before the write's response is sent, so it normally
arrives while the request is still in flight. Trade-off: a change made on
another device within those 3 s is not shown until the next refresh or
navigation. `notification_changed` is exempt, as only the server's episode
check sends it. A session id sent with each write, which the backend leaves
out of the fan-out, would be exact, but needs a backend release; this works
against any backend version.

**The Rust app** counts by what a request is for, not by its method (`Errand` in `rust/crates/platform/api/src/call.rs`):
Explore asks for the ratings of many titles with a `POST`, as they don't fit in an address, and for 3 s after each of them
what other devices changed was dropped. A call that only reads says so (`Call::reads`). It is then no write, it is sent
again when it doesn't get through, and two that ask the same at the same moment share one answer, so what tells them
apart is the body too.

`views/ui.py`'s `sync_own_settings(page, user)` wraps the call (no-ops if
`user` is `None`, i.e. a failed PATCH, or if `page.note_own_settings_
change` isn't set) so every call site doesn't repeat the same `getattr`
guard. Wired into every PATCH that touches a `_RENDERING_FIELDS` field:
`home_progress_style_view.py` (color/style picks),
`episode_label_style_view.py` and `premium_view.py` (both call it once
inside their own `load()`, since every mutating action on those pages
already routes back through a full re-fetch on success — no need to
thread the PATCH response through separately), `appearance_colors_view.
py`'s status/countdown color pickers, `profile_view.py`'s theme picker
and the `home_hero_enabled`/`show_original_titles` switches (via `switch_
tile`'s `on_toggle` contract: return the fresh `user`, or `None` if the
field isn't a rendering one — `home_on_launch`'s toggle does the latter,
since the backend never publishes for that field), and `edit_profile_
view.py`'s avatar upload. Deliberately not wired into `custom_theme_
builder_view.py`'s accent pickers — that page never PATCHes the backend
at all (see below), so there's no echo to suppress.

**A duplicate almost undid this fix on first pass:** `appearance_colors_
view.py`'s per-status color row (`status_row`) had hand-copied the same
swatch-row+hex-field state/sync logic `color_picker_with_hex` uses,
instead of calling it — needed to, since it wants its own mini-card
preview above the row instead of a plain label, which `color_picker_
with_hex` didn't support. That copy carried forward the *pre-fix* version
of the hex-field-seeding logic, so once `color_picker_with_hex` got fixed
(seed the hex field from `current` only when it isn't a palette color —
same self-inflicted bug shape as the echo above, just triggered by a
fresh mount instead of an SSE round-trip), this row kept reproducing it
regardless, being a different copy of the code. Fixed by extracting the
shared part into `synced_color_swatch_row(page, palette, current, on_pick,
..., on_change=None)` — everything `color_picker_with_hex` used to do
itself except the label — which `status_row` now calls too, passing its
own `on_change` to move the mini-card preview in lockstep. Any future fix
to the swatch/hex-field sync logic now only has one place to land.

### Text colours reach 4.5:1 in every theme

Decided 2026-12-11, the owner's choice ("darken text tokens"). Each built-in theme keeps its look: backgrounds, accents
and surfaces stay. Only text moves, to a darker or lighter shade of the same hue (lightness only, the way
`name_contrast.py` moves a user's name colour), until every text role reads at WCAG 4.5:1 on each surface it is drawn
on. Before, Gruvbox light's amber text was about 2.75:1 on tonal cards, its links 3.3 to 3.6:1, the cream labels on its
amber buttons 3.2 to 3.6:1, and grey secondary text 2.2 to 4.2:1 across the light and dark looks. Those are below WCAG
AA for body text, so every theme, light and dark, is held to the same bar.

How it is built:
- A fill role that is also used as text (`primary`, `error`, the accent yellow) keeps its fill. Its text shade is a
  theme entry (`"text"` in `THEMES`, `branding/themes.py`), read by `text_primary()`, `text_error()` and
  `text_accent(page, "yellow")` (`branding/text_colors.py`). A theme without a shade uses the Material token.
- Pure text roles (`on_surface_variant` for grey text, `on_primary` for labels on amber buttons) are set in the
  Gruvbox ColorScheme. No other role is overridden, so Flutter still derives every other role from the seed.
- Seed-only built-ins (Flutter derives their whole scheme) need no overrides: `materialyoucolor`, a dev-only
  dependency, reproduces Flutter's tonal-spot scheme (2021 spec) in the tests, and every derived text role passes.
  The app ships no palette for them.
- Custom themes have no shade of their own, so an accent, and the user's own primary or error colour
  (`theme_colors`), used as text is lifted by `readable_name_color`, the same rule as a user's name colour
  (`custom_text_shade`); the fields, error lines and text buttons of a custom theme take those shades too
  (`build_theme_from_palette` → `paint_theme_text`). A built-in accent stored by name (Midnight's `amber400`) is read
  as its Material hex (`name_contrast.named_hex`, checked against Flutter's `colors.dart`) before it is measured.
- A pasted or imported custom theme is checked colour by colour (`#rrggbb`, known keys) before it is saved or
  previewed (`custom_themes_view.checked_import`), so a malformed code is refused instead of crashing the theme build.
- `tests/test_theme_contrast.py` checks every built-in theme in its own look, a grid of custom seeds and the splash
  backgrounds, text against each surface it is drawn on (page, tonal containers, primary and secondary fills).
  `tests/test_text_colour_sources.py` fails when a Text or TextStyle takes its colour from a fill-only role.

**A mark on its own colour (Rust app).** A countdown, a rating, a percentage and a pressed reaction are filled with 12 to
16% of the colour their text has. That layer takes contrast away: `text_primary` fell to 4.0:1 on it in Gruvbox light, and
a yellow secondary of a custom light theme to 1.1:1. So `Look` (`model/theme/src/look.rs`) has a `tinted_<role>` for the
text of such a mark, measured on the thinnest and the thickest layer over a card, and `Look::tinted` does the same for a colour the reader
picked. On the picture of Home's large card a percentage stands on black at 55%, as the rings do, in the shade a dark theme
would give it, because the picture is dark in a light theme too. `text_on_error` is there because Flutter's own `on_error` is only 3.8:1 on Gruvbox's red.
`model/theme/tests/looks.rs` measures them in every built-in theme and in custom ones of every hue;
`ui/shared/tests/styles.rs` fails when a rule gives a text the colour of a fill.

A text shade is read when a view is built, so every theme switch (built-in, custom, or the OS light/dark on the signed-out
screens) runs `branding/text_follow.py`: it snapshots the shades before the switch, and afterwards sets each Text on the
open views and overlays that still holds an old shade to the new one. Nothing is rebuilt, so scroll position and typed
input stay. Fill colours are Flutter tokens and follow the theme at once, as before.

### Signed-out screens follow the OS light/dark until a theme is chosen

The free default theme is Gruvbox soft, which is dark, so the sign-in,
sign-up and e-mail confirmation screens used to render only dark. Every
screen needs a light and a dark look, so on a device with no saved theme
these screens follow the OS: Gruvbox light on a light system, Gruvbox soft
on a dark one (`branding/themes.py`'s `match_signed_out_theme`, called by
`main.py`'s `route_change` before each screen is built, and again when the
OS switches while one is open). It only changes how those screens look:
it's never saved, so the premium gate on picking Gruvbox light doesn't
apply. Signing in brings back the default (or the saved theme). A theme
picked on this device, built-in or custom, always wins, signed out too. The
welcome tour after sign-up or sign-in is the one signed-in screen that takes
this rule too (`main.py`'s `_theme_session` gives it `Session.ONBOARDING`): with
no theme chosen it shows the device's look, light or dark, and it repaints in
place on a switch. Once the tour is done the account's default comes back, so
the app's theme after the tour is the same as before this rule. A chosen theme
is its own look on the tour too.

The tour's colours are theme roles (`welcome_view.py`), so they show the look in
use. Text sits only on the surfaces, never on the accent. Icons and the dots
are the only things drawn in the dim role, at 3:1 or more; the accent is the
primary container and its on-colour pair, because the primary itself gives
Gruvbox light's on-primary text only 3.3:1. `contrast_on` picks black or white
by WCAG contrast, so the text on a user's own colour (a custom theme's primary,
a status colour) reaches 4.5:1 whatever the colour.

A switch while one of these screens is open repaints it as a cold start would
(item 41). Two things had stayed behind: the logo kept the other look's drawing,
and the background was `page.bgcolor` (the spec's colour) on the view on screen
but the theme's surface everywhere else. Now:

- **The mark follows the look.** Every interactive mark (`drawing_logo` on these
  screens, `home_button` in every top app bar) registers when it mounts in
  `branding/__init__.py`'s `_page_marks`. `sync_logo_theme` calls its
  `look_changed`, which shows that look's resting image and frames
  (`mark_look`). A look whose frame files aren't in memory yet is read on a worker
  thread (`page.run_thread`), never on the UI loop. A tap or double-tap after the
  switch plays the new look's frames, and a reveal in progress ends.
- **The background.** Flet paints `page.bgcolor` only on a view already on screen, so no screen relies on it: every
  view is built through `branding/themes.py`'s `themed_view`, which gives it `bgcolor=theme_background(page)` and
  keeps it in step with a switch through `branding.follow_theme`, without rebuilding the screen. See "Every screen
  paints its theme's own background" below for the colour.

### Every screen paints its theme's own background (decided 2026-12-10)

Signed-in views used to have no `bgcolor`, so they showed the tonal surface Flutter derives from the theme's seed
(`#17130b` for Gruvbox soft), while the boot screen painted the theme's palette colour (`#282828`): a signed-in cold
start went grey, near-black, warm dark. The signed-out screens had been pinned to that tonal surface instead.

The owner chose the palette: every screen, signed in or out, paints `theme_background(page)`, which is the theme's own
`bgcolor` (Gruvbox `bg0`, Nord `bg0`, …), what the theme picker promises. A theme without one (Midnight violet,
Light, and every custom theme) paints the splash fallback of its brightness (`SPLASH_BG_DARK` `#141218`,
`SPLASH_BG_LIGHT` `#fffbfe`), the colour the boot screen and `launcher._theme_splash_table` already paint for it. So
boot and the first screen agree for every theme, and the boot screen needs no measured tonal colours. Cards, sheets
and other surfaces keep their tonal colours from the seed. `tests/test_theme_background.py` fails on any bare
`ft.View(` under `views/`.

### Theme slots are set together, and the provisional theme is the signed-out look (item 60)

`branding/themes.py` `paint_theme_slots(page, theme, bg)` sets `page.theme`, `page.dark_theme` (the same theme object,
so the brightness never reads a different theme) and `page.bgcolor` in one call. Every route that changes the theme goes
through it, so no slot keeps a stale or default value. Before the first view is pushed, `paint_provisional_theme` fills
the slots from the splash cache: a cached built-in background paints that theme, a cached custom background paints a
neutral theme with that colour, and with no cache it paints the signed-out look of the brightness (the default theme in
dark, `SIGNED_OUT_LIGHT_THEME` in light). The real theme then replaces the slots with the same colours, so a cold start
shows one background from the boot screen to Home, for every theme and in both OS looks.

The cache also says whether its look follows the OS (`follows_os`: signed out or on the welcome tour, no theme chosen
on the device). `fit_splash_cache` drops such a cache when the OS has changed brightness since: the 0.29.0 release
check found a dark cold start painting one light frame, the previous run's light signed-out look, between the dark
boot screen and the dark sign-in screen. `match_signed_out_theme` rewrites the cache when only that mark changes (signing
in on the dark default keeps the theme but stops following the OS).


Tests: `tests/integration/test_e2e_signed_out_themes.py` renders sign in,
create account and confirm e-mail (opened without an account; its code form
isn't rendered), and every startup frame in light, with the browser asking for light and for dark, and checks
the background matches and the title stays readable. A switched sign-in
screen must equal a cold start's background and keep the mark at 3:1 contrast
with it. The default Playwright fixture pins `color_scheme="dark"`, so other
pixel checks don't depend on headless Chromium's default (light).

### The Android system splash follows the chosen theme (TODO 60)

The system splash is the first frame of a cold start on Android, painted by Android before any app code runs. It can't
read the saved theme, so it used one fixed colour for every theme and both OS looks. Now:

- **Android 13 and newer** (API 33): the app names a splash style per built-in theme, `renar_splash_<key>`, with
  `Activity.getSplashScreen().setSplashScreenTheme(...)`. It is called whenever a built-in or custom theme is shown
  (`show_theme`, `show_custom_theme`, so also at start after `load_saved_theme`), and only sent when the style changes.
  The style's background is the theme's page background (its `bgcolor`, or the splash fallback of its brightness for a
  seed-only theme), so the splash matches the first screen. Its icon is the light or dark mark by the theme's
  brightness, not the OS's: Android's own `-night` icon would show the pale mark on a light theme under OS dark.
- **A custom theme** has no style of its own. It paints the splash fallback of its brightness (`SPLASH_BG_LIGHT` or
  `SPLASH_BG_DARK`), so it takes the built-in style of the same brightness whose background is nearest in OKLab
  (`branding/system_splash.py`, `nearest_builtin`; ties go to the first built-in in THEMES order). Today that is always
  `renar_splash_light` for a light custom theme and `renar_splash_midnight` for a dark one, because both fallbacks are
  built-in backgrounds. The rule stays general for a custom theme with its own background.
- **Android 12 and older, and the first launch after install** (no style set yet): the fixed colours of
  `pyproject.toml` `[tool.flet.splash]`, `#fbf1c7` (Gruvbox light `bg0`) and `#282828` (Gruvbox `bg0`, the default). They
  are the signed-out look (`branding/boot_look.py`), so a signed-out screen matches them in both OS looks. They used to be
  `#fffbfe` and `#141218`, the neutral Material greys. The in-app fallback `SPLASH_BG_LIGHT`/`SPLASH_BG_DARK` is unchanged:
  it is the page colour of seed-only and custom themes, not the system splash. On Android 12 a seed-only theme therefore
  changes from the Gruvbox splash to its own page colour once the app starts.
- **Where the code lives:** `flutter_packages/flet_splash_theme/` (the Python `SplashTheme` service, the Dart method
  channel and the Kotlin plugin, the generated `res/values/renar_splash_themes.xml` and the two icon sets).
  `branding-tools/gen_splash_theme_android.py` generates the styles from THEMES and the icons from `assets/splash_android.png`
  and `assets/splash_dark_android.png` (rendered as Flet renders its Android 12 splash icon, 128 colours). The test
  `tests/test_system_splash_resources.py` fails when the checked-in styles differ from THEMES.
- **Release builds keep the styles.** Release builds shrink resources (R8), and the styles and icons are only found by
  name at run time (`getIdentifier`), so the shrinker dropped them: the native side answered `unknown_style` and the
  splash stayed on the fixed colour. `res/raw/keep.xml` (generated by `android_keep_xml()`) lists them in `tools:keep`.
  `tests/test_system_splash_resources.py` fails when that file is missing a style.
- **Checked on the API 34 emulator (2026-12-13):** the style set in one run is the one the next cold start paints, and a
  style set from the running activity applies to the next start. Still not verified: Android 12 (fixed colours, no
  API 31-32 device here), and the status bar of the boot screen, which is not the page colour for light themes (TODO 60).

### Custom themes are frontend-only — no sync, no backend, by design

Unlike the built-in `theme` picker (a `THEME_NAMES` enum value, synced via
`/auth/profile` as described above), a user-built custom theme (seed color,
accent overrides, `theme_colors` overrides) lives only in this device's
`SharedPreferences` (`branding.themes.list_custom_themes`/
`save_custom_theme`/`delete_custom_theme`, plus the already-existing
`CUSTOM_THEME_KEY` for whichever one is currently applied). There is no
backend counterpart at all — `renar-backend` has no `CustomTheme` model, no
`/custom-themes` router, no `custom_theme_id` on `User`.

**Why:** the feature never needed a server round trip — a custom theme
only ever renders on its own device, so there's nothing to protect other
users from (unlike `ring_color`/`name_color`, which render on other
people's screens and do need server-side palette validation). Removing the
backend entirely (2026-08-02) trades cross-device sync and "friend imports
your exact theme via the backend" for a simpler, offline-first feature: no
premium-gated `/custom-themes` endpoints to keep in sync with the client,
no admin moderation surface for theme labels, no image-store rows to
garbage-collect. Sharing (share code / `.json` export-import) is unchanged
— it was always a client-side encode/decode of the theme spec, not a
server feature.

**A failed read is not an empty list:** saving and deleting read the stored
list first and stop with the error when that fails. Only the screen that
lists them falls back to showing none.

**Consequence:** a custom theme doesn't follow the account to a second
device or a fresh install; each install builds and saves its own. This is
an accepted trade-off, not an oversight.

**How it works:** `branding.themes.build_theme_from_palette(seed_color,
mode, accents, theme_colors)` is the core builder — it feeds the seed
color into Flet/Material's own scheme derivation (`ft.Theme(
color_scheme_seed=seed_color, brightness=…)`) and overlays any explicit
`theme_colors` overrides on top, the same pipeline every non-Gruvbox
built-in theme already uses (Nord, Dracula, Monokai all just seed the
derivation instead of hand-building a full `ft.ColorScheme`). The 8
accent keys (`blue`, `yellow`, `gray`, … see `ACCENT_KEYS`) are the
app-specific status/stats colors, separate from Material's own scheme
roles — a custom theme can override both independently.

Two view files implement the UI: `views/profile/custom_themes_view.py`
(`/custom-themes`) is a scrollable list of saved themes with apply/share/
delete actions and an import dialog (AppBar action, not a permanent block),
plus a New Theme FAB; `views/profile/custom_theme_builder_view.py`
(`/custom-theme-builder`) is the builder, reached from the FAB or an
Edit action. The builder offers three input modes for the seed color: a
curated swatch from `GET /premium/palette` (same grid as
`appearance_colors_view`'s two tabs), a full-hue
rainbow strip sampled at fixed stops, and a direct hex field — all three
stay in sync with each other and with a live preview. A continuous hue
slider was tried first but rejected: dragging floods `page.update()` with
a full preview rebuild on every pixel and freezes the UI. Each of the 8
accent keys gets the same palette-swatches-plus-hex-field treatment so
every color in the theme (not just the seed) is user-controllable.

**Share-code format:** `_encode_share_code` in `custom_themes_view.py`
base64-urlsafe-encodes a compact JSON payload of `label/mode/seed_color/
accents/theme_colors`. This is purely a client-to-client transfer — any
recipient's instance decodes and saves it locally as a new theme, same as
the builder path. No server round trip, no user-identity binding. A `.json`
file export/import carries the same payload in a named file instead of a
pasteable string; both paths share the same decode + local-save logic.

**ID assignment:** themes saved to `CUSTOM_THEMES_LIST_KEY` get a
client-local `id` (newest first, mirroring the ordering that a server-side
`created_at DESC` list would have given). Since there's no shared namespace
across devices, two installs can generate the same numeric id for different
themes without conflict — the id is only used within one device's own list
(e.g. as the `custom_theme_edit_ctx` key the builder reads on entry).

### Locale completeness is enforced by tests, not review

`tests/test_translations.py` AST-scans every source file for `_("...")`
literals and fails when any locale table misses one, when the tables'
key sets diverge from each other, or when a translation drops/invents a
`{placeholder}` its English source has. Dynamic strings the scan can't see
(status labels/verbs resolved at runtime) are covered explicitly in
`tests/test_media_labels.py`. The server's error details are the other
dynamic case. `i18n/server_text.py` turns a detail into the user's words:
a detail listed in `i18n/server_details.py` is shown as `_(detail)`; a
technical one (a field name, the server's clock) in its plainer alias
(`SERVER_DETAIL_ALIASES`); one with a value in it (a count, a date, an
import's kind) through `SERVER_DETAIL_PATTERNS`, which fill the key's
`{fields}` from the match. A refused form field arrives as pydantic's list;
`api_client._validation_detail` keeps its first problem as
`<field>: <message>`, which a pattern names in the user's language (a short
password, an invalid e-mail), or which shows the message alone when the
app knows it. **Anything else shows the generic "The server returned an
error (HTTP n)" line and logs a warning, never the server's English**
(sweep of 2026-12-13: registration, invite-code and confirmation-code
refusals, premium styles and watch dates reached Galician screens in
English). `tests/test_server_details.py` checks every table, and when a
`renar-backend` checkout sits next to this repository it fails on any
literal detail the backend sends outside the admin panel (`detail=`
keywords and the positional detail of `_rejected` and `WatchDateError`)
that no list or pattern covers (add it, translate it, or name it in
`NOT_SHOWN` when the app never shows it). f-string details and
`str(exc)` details are not seen by the scan: check them by hand when the
backend adds one.

**Why:** with English-strings-as-keys, a missing translation degrades
silently to English — invisible in an English dev environment, glaring for
a Galician user. A guard test turns "update every locale table" from a
convention someone must remember into a suite failure.

### Dates are "05 Jan 2010", with the month translated like any other string

`media_labels.format_date` builds every human-readable date from the day,
the year and one of twelve month keys ("Jan" to "Dec") that are ordinary
entries in the translation tables.

**Why not `strftime("%b")`:** it follows the process locale, which is the
device's (or the web server's), never the language picked in the app, so
every language showed English months. Setting the process locale instead is
global, not per session: on the web build one process serves users in
different languages.

A server timestamp goes through `format_moment_day` / `format_moment`, on the
local clock: cutting the text at ten characters showed the UTC day, which near
midnight is the wrong one. On the web that is the web server's clock.

### Error messages on screen are plain sentences; the technical text is logged

A failed share image, upload or file read shows a translated sentence
("Could not create share image", "Upload failed", "Could not read that
file"). The exception, or Flet's own error string, goes to the log with
`exc_info`.

**Why:** those messages used to embed the exception's type name or text
(`"... ({error})"`), which is English-only and meaningless to a user, and
can leak paths. Server refusals are different: `ApiError.detail` is written
for the user and is still shown as is.

### Language names are never translated

The `LANGUAGES` dict maps each code to its own native name ("Português",
not "Portuguese" translated into the current UI language) — each language
names itself.

**Why:** a language picker showing translated names (e.g. "Portugués" while
the UI is in Spanish) is harder to scan than one where every entry is in
its own script/spelling, which is also the universal convention other apps
follow (a Spanish speaker looks for "Español", not a translation of it).

### The Rust app has two Portugueses, and the server knows one

The Rust app speaks "Português (Portugal)" (`pt`) and "Português (Brasil)" (`pt-BR`); the Flet app keeps only `pt`,
which is European. `Lang::tag` is what the device saves and a page is marked with; `Lang::server_code` is what goes to
the server, and Brazilian goes as `pt`. An account that comes back with `pt` changes nothing for a reader of either
(`ui/shared/src/spoken.rs`), and one that changes to `pt` elsewhere takes the Portuguese last picked on this device
(`renar.portuguese`). While nobody picked one here, `pt` becomes Brazilian on a device whose region is Brazil: the
region of the first Portuguese among its languages, else its first region. A new reader's app still starts in English.
The Brazilian texts are whole in `rust/scripts/brazilian.json`, not a list of differences.

**Why:** the texts mixed both, and read wrong to everybody. The live server accepts only `en`, `gl`, `pt`, `es` and
`eo`, so `pt` had to keep its meaning. European Portuguese addresses the reader in the third person without "você";
Brazilian says "você".

### The legal pages open in the app language when they're translated

`legal_url` (`views/profile/legal_view.py`) turns `https://renar.app/terms/`
into `https://renar.app/es/terms/` when the app language is in
`_TRANSLATED_LEGAL_LANGUAGES` (Spanish today); other languages open the
English pages. Profile → Legal and the sign-up checkbox both use it.

**Why:** most users are Spanish consumers, who are entitled to the terms in
Spanish; Galician, Portuguese and Esperanto pages don't exist, and a link to
a missing page would 404.

### Sign-up records Terms acceptance and the minimum age with one checkbox

Below the Turnstile check, one unticked box reads "I'm 14 or older and I
accept the Terms of Service and the Privacy Policy", both names links
(`views/auth/consent_field.py`). Register stays disabled and dimmed until
it's ticked, and `api.register` sends its value as `accepts_terms`.

**Why:** the Terms are accepted by ticking the box and set 14 as the minimum
age; the server refuses an account without it. The box is never saved in
the sign-up draft, so each sign-up is a fresh consent. The sentence is one
translation with `{terms}` and `{privacy}` placeholders, so each language
can put the links where its word order needs them.

## Shared UI components

### A button that can't be pressed is `disabled`, and never lacks its handler (`rust/crates/ui/shared/src/icon.rs`)

`IconButton` and `SmallButton` take `onclick: EventHandler` and `disabled: bool`, not `onclick: Option<EventHandler>`.
A button that never does anything is an `IdleIcon`.

**Why:** with Dioxus 0.7.10, a handler that comes to a component drawn without one is thrown away the next time the
component's parent is drawn. The press then uses what is gone, and the app ends. A handler that was
there from the start is replaced in its place and lasts. An `Option<EventHandler>` stays right only for a component whose
caller always gives one or never does.

### Session expiry is handled in one place (`views/ui.py: handle_401`)

Every view's loader funnels an `ApiError` through the shared
`handle_401(page, api, err)` — which logs out, redirects to `/login` and
returns `True` when the error was a 401 — before rendering its own error
state; `run_action` (the shared off-thread action runner) uses the same
helper for button-triggered calls.

**Why:** the logout-and-redirect dance was copy-pasted across a dozen
loaders, and per-view copies of session policy drift (one forgetting the
`api.logout()` would leave a dead token that keeps failing every request).
One helper makes "what happens when a token expires" a single decision.

### `SnackBar` colors are computed in Python and re-shown fresh on theme change, never mutated in place

Until 2026-08-01 the confirm-email nudge was a SnackBar: `views/ui.py`'s
`show_confirm_email_banner`/`refresh_confirm_email_banner_theme` (called from
`main.py` and `auth_views.py`'s `complete_login`) computed its `bgcolor`/text
colors via `branding/themes.py`'s `surface_colors()` — a plain Python function
returning literal hex — rather than passing `ft.Colors.PRIMARY_CONTAINER`-
style theme tokens. `apply_theme()` called `refresh_confirm_email_banner_theme()`
on every theme switch, which **popped the existing SnackBar and showed a brand
new one** (`page.pop_dialog()` + rebuild) instead of mutating the live
control's properties and calling `.update()`. Both functions were removed when
the nudge became `confirm_email_notice()` (see the entry after this one).

**Why not `ft.Colors.*` tokens:** they look like the obviously-correct
answer (resolved client-side from the page's `ColorScheme`, so they
_should_ be reactive for free) but `SnackBar` in this Flet/Flutter version
(0.85.3) doesn't reliably inherit this app's custom `ColorScheme` roles at
all — `PRIMARY_CONTAINER` silently rendered as Flutter's stock Material
baseline blue, on every theme, confirmed by testing a fresh, single
instance end-to-end. `surface_container_highest` (tried first) technically
did inherit correctly, but is only a few percent off the page's own
background — on a dark theme the banner was indistinguishable from empty
space. `primary_container`/`on_primary_container` (used now) gives real
contrast and is defined per-theme in `_gruvbox_dark_theme()` and friends;
themes without an explicit `ColorScheme` override (Nord, Dracula, Midnight,
...) fall back to a computed lighten/darken of the theme's own `bgcolor`.

**Why re-show instead of mutate-in-place:** mutating `banner.bgcolor`/
`banner.content.color`/`banner.action.text_color` and calling
`page.update(banner, banner.content, banner.action)` (each nested control
needs patching explicitly — a parent's `.update()` doesn't cascade to
already-mounted children) reports success with no exception and
`banner.open` stays `True`, but the client silently stops applying further
property changes to an already-shown `SnackBar` once it's been on screen
for a while — confirmed by waiting past the 8s `duration` before
switching theme in a controlled test: the mutate-and-update approach left
the banner frozen with its original colors indefinitely, while popping and
re-showing a fresh `SnackBar` control always renders correctly, since a
newly mounted widget has no stale client-side state to ignore.

**A red herring ruled out along the way:** `SnackBar`'s `duration` does
*not* flip `dialog.open = False` server-side on a timer — dismissal is
client-driven (`Page._wrap_dialog_on_dismiss` only removes the dialog from
`page._dialogs.controls` once Flutter reports the dismiss animation
finished), so gating the refresh on `banner.open` was never the actual
bug, even though it looked like a plausible one.

**If this resurfaces after a Flet upgrade:** re-check whether newer Flet
versions fixed `SnackBar`'s `ColorScheme` inheritance or in-place
`.update()` reactivity — the token-based approach and the mutate-in-place
approach are both simpler and worth retrying before assuming the
dismiss-and-recreate workaround is still needed.

**Same root cause hit the generic notifier too:** `views/ui.py`'s
`make_notifier` (the plain "A new code has been sent"-style toast used
across the app, distinct from the confirm-email nudge above) left
`bgcolor` unset entirely, which doesn't fall back to the page's theme at
all — it falls back to Flutter's own stock Material default, a pale
neutral that looked jarring against a dark theme. Fixed the same way:
`surface_colors()` for the background/text (`ft.Colors.ERROR`/`ON_ERROR`
for the `error=True` case), computed fresh on every call rather than
cached, so it's never stale — unlike the confirm-email banner, a
notifier's `SnackBar` is short-lived enough (default 4s) that the
mutate-in-place staleness problem above never has a chance to manifest,
so no re-show-on-theme-change plumbing was needed here.

### The confirm-email nudge is now an in-layout persistent widget, not a SnackBar

The preceding entry describes the workaround that kept the SnackBar nudge
working. That workaround is no longer needed because the nudge itself is no
longer a SnackBar. As of 2026-08-01, `views/ui.py`'s
`show_confirm_email_banner`/`refresh_confirm_email_banner_theme` are
replaced by `confirm_email_notice()`, a regular in-layout `ft.Container`
(built via the new shared `notice_card()` helper — see below) spliced onto
qualifying screens in `main.py`'s `build_view()` via `_EMAIL_NOTICE_ROUTES
= {"/home", *TAB_ROUTES}`. It shows while `views/auth/current_account.py`'s
account waits to be confirmed, so every qualifying screen can splice in the
same widget without each view needing its own copy of that check.

**Why a SnackBar was wrong for this:** Material's SnackBar is designed
for transient confirmations (file saved, link copied — things that auto-
hide after a few seconds are the whole point). This nudge needs to stay
visible for up to `_GRACE_DAYS` days; showing an 8-second SnackBar and
re-showing it on every route change just to keep it in front of the user
is friction in both directions. More concretely: a SnackBar is a floating
overlay, so it sits on top of whichever content happens to be at the
bottom of the current screen at max scroll — that content is already at
the maximum scroll offset, so there's no way to scroll past the banner to
reach it. An in-layout widget laid out below everything else just pushes
the rest of the screen's content up by its own height; nothing is ever
obscured or unreachable.

**Theme reactivity without rebuild:** the old SnackBar path needed
`refresh_confirm_email_banner_theme()` on every `apply_theme()` call
because `bgcolor` was a Python-computed hex value baked in at construction
time (see the preceding entry for why `ft.Colors.*` tokens didn't work on
SnackBar). `notice_card()` uses `ft.Colors.SURFACE_CONTAINER_HIGHEST` for
its background (a ColorScheme role, resolved client-side from the page's
live theme) and `ft.Colors.SECONDARY` for its accent bar and icon — both
are token references, not Python-computed hex, so the card repaints itself
correctly on a theme switch with no server-side push needed. `apply_theme()`
no longer calls any confirm-email refresh helper at all.

**Animate-out without rebuild:** dismissing the notice fades it out and
collapses its height in place by mutating the already-mounted `ft.Container`'s
`opacity`/`height`/`padding`/`margin` properties and calling
`card.update()` — the technique that doesn't work on SnackBar (see
preceding entry) works fine on ordinary page content, since plain controls
*are* wired to repaint from server-side property changes. A full
`reload_views()` rebuild would pop the notice out instantly with no
animation, since a freshly constructed replacement has no "before" state
to ease from.

**`notice_row()` and `notice_card()` as a shared component:** the icon-
badge-plus-left-bar visual language was invented inside
`confirm_email_view.py` for its own account-state and stale-code notices
(still there), then extracted into `views/ui.py` as `notice_row()`/
`notice_card()` so `confirm_email_notice()` and any future inline notices
share the same exact widget rather than each hand-rolling a slightly
different version of the same box. `confirm_email_view.py` was refactored
to import and use these helpers in the same pass.

**`upcoming_view.py`'s FAB moved inside its own Stack:** `View.floating_
action_button` is positioned by the Scaffold from the screen's overall
geometry (appbar/navigation bar) with no awareness of any extra content
`build_view()` may splice onto the bottom of the screen. The confirm-email
notice is that extra content — the Scaffold's FAB slot would float at a
fixed height regardless and land on top of the notice whenever it shows.
Moving the FAB into a `ft.Stack` inside the view body (bottom/right-
pinned via Positioned-style properties on `ft.FloatingActionButton`)
bounds it to the Stack's own bottom edge, which correctly sits above the
notice, so the FAB just follows along with no coordination needed.

### A sent confirmation code survives navigating away and an app restart

`confirm_email_view.py` is rebuilt from scratch on every navigation (it's
just a route like any other), so nothing in its own closures — the
expiry-watch generation counter, the resend-cooldown timer — survives
leaving the screen and coming back. Originally that meant clicking
"Resend code", navigating away (even just via the session-mode back
button, which round-trips through `complete_login`), and returning showed
the "code is stale, send a new one" state again even though the code sent
seconds earlier was still perfectly valid for another 15 minutes.

`views/auth/confirm_code.py` stamps `time.time()` (wall-clock, not
`time.monotonic()`: it has to stay meaningful across a process restart) and the
address, as the server stores it (no spaces around, small letters), whenever a
code goes out: creating the account, Resend, editing the address, or saving a new
one in Edit profile. `page._persisted_confirm_code`
holds it for the run and `SharedPreferences` (`renar.confirm_code_sent_at` /
`renar.confirm_code_email`) for the next one, which `main.py` reads at startup,
since `confirm_email_view` is built without being able to wait. Nothing else
keeps a copy: a second one, in the draft the screen is opened with, used to
outlive the code and the account it was about.

At mount the screen resumes the remaining window (and the resend cooldown, same
stamp) of a code stamped for its own address, and offers only "Send code"
without one. The stamp goes away once the code can't be entered anymore: used,
refused as used up, or voided by a change that ended. An expired one stays: it
still tells where the next code goes.

**Why not skip the SharedPreferences leg and just accept that a full app
restart re-shows the stale state:** the same-process fix alone still left
the exact repro from `views/auth/auth_views.py` in place for a relaunch
mid-flow — closing and reopening the app is completely normal within a
15-minute code TTL, and re-showing "send a new code" for a code that's
still good is the specific behavior this whole fix exists to remove.

**Why the resend cooldown reuses this same stamp** (see `_RESEND_COOLDOWN_SECONDS`
in `confirm_email_view.py`) rather than tracking its own: it's the same
question — "how long ago did a code last go out" — so a second timestamp
would just be this one, duplicated, with its own chance to drift out of
sync across the same navigate-away/app-restart cases above.

The screen names the address the code went to. For a change that is the new
one: since server 0.36.0 there is no code to the current address, see
[Changing the email](#changing-the-email-asks-for-the-password-and-then-one-code-rust-app). A blocked login with a username doesn't know the
address, so its code is stamped under the username. Typed as an e-mail, that
address is also the credential: it follows "Wrong email? Edit", and once a change
is complete the login that follows may be refused, so the login screen then asks
for the new one. The stamp goes when the server answers that no change is
waiting.

### The account waiting to be confirmed is kept in one place

`views/auth/current_account.py` holds the signed-in account as the server last
answered it (login, start, `check_remote_settings`, Profile, and every save in
Edit profile). The reminder on the main screens, Edit profile's notice and the
draft of `/confirm-email` are all read from it when shown or tapped. Each used
to keep the account of the moment it was set up, so replacing or cancelling a
change left the others on the old address.

- Each question to `/auth/me` is numbered when asked. Its answer is dropped only
  if a save, a sign-in or sign-out, or the answer to a later question came
  meanwhile.
- Signing in over a leftover token ends what was asked with it, as a sign-out
  does.
- A save doesn't answer `grace_days_remaining`: the last ones known stay. On a
  server that keeps the change to itself they are asked for: it starts counting
  for a confirmed account too.
- Every sign-out goes through `end_session`, which forgets the account and the
  draft. The code stamp stays: it is only read for its own address.
- The code screen uses the session only when opened from one. Registering and a
  blocked login use the credentials even if a saved token is there (kept when
  the server was unreachable at start): it may be another account's.
- The deadline shows whenever the server counts days, change waiting or not:
  only an account that confirmed an address before has none.
- A server that doesn't answer `pending_email` only answers the old address. The
  change is then remembered here until the account is confirmed again or its
  address is the new one, and can't be cancelled. It is kept per account id, so
  it survives signing out and in, but not closing the app.

### A 403/429 on session restore doesn't clear the saved token

`main.py`'s startup check restores a saved session by calling the API with
the stored token. A 401 means the token itself is invalid, so it's cleared
(`secure_storage.remove(TOKEN_KEY)`). A 403 (banned/blocked) or 429
(rate-limited) means the *request* was refused, not the token — clearing it
would force a full re-login for a problem that has nothing to do with
credentials. Both surface a notification instead and leave the token in
place so the next attempt (after the block/limit clears) succeeds without
the user having to log in again. `login_view` shows the same two messages
for the equivalent responses to a fresh login attempt.

### The alternates picker highlights the current pick via TMDB URL, not the re-hosted one

`open_alternate_image_picker` (`views/ui.py`) takes a `current_url` and
marks whichever grid tile matches it. The comparison is by TMDB filename
(`_same_tmdb_image`), not full-URL equality, because the same underlying
image is fetched at different size buckets in different contexts (e.g. a
default episode still is `w300`, the picker's own alternates are
`original`) — and because the app's own `custom_poster_url`/
`custom_backdrop_url` point at the backend's re-hosted, content-addressed
`/images/<hash>`, which has no relationship to a TMDB CDN URL at all.
Matching those requires the backend to separately record which TMDB URL a
custom image was picked from (`Image.source_url`, renar-backend) and hand
it back out; see renar-backend's design-decisions.md for that side.

**Why:** without a stable, comparable identity, "this is your current
pick" either can't be shown or ends up brittle against server-side size
changes. Filename comparison against the recorded source URL is the
narrowest thing that's actually stable across those two directions of
churn.

### Show production status is a fact, not a chip system

The title page renders TMDB's production status (mapped in
`media_labels.show_status_label`: "Returning Series" → "Airing", "Ended",
"Canceled", the pre-air statuses collapsed into "In production") as one
more entry in the facts line, with the final air year appended for
finished shows ("Ended (2013)"). Unknown TMDB values fall through
untranslated rather than being hidden. The backend also exposes
`show_status` on library entries, so the label survives TMDB outages.

**Why:** users deciding whether to start a show mostly want one bit —
is it over? A plain localized fact answers that without inventing a new
badge/chip visual language for a rarely-changing property.

### Cast/crew and guest-star rows share one component

`views/people_row.py` is used by both the title page's cast/crew section
and the episode page's guest-star section, rather than each view
implementing its own horizontally scrolling person-card layout.

**Why:** the layout (photo + name + role, horizontal scroll) is identical
in both places; keeping one implementation means a layout tweak or bug fix
only needs to happen once.

### Comment threads and rating dialogs are shared across title and episode pages

`views/comments_widget.py` and `views/rating_dialog.py` are parameterized by
a scope (media type + tmdb id/title, optionally season/episode) rather than
each page owning its own comment-list or rating-slider implementation.

**Why:** same reasoning as the people row — title-level and episode-level
comments/ratings are the same UI and interaction pattern with a different
scope, not two different features.

### Rating scale is 1-100 (integer), not 1-10

All user ratings (personal grades for shows, episodes) and community averages
use a 1-100 integer scale. TMDB's `vote_average` is rescaled ×10 by the
backend so it arrives at the same 0–100 range. The old 1-10 scale required
half-step precision to express a "7.5", which is awkward on a slider; 1-100
allows finer-grained expression while keeping values as whole integers.

**Why:** finer granularity, integer-clean values, consistent range across all
rating sources (Renar community, TMDB) so a single widget and display format
covers all of them.

### Rating input uses a draggable semicircle gauge, not a linear slider

`views/title/rating_dialog.py` renders a 180° arc drawn with `flet.canvas`
(background track + coloured progress arc + draggable handle dot). The value
number sits low in the bowl of the arc; a small "Your rating" caption appears
just below. Dragging the handle updates the value continuously; tapping
anywhere on the gauge snaps to that angle.

**Why:** a semicircle gauge encodes both value and direction spatially — you
can see at a glance whether a 70 is "above centre" — and it avoids the visual
weight of a full-width horizontal slider inside a dialog. The arc matches the
same shape used in the read-only badges, creating a coherent rating motif.

### The gauge's number doubles as the text input; no separate boxed field

`views/title/rating_widget.py`'s `build_rating_gauge()` renders the big
number in the bowl as a borderless `ft.TextField` styled to look like plain
bold text, not a static `ft.Text`. Drag, tap, and typing a number directly
all funnel through the same internal `_update()` path, so whichever input
method was used last is always what's reflected. The dialog itself no longer
carries a second, separately-boxed numeric field below the gauge.

**Why:** having the indicator and the input be two different controls (arc
gauge above, boxed `TextField` below) was redundant and visually
disconnected — editing meant looking at one control while the number you
were changing lived in another. Making the displayed number itself the
input removes that gap.

### Ratings can be removed from the rating dialog, not just changed

`open_rating_dialog()`'s action row includes a "Remove rating" trash-icon
button, shown only when a rating already exists (`current is not None`);
clicking it calls `on_save(None)` and closes the dialog. Both the
title-level (`PATCH /media/{id}` with `rating: null`) and episode-level
(`PUT /media/{id}/episodes/{season}/{episode}` with `rating: null`) update
paths already accepted `rating: None` as "clear" server-side (Pydantic's
`exclude_unset=True` distinguishes an explicit `null` in the payload from
the field being absent) — this was purely a missing frontend affordance.

**Why:** rating something is a judgment call a user can change their mind
about entirely, not just adjust; before this there was no way to undo a
rating short of overwriting it with a different number.

### Earned badges: one tile per badge, and a card that waits for its moment

The rules are renar-backend's; in the Rust app all of it is in `rust/crates/ui/stats/src/badges/`.

- **The shelf shows the best tier once**, and the badge screen lists the day of every tier. A tile per tier would show
  the same drawing three times. Streak milestones are a tile each: they are different feats, not levels of one.
- **A badge is a hexagon with a picture in it** (chosen by the owner on 2026-12-27 over a round medal and a card): the
  poster of the series it was earned with, or a drawing when it isn't about one. The rim is the colour of the level, and the
  small sign says which badge it is. The first drawings were the same for every series, so a shelf of sixty said nothing.
- **The badge of a year is made of the posters of what was watched most in it**, so each person's is their own. The
  server names the titles (`most_watched`). It needs all 12 months.
- **Wrapped is not a badge** (the owner, 2026-12-27): it comes with 10 months of the year and opens from Stats, so one missed
  month costs the badge and not the year in numbers. The badge opens it too, since 12 months include the 10.
- **The profile shows the best five, and the Badges screen has them all**: the last year on top, a row for each kind, and
  filters by kind and by level, which are remembered. Sixty tiles in the profile pushed the rest of it out of sight. A
  filter that would show nothing, as on somebody else's profile, lets go of what doesn't fit.
- **The shelf loads by itself** (`BadgeShelf`), so a failure leaves a retry inside it and the profile stays.
- **The app never decides who sees a shelf or which badge has a card.** A 404 or 410 hides the shelf, and
  `GET /badges/unseen` lists the cards.
- **Reasons are built from the server's facts** (`code`, `count`, `title`) in the reader's language. A badge newer than
  the app shows its code in words and a medal.
- **A card opens on the next signed-in screen**, never over sign-in or the welcome tour, once per badge and session
  (`badge_queue.py`). If marking it seen fails, the next start shows it again.
- **The screen under a card is kept, not rebuilt**, so nothing being typed is lost. Leaving a card with Back counts as
  closing it. The card's address without a badge (the browser's Back) shows the screen before it.
- **Eleven levels, and the last one is secret** (the owner, 2026-12-29): Unranked, Wood, Iron, Bronze, Silver, Gold, Platinum,
  Emerald, Ruby, Diamond and Eclipse (`badges/level.rs`). Nothing on screen names Eclipse until one is there to look at: the
  filter lists only levels somebody has, and a badge up close names its own level and never a higher one. The user guide
  and the changelog leave it out too.
- **"Complete" goes with any level**, because a short show stops at a low one: five episodes make Bronze the top, and whoever
  has them all has "Bronze complete". Only the server knows (`is_complete`, `top_tier`). The app says it of the best
  level alone, since a lower one can't be complete once it was passed. Each level has a text of its own for it, because
  the word agrees with the level's gender.
- **The level is always written**, under a tile and on the profile too: eleven rims can't be told apart by colour alone.
- **The streak has levels too** (the owner, 2026-12-29): the server says which (`rank`), since its tier is the days. The rim
  and the sign are the level's; the flame and the number stay, so it is still known at a glance. It used to have an ember
  rim of its own.
- **The counts and the days of a Binge come with each badge.** Only the streak's milestones are repeated here (`streak/road.rs`), for
  the card to draw the way ahead; they change together with the server's. The card ends at 1095 days, and names no next badge after
  them, until somebody has the last level: from then on it shows every full year.
- **A profile shows one streak and one year.** Every milestone of the streak is a badge of its own, and with eleven of them
  the few on a profile would be the same flame five times.
- **The drawings and the levels are the same in every theme**, as the posters beside them are. A drawing has no words: they
  would be in one language.

### Rating badges are source-keyed and extensible

`views/title/rating_widget.py` exports `rating_badges_row(page, badges)` where
`badges` is a list of `(source_key, value)` pairs. The current keys are
`"overall"` (average of all sources), `"renar"` (community average), and
`"tmdb"` (TMDB vote_average ×10). Adding a fourth source (Trakt, IMDb, etc.)
is a one-line addition to the `badge_pairs` list in `title_view.py`.

**Why:** hardcoding "left=Renar, right=TMDB" would require a layout change
every time a source is added; the list approach lets any view compose whatever
sources it has data for in a consistent order (Overall → Renar → TMDB → …).

### Personal rating lives on the rating-dialog button, not in the badge row

The arc button (in `grade_btn` / `rate_btn`) is the entry point for the
user's own rating. The community/source badges row (`scores_row`) deliberately
never shows the user's personal rating — only aggregate or third-party scores.

**Why:** mixing "your grade" with "what everyone else thinks" in the same row
creates ambiguity about whose opinion you're reading. Separating them makes
the distinction obvious at a glance: arc button = personal, badge row =
community/external.

### Explore draws a title as one card, with Renar's grade or else the catalog's

`views/home/explore_card.py` draws each result as one rounded card: the 2:3
poster, the name on up to two lines, and a foot with the year (a book's author
above it), the grade as a `compact_rating_chip()` and the add button.

- **One surface.** The + used to float between two rows of posters and looked
  like part of neither. On the poster it covered the art (tried 2026-12-20 and
  refused by the owner).
- **The year is not in the name.** It was the first thing the ellipsis took.
- **Two lines are always reserved for the name**, by two invisible ones behind
  it, so the posters and feet of a row stay level at any text size.
- **The grade is Renar's community average, else the catalog's.** Renar's comes
  in bulk (`POST /media/ratings/batch`, one request per kind); the catalog's
  `vote_average` comes with the results. A title nobody graded has no chip.
  The arc gauge of the title page is too big for a grid of 20 to 40 cards.

### Rewatch history is a per-event list, undoable one at a time — not a single counter

`views/title/rewatch_widget.py`'s `open_rewatch_history_dialog()` lists every
individual rewatch (`GET /media/{id}/rewatch-events`, newest first) with its
own delete button, backed by `DELETE /media/{id}/rewatch-events/{event_id}`.
It's reached by long-pressing the rewatch icon (`rewatch_icon_button`, a
canvas-drawn tally-mark glyph — two struck-through verticals — replacing the
old plain "replay" icon); a plain tap still does the fast path of logging
one more rewatch or undoing the latest, matching the same tap-vs-long-press
split the watched checkmark already uses for its own rewatch shortcut.

**Why:** the tally only ever tracked a count, so undoing meant always
removing the *latest* rewatch — there was no way to correct a specific one
(logged by mistake, wrong show) without also undoing every rewatch after
it. A per-event list with per-event delete fixes that directly; long-press
was chosen over a second button so it doesn't add a fourth toolbar icon
next to status/grade/rewatch for something that's rarely needed.

### Per-rewatch rating history reuses the same long-press split, on the rating arc instead of the rewatch icon

`views/title/rating_history_dialog.py`'s dialog is reached the same way
`open_rewatch_history_dialog` is — long-press the rating arc
(`rating_icon_button`'s new `on_long_press`) while a plain tap still opens
the fast-path single-value rate dialog. It lists every `WatchEvent` for the
item/episode (`GET .../rewatch-events`, which now also returns
`rating`/`is_initial`), each independently editable via the new `PATCH
.../rewatch-events/{id}`, and deliberately excludes the first watch-through
(`is_initial`) from the list — it isn't a rewatch, and showing it here would
let its own delete button (borrowed visual language from the rewatch list)
erase the record of the very first watch instead of just a correction.

**Why the same interaction pattern:** the rewatch dialog already established
tap-for-fast-path/long-press-for-history as this page's convention for a
toolbar icon with both a common single action and a rarer "manage the full
history" one — reusing it for ratings keeps the two symmetric instead of
inventing a second gesture for the same shape of problem.

### Holding a button down has two keys (Rust app)

Shift+Enter and the context-menu key do what a long press does (`ui/watch/src/hold.rs`), and `aria-keyshortcuts` names
them. They are read from `keydown`: the `contextmenu` event also comes from Android's own long press, and would run it
twice.

### A button in a list says what it acts on (Rust app)

Its name for a screen reader is the action, a colon and the thing: "Delete: Quiet ones" (`said_of` in
`ui/shared/src/words.rs`; `of` on `IconButton`, `SmallButton` and `HoldButton`). The action comes first, so it can still be
called by what it shows, and no language needs a sentence of its own for each pair. What the mouse is shown (`title`) stays
the action alone. A switch keeps its name and says whether it is on with `aria-pressed`.

### A finger gets 44 pixels, and the drawing stays as small as it was (Rust app)

A small button has an `::after` that is larger than it is. Two of them never share a place: where neighbours stand closer
than 44 pixels (the circles of colours, the arrows of a list, the date and the place of a watch), the room between them
grows, only for a finger (`@media (pointer: coarse)`). `Reader.fits_a_finger` in the window tests presses around each of them.

### What a reader wrote runs the way its language does (Rust app)

`dir: "auto"` stands on the element that holds the text alone, never on a row with other things in it, which would turn
round; a name inside a sentence is a `bdi`. Text in a button stays on the left, beside its picture. `ui/shared/tests/styles.rs`
fails when a text field or an element that draws a title, a name or a reader's text has neither.

### The keyboard's place in a dialog is kept by the page (Rust app)

`ui/shared/src/dialog/focus.js` watches the page for dialogs that come and go. Telling it from each dialog would race:
scripts and drawing reach the page by different ways. The focus goes to the dialog itself, not to its first field, which
would open a phone's keyboard; a field that asks for it still gets it.

A dialog belongs to the screen it is drawn on (`Within`, `ui/shared/src/dialog.rs`). Under another screen it stays as it
was left but owns nothing: Tab, Escape and Back are the open screen's. **Why not close it, or hold what covers it:** a
link pressed in another app and new recovery codes have to open at once, and what was typed must not be lost. Only a
badge's card waits for the dialog to be closed, since it is in no hurry. What is drawn over every screen, as the share
sheet is, always counts.

### What is saved of the account goes in turns (Rust app)

Every save of the account answers the whole account, so two answers that crossed undid one of them on screen, and two
quick picks could reach the server in the wrong order. `ui/auth/src/saved.rs` (`save`) sends them one after the other,
to the end when the screen is left, and tells a failure nobody waits for any more. One that waited while somebody else
signed in is dropped. A slow picture therefore holds back a setting changed after it, though a switch shows it at once.
The account's language isn't taken over from any answer while one picked here is on its way.

A theme of the app is put on once the account has it. If the reader puts on a custom one before that, the custom one
stays, as the newer choice, and "Switch back" returns to the theme that the account now has.

### New recovery codes belong to the app, not to Security (Rust app)

Making them ends the old ones, and the server never shows them again. `ui/auth/src/fresh.rs` keeps them
in memory until "I saved them", for the account they are of, and Security opens again if it was left before they came.

### An authenticator nobody saw the codes of ends the sign-in (Rust app)

An account that must have one gets its session with the answer that brings its first recovery codes. If the reader has
gone back, or closes the window, before "I saved them", the app signs out (`end_half_session` in `ui/auth/src/account.rs`).
**Why not keep the codes for the next start:** `Fresh` only holds them in memory. Showing them at the next start would
mean writing them down, and they open the account without its authenticator. The authenticator stays on: the reader signs
in with its code and makes new recovery codes in Security.

### What isn't sent yet is on one register (Rust app)

`ui/shared/src/unsent.rs` knows the work that waits for its turn or reads before it writes (`hold`), and the taps and
fields that send later (`use_unsent`). Closing the window, installing an update and signing out ask it to send
everything, and wait for it: up to 30 s before an update, which says so, and 4 s before the other two. Two
rounds and no more, as a save that keeps failing would never end. A session the server ended is not waited for, since it
takes nothing any more. What sending changes on this device is written after it (`send_and_save` in
`app/renar/src/window.rs`): a sign-in that ends there leaves a session to delete.

### One order for the writes of an entry (Rust app)

Marks, grades, pages and status of one entry go one after the other, whichever screen they come from (`write_entry` in
`ui/shared/src/entries.rs`), so the last one asked for is the one that stays. An answer without the whole entry has it
read again, once for several in a row. So has one that failed, unless the entry or the session is gone: marking the next
episode takes two or three requests, and the first may have been done. Entries don't wait for each other.

A read of an entry can be older than a write and answer after it, and would undo it on screen. `newest` notes the moment
of the question (`AsOf`) and whether the answer still holds: nothing was written to that entry since, from any screen, nor
is on its way. If it doesn't, it waits for the write and asks again.
**Why no limit of rounds:** each one takes another write of the reader's, so it ends when they stop. **Why it asks by
itself, and doesn't leave it to the write:** one that fails because the entry is gone tells no screen, and the read after a
write can fail too. The ratings do the same.

### An import belongs to the app, not to its screen (Rust app)

The file goes on being sent, and the server being asked, when the screen is left. How it ended is said wherever the
reader is, and its numbers wait on the Import screen until it was opened once. The device remembers that an import was
sent (`renar.import_untold.<account>`), so one that ended while the app was closed is told too, for as long as the server
remembers it (10 minutes).

The download of an export (`ui/data/src/export/download.rs`) belongs to the app too. It is kept by the number of the
session, not the account's: somebody who signs out and in again starts anew, and what the old session was fetching is
neither saved nor told.

### Grades that couldn't be loaded keep their place in the share sheet (Rust app)

When one source's grades fail, the grid of the others can still be sent. The one that failed says "Could not load episode
grades" where the picture goes, with "Try again". **Why it doesn't change to another source by itself:** the reader would
take one source's grades for another's, as in the grid. Only when nothing at all came is the picture the poster again.

### A list is loaded again as far as the reader has come (Rust app)

After a change that says nothing of what changed (`Change::Everything`), the Library, the diary, the notifications and
the other lists by the page load what is above the end of the screen and a page more, not all that was ever opened. What
is below comes again by scrolling. The Library does it only while it is open, else on return, and a premium reader's in
pages of 240 whatever their page size. A newer load cancels the one before. The diary, the notifications and the blocked
people ask only for the first page when they are opened again and nothing changed here.

A next page asked for during a load waits until the load ends, and one on its way when a load begins is asked for again
after it. **Why not let both run:** the load may bring fewer rows than there were, and the page would follow a gap.
Changing the rows here (a notification read or deleted) ends a load that began before the change, and begins it again.
When a title leaves the Library while the next page is on its way, that page alone is asked for again, from one place
earlier: the server's places have moved, and the page would skip a title.

### A half-typed comment outlives a rebuilt screen

A change made on another device, or another reader's comment, builds the whole title screen again, and that used to
empty the comment box and close the open replies. `views/title/comment_drafts.py` keeps what was being written (the
box, the replies and the open threads) on the page object, and the new screen takes it up. Only the last discussion is
kept, in memory, and it is forgotten at sign-out: a draft is for surviving a rebuild, not a store of unsent comments.
After a comment is posted, only the text that was sent is cleared, so words typed meanwhile stay.

In the Rust app a review and a custom theme are kept in the same way when their dialog or screen is closed without saving
(`ui/shared/src/half_done.rs`), by account and title or theme, until they are saved, put back as they were, or the reader
signs out.

### Comment replies render recursively inside the parent tile

`comment_tile` calls itself for each entry in a comment's `replies` list
(the server returns threads pre-nested), so a reply subtree lives inside
its parent's container instead of being a flat list with indent math. The
reply input is inline — tapping Reply toggles a text field under that
comment — and reporting is a flag toggle (filled once you've reported it;
tapping again retracts the report; your own comments show Delete instead).

**Why:** recursion mirrors the data shape the API already returns, and
nesting inside the parent container gives visual threading for free at any
depth. Inline reply fields follow the app-wide no-dialogs preference; the
one-tap report needs no reason picker because the server only records the
signal (see backend design-decisions on reports).

### Premium flair renders from server-derived fields, never client logic

`branding.py` owns the three premium visuals — `avatar()` draws the ring
when `ring_color` is present, `badge_icon()`/`username_controls()` render
the single badge (verified or premium) and the name color — and every view
(comments, profiles, social lists, feed) just passes the payload dict
through. Whether flair *should* show is decided server-side: public
payloads arrive with colors/badge already blanked when the author's
premium lapsed. The one exception is `/auth/me`, which returns stored
colors even while lapsed so the style picker can show the saved choice;
`display_user()` blanks those for the owner's own header so they see what
everyone else sees.

**Why:** if each view re-derived "is this user premium enough to show
color X", a missed check would leak paid styling to free accounts (or hide
paid styling someone paid for). One server rule + dumb rendering keeps
every surface consistent by construction.

### Badges are custom SVG artwork, embedded base64, same on every theme

The premium crown (`assets/badge_premium.svg`) and verified seal
(`assets/badge_verified.svg`) are hand-drawn SVGs — gold gradient crown
with a gem, blue gradient scalloped seal with a white check — embedded
base64 at import time like the logo and rendered through `ft.Image`.
`branding.badge_icon()` picks the one badge for a username;
`branding.premium_icon()` is the standalone crown for menus/buttons that
point at the premium page (profile tile, poster-picker dialog, premium
page status). If an asset file is missing, a plain-color Material font
icon takes its place (and a warning is logged).

**Why:** font icons are single-color; gradients and multi-color detail
(the gem, the white check) need real artwork, and a distinctive badge is
the visible thing premium buys. Base64 embedding keeps them immune to
asset-serving differences across desktop/web/APK, matching the logo. The
colors stay fixed across themes because badges are brand marks, like every
other platform's.

### Premium gates in the UI are visible but locked, with one enforced gate

The premium page shows free users everything — palette swatches and the
verification button dimmed (`opacity 0.4`) and non-interactive — plus a
line explaining how to get premium; the poster-change button on the title
page opens an explanation dialog with a shortcut to the premium page
instead. The backend's `require_premium` (403) is the actual enforcement;
the UI states just mirror it.

**Why:** hiding premium features entirely would make them undiscoverable
(nobody upgrades for features they never see), while enabled-looking
controls that fail on tap feel broken. Dimmed-but-visible is the standard
upsell pattern, and treating the server as the only real gate means a
modified client still can't write premium state.

### Home progress style is its own page; status colors and the countdown pill color share a tabbed one

`home_progress_style_view.py` (`/home-progress-style`) is a standalone
Profile → Appearance entry: the rings/capsule/chips style picker plus its
own season/series color pickers. It's a style *choice* with two colors
attached to it, not a color picker alone, so it doesn't get folded into the
color-only pickers below it.

`views/profile/appearance_colors_view.py` (`/appearance-colors`) is a
separate entry covering the two picker-only screens: per-status Library
colors and the Upcoming screen's countdown-pill colors, as an `ft.Tabs` page
("Status colors" / "Pill colors") sharing one `load()` (one `/auth/me` + one
`/premium/palette` fetch feeds both tabs' content at once).
`views/ui.py::countdown_pill()` renders the actual badge, shared between the
live Upcoming row and this page's preview swatch so they can't drift apart.

**Why:** status colors and the countdown pill are both swatch-picker
screens with no other controls attached — bundling those two under tabs
keeps them discoverable without either needing its own destination. Home
progress style is different in kind (a style choice, previewed live, that
happens to carry two of its own colors), so folding it into the same tabs
buried the actual style picker behind a "Progress style" tab a user had to
already know to click, and made the tab bar mix a style-selector screen
with plain color-swatch screens.

### Countdown pill: every tier is independently color-customizable

The Upcoming countdown pill originally had one premium override
(`upcoming_countdown_color`) applied uniformly to the two "urgent" tiers
(today/tomorrow, this week); further-out and past tiers were permanently
the theme's neutral color. This is now `users.countdown_colors`, a JSONB
map keyed by `COUNTDOWN_TIERS` (`models.py`, backend): `"urgent"`
(today/tomorrow), `"soon"` (this week), `"later"` (weeks/months out), and
`"past"` — same shape and same per-key-patch/merge semantics as
`status_colors`. `upcoming_view._countdown()` resolves a tier from `days`
and looks up `colors.get(tier)` before falling back to the same
`PRIMARY`/`SECONDARY`/`ON_SURFACE_VARIANT` defaults as before.
`appearance_colors_view.py`'s "Pill colors" tab shows four independent
pickers, one per tier, each PATCHing `countdown_colors={tier: color}`.

**Why:** de-emphasizing far-future/past dates with a fixed neutral color was
a reasonable default, but it's still just a default — there's no reason a
premium user who wants a distinct "past" or "later" color shouldn't have
one, and the per-tier JSONB shape is exactly how `status_colors` already
solves "several independently-customizable slots" elsewhere in this file.

### Premium color fields validate hex format, not palette membership

Every premium color field on the backend (`ring_color`, `name_color`,
`home_season_color`, `home_series_color`, `status_colors`,
`countdown_colors`) used to require the submitted hex to be one of the
fixed `premium.PALETTE` entries (`schemas.PremiumStyleUpdate._in_palette`).
That's now a plain `^#[0-9a-fA-F]{6}$` format check — any well-formed hex is
accepted. `GET /premium/palette` is unchanged and still returns the same
curated list, but it's now purely a suggested-swatch list for the pickers,
not an enforced allowlist. Every premium color picker in the frontend
(status colors, pill colors, home progress colors, custom theme builder)
keeps its palette swatch-circles but now also has a typed hex field
(`views/ui.py::hex_color_field`/`color_picker_with_hex`) next to them.

**Why:** requested directly — users want to type an exact hex, not hunt for
the closest curated swatch. Server-side validation has to relax to match:
an allowlist that only the frontend's swatches satisfy would 422 every hex
a user typed that wasn't already in the palette.

### Shared swatch+hex color-picker component in `views/ui.py`

`color_swatch`, `color_swatch_row`, `hex_color_field`, and
`color_picker_with_hex` in `views/ui.py` are the one implementation of
"palette swatches + typed hex field, clearable" used by every premium color
screen: `appearance_colors_view.py` (status colors, pill colors),
`home_progress_style_view.py` (season/series colors), and
`custom_theme_builder_view.py` (seed color, rainbow strip, 8 accents, 4
theme-color roles). Each of those three files used to carry its own
near-identical `swatch()`/hex-`TextField` implementation.

**Why:** three copies of the same swatch-circle-plus-hex-validation logic
had already started drifting (only `custom_theme_builder_view.py` had a hex
field before this change) — a hard DRY rule in this codebase means that
duplication gets collapsed into one component instead of copied a fourth
time for the countdown-pill tiers.

### Home progress style picker previews with the real card renderer, one style at a time

`home_view.py` exposes `render_hero_card()` and `render_continuing_row()`
as module-level functions (not `home_view()` closures) — the exact Stack/Row
layout Home's real featured card and "also in progress" row use (corner
poster, CONTINUE badge, favorite heart, title/meta, progress indicator,
watch button), parameterized instead of closed over a live `item` dict and
real click handlers. `home_view()`'s own `hero_card`/`continuing_row` are now
thin wrappers that call these with real data; `home_progress_style_view.py`
calls the same two functions with example data ("Breaking Bad" / "Better
Call Saul") and no click handlers (a `None` handler renders identically to a
wired one in Flet — no dimming — so the preview looks exactly like the live
card, just inert). A hand-maintained mockup here could only ever
approximate the real layout and would silently drift every time the real
card changed; sharing the renderer makes that impossible.

The picker itself shows one full-size preview at a time, not all three
styles stacked: a 3-way icon+label selector (`style_chip()`) switches
`preview_style` — local dict state, no request — and `render_hero_card`/
`render_continuing_row` are called with whatever it currently holds, so
tapping between rings/capsule/chips to compare them is instant and free,
including a locked (Premium-only) style: previewing never requires owning
it, only writing the account does.

Browsing (tap the chip) and committing (tap the small radio dot in its
top-right corner) are two different targets on purpose: `select_style()`
behind the chip body only ever touches `preview_style`; `mark_default()`
behind the radio is the one path that calls
`update_profile(ProfileUpdate(home_progress_style=…))`, and only fires at all if the
tapped style isn't already the account default. A locked chip's radio shows
the Premium badge instead and navigates to `/premium` on tap, leaving the
chip body free for previewing that style anyway. The icon+label block and
the radio badge are both `Stack` children positioned independently (Flet
positions any `Stack` child via `top`/`right`, not just `Container`s) —
padding lives on the icon+label's own wrapping `Container` rather than the
outer chip, so it stays centered on the whole button regardless of where
the radio sits, and the radio can sit close to the chip's actual corner
instead of being pushed inward by that padding too.

`sync_and_refill()` is what every writing action on this page (style,
season color, series color) goes through instead of the
`api.cache_invalidate("home") → load()` pattern used elsewhere in the app:
`update_profile()`/`update_premium_style()` already return the full updated
user in their PATCH response, and the palette these edits pick colors from
never changes as a side effect of picking one — so re-rendering straight
from that response (`fill(result["user"], palette)`) skips the follow-up
`GET /auth/me` + `GET /premium/palette` the `load()` pattern would otherwise
cost on every single change.

**Why:** three consecutive full-size hero+row previews (each hero card
alone is Home's real `_HERO_HEIGHT`, ~200px) pushed the color pickers off
screen and made comparing styles mean scrolling up and down between them.
A compact selector that's always fully visible plus one live preview at
real size fixes both: every style is reachable without scrolling past the
others, and the preview never misrepresents real size since it *is* the
real size.

Two earlier versions of the click behavior were tried and both had a real
problem: applying on every tap meant browsing all three styles to compare
them fired one PATCH per tap; debouncing that into a single delayed PATCH
fixed the request count but meant *any* tap — including one made purely to
look — could eventually write to the account with no visible boundary for
when. Splitting "preview" (the chip) from "commit" (the radio) removes that
ambiguity entirely: nothing is ever written just from looking around,
there's no timer to reason about, and it's still one tap to actually set a
style — just a different, deliberately distinct one from the tap that only
previews.

### Image position picker computes a crop region; the server crops

`image_meta.py` reads only the header bytes of a PNG, JPEG, or WebP to
extract the dimensions it is shown at. `views/image_position_dialog.py` uses
them to let the user drag an oversized image inside a fixed-aspect frame and
computes the visible fractional region (0–1 offsets, sent to the backend
alongside the image bytes). The backend crops with Pillow.

**Why no client-side crop:** the server has to decode, check and re-encode
every upload anyway, so the crop happens once, there.

**Photos stored turned:** phones store a portrait photo as landscape pixels
plus an EXIF orientation. Flutter shows it turned and a server without
`exif_transpose` crops it as stored, so the picked region landed elsewhere.
Such a photo (`jpeg_orientation` other than 1) is turned upright with Pillow
before the dialog opens, on a worker thread because that decodes it, and
those bytes are what is uploaded: they frame the same on every server version.
Every other image is uploaded untouched.

## Stats

### Stats split into an overview + dedicated detail pages, backed by `stats_shared.py`

`views/stats_view.py` is the overview (totals, rank badge, quick-look cards
with "see all" links). The full data lives in five detail pages:
`stats_activity_view.py` (recent activity, streaks, weekday breakdown),
`stats_genres_view.py`, `stats_ratings_view.py`, `stats_shows_view.py`, and
`ranking_view.py` (leaderboard). All six share `views/stats_shared.py`
for the `/stats` fetch wrapper (`load_stats`), a `stat_card` tile factory,
`format_watch_time`, and the "see all" nav-link row builder (`nav_link_row`).

**Why split:** the old single stats view fetched and rendered everything at
once, which meant the page was either a long scroll or the data had to be
aggressively truncated. Making each slice a separate navigable screen
lets every view show its full dataset without overwhelming the summary.
The shared module avoids copy-pasting the same fetch-and-cache pattern and
card layout across five separate files.

### The streak is the badge's, shown as the way to the next badge (Rust app, decided 2026-12-27)

Activity had the streak and the longest one as two boxes among others. The owner saw no value in two bare numbers and
chose, from drawings, a card about the next badge with the history as a calendar.

- **One streak in the whole app: the one the badges are given for.** The server has two. The statistics' one counts
  every dated watch, imports and typed dates too; the badge's counts only days with something marked as it was
  watched. A sentence about the next badge is only true of the second, and two different "current streaks" would need
  explaining, so the card, the line under Stats › Activity and the shelf on a profile all show the badge's
  (`GET /badges/mine`). `Stats.current_streak_days` and `longest_streak_days` are still sent and no screen shows them.
  Somebody who mostly imports or types dates sees a lower number than before.
- **The next badge is the first one never earned**, not the first above the current run, since each is given once: with
  11 days now and 34 as the longest, the 30-day badge is there already and the card aims at 60, as the server's
  `/badges/progress` does. The milestones are a rule repeated from the server (`streak/road.rs`), because the only route
  that tells the next one is a premium one.
- **Three milestones on the line:** 3, 7 and 14, and after those the last one reached and the next two. Each stretch has a
  scale of its own; on one scale the first days would be invisible beside a year.
- **What to do today is said only when it is known.** Whether today counts comes from `GET /badges/streak/days`, which
  only the Rust server has. An older one answers 404: the card then leaves out that line and the calendar's button.
- **A month in which the clocks change takes two requests** (`stretches`, `ui/stats/src/clock.rs`): the server counts the
  watches that carry no clock of their own on the one a request gives. The day of the change is in both, and the larger
  count stays, so one of its hours can still be missing or be the next day's.
- **The calendar's colour is the diary's count, and a flame says that the day counts.** The two are different: a season
  marked at once fills a day without counting, and a rewatch counts without a line in the diary. Pressing a day says
  which and lists its part of the diary. The number stands above the colour because no theme's orange, at every
  strength, lets a text on it be read.

### Diary is its own page under Stats, loaded a page at a time

`views/stats/diary_view.py` (route `/stats/diary`, the first row under
"Explore" on the Stats overview) lists everything watched, newest first,
grouped by day: one row per watched episode and per watched film, with
poster, date and the user's own grade. It can be filtered by type
(everything, films, episodes) and by a date range. Both filters are
remembered per account on the device.

**A watch is listed on the day it was watched, on the clock it was watched
on.** Every request of the app carries the device's offset from UTC
(`X-UTC-Offset`, minutes east, read anew for each request because daylight
saving changes it: `client_clock.py`), and the server stores it with each
watch (renar-backend item 59). A row is grouped by the local day of its own
offset (`utc_offset_minutes`), so an episode marked at 00:30 in UTC+2 stays
on that day when the diary is read in another zone; a row without one (older
watches, an older server, the web app) falls back to the device's clock. The
date filter sends the device's offset at each end of the range (`utc_offset`,
`utc_offset_to`: they differ when a clock change falls inside it) and the
server cuts each row by its own offset, else that one. Sending bare dates
filtered by UTC days, and a watch just after local midnight fell outside the
day it was listed under.

**Stats count on the device's clock too.** `load_stats` asks `/stats` with
`utc_offset`, so streaks and the weekday chart follow the user's days, not
UTC's. The `"stats"` cache key stays one key: the offset only moves days,
and a stale cache is refetched on every visit anyway.

**The web app sends no clock.** `serve_web.py` runs the app in the web
server's process, whose clock isn't the visitor's: `main.py` builds the
`ApiClient` with `sends_clock=not page.web`, so the web app sends neither the
header nor `utc_offset`, and its watches keep no offset (the server then
counts in UTC days, as before). Finding the visitor's clock in the browser is
out of scope. An older server ignores the header and sends no offset:
nothing changes.

**A date picker's day is read on the device's clock** (`client_clock.picked_day`).
Flet sends the local midnight of the day picked as a UTC instant, so on a
clock east of UTC its plain `.date()` was the day before: 2 Mar picked in
UTC+1 was saved as 1 Mar.

**Why under Stats:** the diary is a view of the same watch history the
stats pages summarise; a sixth bottom-bar destination would crowd the bar
for a screen opened now and then.

**Why paged (50 rows per request):** a long-time account has thousands of
watches. Rows are fetched as the list is scrolled, so the first screen
appears after one small request.

**Rewatches appear once**, at their latest date, because that is what
`GET /diary` returns (see renar-backend's design-decisions.md).

### When something was watched is shown and changed in place (`views/title/watch_date.py`)

Under an episode's watched check and a finished film's controls a line reads
"Watched 05 Jan 2026 21:40" with a small pencil; each row of the rewatch and
rating histories has the same pencil (the first watch is in the rating
history; the rewatch history lists rewatches only, as before). A finished
film without a date (old imports) reads "Add the date you watched it".
Tapping opens the system date picker, then the time picker, starting at the
stored moment; they save through `PATCH /media/{id}/watch-date` (an episode's
first watch, a film's newest) and `PATCH /media/{id}/rewatch-events/{id}/date`
(renar-backend item 60).

**The two platform pickers are the only dialogs.** Inline editing is the
rule, but there is no inline way to pick a date and a time; everything else
(the line, the refusal of a time still to come, the greyed state while
saving) stays in the page.

**A moment is shown and picked on the clock it was recorded on** when the
server knows it (`utc_offset_minutes`), else the device's. "21:40" stays
21:40 when the phone travels, and the saved moment carries that offset.

**What is never sent:** a dismissed picker, the same moment picked again,
and a time of today still to come (refused in place: the server allows five
minutes of clock drift, the app none). A second tap while a date is saving
does nothing: the line is disabled and greyed out until the answer comes.

**A refusal shows the app's own text** ("Could not change the date — please
try again.", or "Cannot reach server"), never the server's English detail,
and the old date stays on screen. After a save the page reads the row back
from the server, and `ApiClient` drops the `home` and `stats` caches (Home's
order follows the newest watch; stats count its day).

**An older server shows no line.** An episode row without `watched_at`, or a
watch event without `utc_offset_minutes` (both added with items 59 and 60),
means the server can't change dates, so no pencil is offered.

### Where something was watched is a chip beside its date (`views/title/watch_place.py`)

Beside the watch date (item 52) of an episode and of a finished film's newest
watch, a chip shows the place: the platform's logo and name and the screen's
icon, either alone, or "Where?" (renar-backend item 66,
`PUT /media/{id}/watch-place`). Where both don't fit beside the date, the chip
goes whole to the next line. Marking the next episode copies the place
server-side, so a show's episodes keep it without a tap.

**The screen and the platform are two choices.** One says what it was seen on
(TV, computer, tablet, phone, cinema), the other where it came from (a service,
Jellyfin, Plex, Emby, Kodi, pirated, a TV channel, a disc, a file, other). They
were one list at first, so "Prime Video, on the TV" could not be said.

**The choices open in the page, under the line, never in a dialog** (inline
editing), and stay open so both can be set. A tap shows at once and is saved
behind it (`WatchPlaceChip._send`); taps made during a save go together after
it, so the last one wins. A refusal puts the stored place back and says so.
Saving doesn't repaint the page: that would close the choices.

**The platforms' order** (`watch_place_platforms.py`): the chosen one, the ones
used before (`watch_place_prefs.py`, SharedPreferences `renar.watch_places.<user
id>`, 12 kept), then the server's order, which puts first those offered in the
countries of the device's languages (`device_region.py`; a language setting,
never a location). Eight at first, "Show more" for the rest, then those that
are no streaming service. The order is settled when the choices open, so a tap
moves no tile.

**One tile per name.** TMDB lists some services twice, under two ids for two
groups of countries ("Amazon Prime Video"). The one kept is the one that comes
first in the order above, so a chosen one is never the one left out.

Jellyfin's, Emby's and Kodi's marks (`assets/platforms/`) are drawn from Simple
Icons (CC0) in each product's color.

**The services are fetched once per session** (`watch_place_marks.session_providers`,
kept per `ApiClient`; a failure isn't kept, so "Try again" fetches again).
Nor is an answer marked `X-Catalog-Partial: 1`: the catalog was down and the
server listed only its stored copy, so the next opening asks again
(`StreamingPlatforms.complete`). A tap is saved one at a time: `_saving` and
the shown place sit behind one lock, because a save ends on a worker thread
while taps arrive on the UI loop; taps made meanwhile go in one save after it,
and a failed save drops them with the rest. When the catalog lists a name
twice, the id tapped takes that name's tile where it stands, so it is marked
and nothing moves.
Without them the screens still work, and a watch with a platform shows a
generic mark named "Streaming". The diary row shows the same mark with the
name as its tooltip.

**A logo always gets the hairline halo** (`branding.edge_halo`, the ring
halo). `needs_halo` judges one color; a logo has many, and a dark logo on a
dark theme lost its edge, so every logo tile gets the outline.

**The browser loads every image from the backend, so the backend's CORS must
allow the web app's origin.** The integration fixtures reserve the web
server's port before starting the test backend and pass it in `CORS_ORIGINS`;
before, the test backend allowed only port 8550, the browser refused every
image from it, and the logos (posters and photos too) showed their fallback
icons (`test_smoke.py::test_the_backend_lets_the_web_app_load_its_images`).

**An older server shows no chip:** a watch row without a `place` field means
the server can't store one. The chip and the line are composed by
`date_and_place`: the date gives way and wraps, so at 360 px the chip never
pushes off the screen.

## Dependencies

### An unfixed advisory the app can't reach is accepted by its ID, until a fix exists

On 2026-12-22 `pip-audit` flagged Pillow 13.0.0 with CVE-2026-137940
(GHSA-rr9w-vmjp-9cg9). `ImageMath`'s integer divide and modulo crash when they
divide `INT32_MIN` by −1, and there was no fixed Pillow to move to. Renar uses
Pillow only in `image_meta.py` (rotating and resizing a chosen photo) and
`share_canvas.py` (drawing the share card). Neither calls `ImageMath`, so the
owner accepted it.

`tests/test_security_scan.py` lists it in `_UNREACHABLE_UNFIXED`. An entry
counts only while pip-audit lists no fixed version, so the scan fails again the
day Pillow ships one, and the dependency gets raised. A second test,
`test_imagemath_is_never_used`, fails as soon as any source file uses
`ImageMath`. A new advisory is never added to that list without the same two
things: a reason the app can't reach it, and a test that keeps that true.

### `flet-web` lives in `[dependency-groups]`, not `[project.dependencies]`

`flet-web` (which pulls in `uvicorn[standard]`) is declared under
`[dependency-groups] dev = [...]` instead of `[project.dependencies]`.
`uv sync` still installs it for local `flet run --web` and `serve_web.py`
runs. `flet build` (the mobile packager) only reads `project.dependencies`
and never sees it.

**Why:** `uvicorn[standard]`'s native extras (`httptools`, `watchfiles`,
`websockets`) have no prebuilt wheels on `pypi.flet.dev` for Android/iOS.
If `flet-web` were in `project.dependencies`, `flet build apk/ipa` would
try to pip-resolve it against the mobile package index, backtrack through
every version of `uvicorn`/`flet-web` looking for a compatible set, and
fail with a manufactured "conflicting dependencies" error. Moving it out
of project dependencies keeps the mobile build clean while keeping the
dev environment complete.

---

## Package structure (Common Closure Principle)

### Source layout: a package under `src/` (approved 2026-12-07)

The user approved this layout for Python + Flet apps. This app's tree never moved into it, and won't: the Flet app gets no
more releases (2026-12-28).

```
src/
├── main.py                 thin entry: `flet build` looks for it in the app path
├── assets/                 Flet's asset folder
└── renar_frontend/
    ├── app/                startup, logging, wiring (composition root)
    ├── model/              API client, labels, i18n, rules; never imports flet
    ├── ui/shared/          theme, branding, controls
    ├── ui/workspace/       navigation shell
    ├── ui/<feature>/       title, library, profile, …
    ├── platform/           disk cache, share files, updater I/O
    └── tools/              launcher, release signing, web server: not bundled
```

`[tool.flet.app] path = "src"`, `exclude = ["renar_frontend/tools"]`; imports are absolute
(`from renar_frontend.model.api_client import ApiClient`). Boundaries are `import-linter` contracts: layers
`app > ui > model > platform`, `model` and `platform` never import flet, `tools` imports only `model` and nothing
imports `tools`.

**Why:** chosen over keeping `src/renar_frontend` as the app path with flat layer folders. Flet's publishing docs
(flet.dev/docs/publish) show `src/` as the app path with `main.py` and `assets/` in it and take `exclude` paths
"relative to the app path directory"; they are silent on `sys.path` and on package versus flat imports. The app path
is on the import path at runtime, so a top-level `platform/` would shadow Python's own module; one real package
avoids that and matches the PyQt skeleton the other Python apps use.

**Checked before the move (2026-12-07, Flet 1.1.2):** a probe app in this layout ran on the Android emulator and in
Chromium: package imports from `src/main.py`, Python's own `platform` module beside a `<pkg>/platform/` package, and
an image from `src/assets/` all worked. `exclude` has to list each path twice, `"renar_frontend/tools"` and
`'renar_frontend\tools'`: Flet passes the entries to its packager unchanged, and on Windows the packager only matches
backslash paths (with the forward-slash form alone, `tools/` was bundled).

### Grouping flat root-level files into subpackages

The 14 peer files at `src/renar_frontend/` were regrouped into two
domain subpackages. Files that are cross-cutting infrastructure
(`main.py`, `launcher.py`, `serve_web.py`, `api_client.py`, `_api_url.py`,
`_version.py`, `anti_abuse.py`, `forwarded_client.py`, `image_meta.py`, `media_labels.py`)
stay at root level.

| subpackage | moved files | closed over |
|---|---|---|
| `i18n/` | `i18n.py` (→ `__init__.py`), `translations.py` | translation logic + the data it operates on: `i18n/__init__.py` and `i18n/server_text.py` are the only app importers of `translations.py`, so they change with it |
| `branding/` | `branding.py` (→ `__init__.py`), `brand_flet_web.py`, `themes.py` | all three govern the app's visual identity — artwork/badges in `branding`, PWA icon injection in `brand_flet_web`, and the theme/accent palette in `themes`; a brand refresh touches all three |

`anti_abuse.py` stays at root despite being used only by `serve_web.py`;
it is web-server middleware and belongs conceptually with the infra layer
rather than any domain. `image_meta.py` and `media_labels.py` stay at root
because they have no CCP link to each other: `image_meta` is an image-
utility used by a single view widget (`image_position_dialog.py`), while
`media_labels` is a cross-cutting domain label module consumed by six
different feature areas.

**CCP rationale:** `i18n/__init__.py` contains the translation function and
language-persistence logic; `i18n/translations.py` contains the data it
operates on. They are always edited together (adding a string or language
requires touching both) and never independently. The `branding/` grouping
follows the same logic: a visual identity change — new logo, new badge SVG,
new accent palette, new PWA icon — touches all three files in that package
and nothing outside it.

### Grouping the flat `views/` directory into feature subpackages

The 34 peer files under `views/` were regrouped into eight feature
subpackages. Shared/cross-cutting widgets that multiple feature areas import
stay directly under `views/`.

**Shared at `views/` root** (imported by 3+ distinct feature subpackages):

| file | consumers |
|---|---|
| `ui.py` | every feature area (14+ importers) |
| `nav.py` | auth, home, library, profile, stats (7 importers) |
| `lazy_list.py` | home, library, social, profile (5 importers) |
| `status_chips.py` | library + home/upcoming (2 distinct feature areas) |
| `image_position_dialog.py` | profile/edit_profile + premium (2 distinct feature areas) |

**Feature subpackages:**

| subpackage | moved files | CCP rationale |
|---|---|---|
| `views/auth/` | `auth_views.py`, `welcome_view.py` | login/register and the first-launch tour change together with auth flow |
| `views/home/` | `home_view.py`, `episode_label_style_view.py`, `explore_view.py`, `upcoming_view.py` | the "continue watching" hub and its discovery tabs; `episode_label_style_view` is tightly coupled to `home_view`'s premium style-picker shape |
| `views/library/` | `library_view.py` | library browsing |
| `views/title/` | `title_view.py`, `episode_view.py`, `image_pickers.py`, `comments_widget.py`, `people_row.py`, `rating_dialog.py` | all co-located because `comments_widget` and `people_row` are only ever imported by `title_view` and `episode_view`; the poster, backdrop and episode-still pickers are all in `image_pickers.py` (the old one-picker re-export modules are gone, no compatibility kept before 1.0) |
| `views/profile/` | `profile_view.py`, `edit_profile_view.py`, `user_profile_view.py` | own profile, edit, and public profile; all change with the user identity model |
| `views/social/` | `social_view.py`, `notifications_view.py` | social feed and notification inbox; change together with follower/activity features |
| `views/stats/` | `stats_view.py`, `stats_shared.py`, `stats_activity_view.py`, `stats_genres_view.py`, `stats_ratings_view.py`, `stats_shows_view.py`, `ranking_view.py` | six views all import from `stats_shared.py`; ranking belongs here rather than home because it imports `stats_shared` data helpers |
| `views/premium/` | `premium_view.py` | standalone subscription settings page |

`comments_widget.py` was deliberately placed in `views/title/` rather than
`views/social/`, because grep shows it is only imported by `title_view` and
`episode_view` — both already in `views/title/`. Its name suggests social
but its actual callers are exclusively title-domain.

**isort `known-first-party` update:** removed `brand_flet_web`, `themes`,
and `translations` (absorbed into their parent package's top-level segment);
`branding` and `i18n` remain as the package-level segments.

### Flet pinned to an exact 1.1 patch; what the 0.85 → 1.1 upgrade needed

`flet==1.1.2` in `pyproject.toml`, with `flet-webview`, `flet-secure-storage`,
`flet[all]` and `flet-web` on `1.1.*`. Bump the patch as fixes land and
re-run every suite, visual baselines included, on a new minor.

**Why exact:** a Flet release changes how controls render, not only the
Python API, and the pixel-click browser tests and visual baselines pin
that rendering.

**What changed going from 0.85.3 to 1.1.2** (November 2026), all found by
the test suites, the unit run under `-W error::DeprecationWarning`:

- `ft.ElevatedButton` is gone: `ft.Button`.
- `ft.InputBorder.NONE` is deprecated: `ft.NoInputBorder()`
  (`views/title/rating_widget.py`).
- A seed-colour theme's surfaces default to neutral grey. Every theme sets
  `surfaces=SEED_SURFACES` (`ft.ThemeSurfaces.TONAL`, in
  `branding/themes.py`), which is the tinted look the app had on 0.85; the
  built-in themes get it in one loop after `THEMES`, the custom-theme
  builders pass it. With it, all seven visual baselines match unchanged.
- An `ft.Chip` with no handler renders as disabled (dimmed). Labels that are
  only shown, never tapped, use `ui.tag_pill()` (a filled `Container`):
  the genre tags in Stats and the unmatched titles of an import. `ft.Chip`
  stays for chips that do something. **Why not keep the chip with a no-op
  handler:** it would show a hover and press effect on a label that does
  nothing.
- Text buttons are narrower, so a pixel-click test's coordinates can move
  (the Reply click in `tests/integration/test_e2e_comments.py`).

**Earlier migration (0.28.3 → 0.85, July 2026):** it touched every view
file: `page.client_storage` became the async `SharedPreferences` service,
`page.open()`/`page.close()` became `page.show_dialog()`/`page.pop_dialog()`,
`ft.FilePicker` became async-only, `page.go()` became `page.push_route()`,
and several control properties were renamed (`ft.Alignment.CENTER`,
`ft.Padding(...)`, `TextField.helper`, `Image.src`, `ColorScheme.surface`/
`on_surface`/`surface_container_highest`).

**Not checked on 1.1 yet:** the Android build (`uv run build apk --split`)
and the local `flet-apk-installer` extension. Build and install an APK
before the next release.

---

## Testing

### Beyond unit + integration + ui: smoke, regression, contract, property, snapshot, visual, security

The suite grew from unit tests (`tests/*.py`), a live-process integration
layer, and Playwright-driven `ui` tests (`tests/integration/`) to cover
every commonly-recognized test category, each gated behind its own pytest
marker (see `pyproject.toml`'s `markers`) so the default `pytest` run stays
fast:

- **smoke** (`tests/integration/test_smoke.py`) — the smallest possible
  "did the backend + web server pair actually come up" check.
- **regression** — not a separate file: an existing critical-path test
  module (`test_api_client.py`, `test_anti_abuse.py`,
  `tests/integration/test_cross_module.py`) gets
  `pytestmark = pytest.mark.regression` added so `pytest -m regression`
  re-runs just the core without hand-maintaining a duplicate list.
- **contract** (`tests/integration/test_contract.py`) — statically parses
  `ApiClient`'s `self._request(...)` call sites via `ast` (no network, no
  running the client), then checks each `(METHOD, path)` against the live
  backend's OpenAPI schema. Needs `ENABLE_DOCS=true` on the *test* server
  only (`tests/integration/conftest.py`'s `live_backend` fixture sets it) —
  renar-backend's production config still defaults `enable_docs` to
  `False`.
- **property** (`tests/test_property.py`) — hypothesis-driven invariants on
  pure functions: `is_future_episode` (media_labels.py) agrees with a
  direct date comparison across a wide generated date range, and
  `_tmdb_resize` (api_client.py) always rewrites the size bucket for any
  TMDB URL and is a no-op for anything else. See renar-backend's
  design-decisions.md for its own property/fuzz suites and the real bug
  fuzzing caught there.
- **snapshot** (`tests/test_snapshot.py`) — per-locale key counts
  (`TRANSLATIONS`) and `ApiClient`'s public method surface, diffed against
  a checked-in baseline in `tests/snapshots/`. Deliberately coarser than
  `test_translations.py`'s per-key completeness checks — this catches an
  entire language shrinking/disappearing or a client method being
  renamed/removed, which a per-key diff wouldn't call out as clearly.
  `UPDATE_SNAPSHOTS=1` accepts an intentional change.
- **visual** (`tests/integration/test_visual*.py`, `test_e2e_authenticator.py`,
  `test_e2e_username_check.py`, `test_e2e_books.py`) — screenshots each screen and
  diffs it pixel-by-pixel against a checked-in baseline PNG
  (`tests/integration/visual_baselines/`). Every screen has a `_dark` and a
  `_light` baseline: the signed-out screens (sign-in, sign-up, the welcome tour)
  follow the OS scheme through the browser's `color_scheme`; signed-in screens
  get light from the premium "Gruvbox light" theme, picked in Profile's Theme
  dialog (`visual_support.use_light_theme`). Screens are reached by their route
  (`visual_support.open_route`) once the account is signed in, so the layout of
  Profile's rows does not matter; `Screen`/`Site`/`shot_screen` in
  `visual_support.py` describe a new one, and `visual_baseline.compare_to_baseline`
  takes `ignore` boxes for text that changes with the data (a rank among the
  accounts of the shared test schema). The modules: `test_visual.py` (Library,
  title, Profile, Stats, Premium style, About), `test_visual_watch.py` (watch date and
  place), `test_visual_signed_out.py`, `test_visual_home.py` (Home, Explore,
  Upcoming, Social, Notifications), `test_visual_account.py` (Import, Export, Edit
  profile, Legal, Licence, Themes builder), `test_visual_stats.py` (the six Stats
  sub-views). The episode watch-date baselines page through the fictional series
  "Larkhollow" of the fake catalog (renar-backend's `_test_tmdb_series.py`), so they need no key.
  The canvas is a Flutter surface rendered to `<canvas>`/WebGL, not real DOM — no
  DOM-based assertion could see a broken layout or wrong theme color the
  way `ui`-marked tests' pixel-coordinate clicks already have to work
  around (see `renar-frontend-ui-verification-workflow.md`). Deliberately
  loose (2% differing-pixel budget): font hinting/anti-aliasing isn't
  bit-identical across machines/GPUs. `UPDATE_SNAPSHOTS=1` accepts an
  intentional visual change; look at every PNG it writes, in both looks, before
  committing it.
- **security** (`tests/test_security_scan.py`) — bandit (SAST) + pip-audit
  (dependency vulnerabilities) run as real pytest tests. False positives
  (i18n translation strings tripping the hardcoded-password heuristic, the
  intentional LAN-facing `serve_web.py` bind, `launcher.py`'s
  fixed-argument process-management subprocess calls) are suppressed
  project-wide via `[tool.bandit]` in `pyproject.toml`, not inline — see
  that section's comment for the full per-category rationale.

No `load` or `mutation` marker here: load testing targets the backend's
API surface directly (renar-backend's `tests/load/locustfile.py`) rather
than duplicating it through this repo's thin `ApiClient` wrapper, and
mutation testing needs the same WSL/Linux-only tooling discussed in
renar-backend's design-decisions.md — not set up here either, for the same
reason (unverified without WSL on this machine).

### Full E2E journey test gets its own real-TMDB backend instance, kept off the shared fixtures

`tests/integration/test_e2e_journey.py` drives register → log in →
search Explore → add a title → rate it → sign out → log back in entirely
through real pixel-coordinate Playwright clicks against the live Flet web
canvas — including the add-to-library step, via Explore's actual
search-and-add UI, not a seeded API call.

**No real key anywhere in the suite:** `renar_backend._test_server` sets
`TMDB_API_KEY=""` for every test backend (whatever the shell or `.env`
holds), so the plain `live_backend`/`live_web` make no TMDB call. The
rendered and e2e tests that need TMDB-shaped data (search, seasons,
stills, alternate images, services) use `live_backend_fake_catalog`/
`live_web_fake_catalog` instead, which answer from the fixed catalog of
`renar_backend._test_tmdb` and `_test_tmdb_series`. Nothing reads
`renar-backend/.env` any more; a live test against real TMDB would need its
own `live` marker, excluded from the default and visual runs, and none exists. No test in the suite needs network access.

**Why not seed through the API instead:** that was the first version of
this test (before the fake catalog existed), and it works, but
it isn't testing the thing "add a title" is actually supposed to test —
Explore's search UI, the add button's TMDB round trip, and the toast/
checkmark feedback wiring `explore_view.py` handles. `LibraryEntryCreate`
still only requires `media_type` + `title` if a future test genuinely
needs a TMDB-independent seed (`tmdb_id` is fully optional — renar-
backend's `schemas.py`), but for the one test whose whole point is the
user journey, driving the real flow end-to-end was worth the added
network dependency, confined to this one test via its own fixtures.

**How to apply:** where a step still has no reliable on-screen signal
(Flutter canvas, no real DOM — `flt-semantics-placeholder` locators don't
resolve, see `renar-frontend-ui-verification-workflow.md`), assert through
the backend API against the same account instead of trying to read the
result back off pixels — e.g. "the rating dialog's Save button actually
persisted a rating" is a `GET /media/{id}` call, not a screenshot compare.
The one place pixels *are* asserted on (confirming sign-out landed back on
the login screen) samples a single known-color pixel (the button fill),
not a full image diff — cheaper and less fragile than `test_visual.py`'s
approach for a case where "which screen is this" is all that's needed.

### Flet widget trees are unit-testable with a fake `Page` + `MagicMock(spec=ApiClient)`

Reversal of an earlier assumption: view-building functions like
`comments_widget.build_comments()` don't need a real Playwright/Flutter
canvas to test — build the real control tree in-process with a stand-in
`Page` (a `SimpleNamespace` whose `run_thread` executes the callback inline
instead of on a real background thread, `update`/`navigate` as no-ops, plus
whatever else the code under test touches) and `MagicMock(spec=ApiClient)`
(spec'd against the real class so a renamed/removed method fails the test
loudly instead of silently returning a fresh `Mock`), then walk the
returned tree by index to assert on specific controls. First used for
`comments_widget.py`'s own-comment "more" menu rework (see CHANGELOG's
`[Unreleased]`/next release) — `tests/test_comments_widget.py` covers the
own-comment vs. other-user menu structure and the delete action's success
and error paths in under two seconds, no server or browser involved.

**Why:** these functions are pure Python once you look past `ft.Page` —
they build a control tree and wire closures to `on_click`, none of which
needs a live Flutter renderer to construct or invoke. The unit layer catches
wiring/logic bugs (wrong control type, wrong id passed to a delete call, a
missed error path) far faster and more cheaply than the equivalent E2E
test, without replacing it — `tests/integration/test_e2e_comments.py`
still covers the same flow through the real UI, since only that layer
proves the pixels a user actually clicks are wired to the right handler at
all.

**How to apply:** for view-building functions with real logic behind
`ft.Page`-shaped parameters, prefer this pattern over skipping unit
coverage just because "it's a Flet widget." Keep testing pure/extracted
helpers directly where they already exist (rating_widget.py, home_view.py,
etc.) — this pattern is for the cases where the logic lives inline in a
closure with no standalone entry point to call instead.

### "Full test coverage across every test type" — closed 2026-09-07

Backlog item tracked from 2026-07-10; closed rather than left in
`TODO.md` once every category it named reached the point where
what remained was excluded by design, not undone work. Final state:

- **E2E**: every frontend-owned feature has at least one real
  Playwright click-through test — journeys, comments, profile, account,
  social, episodes/rewatch, notifications, Upcoming, Stats' four
  drill-downs, Premium (colors, verification, custom poster/backdrop/
  episode-still pickers), export, import, language switching. Several
  needed new `_itest`-prefixed seeding endpoints in renar-backend's
  `_test_server.py` (`seed_notification`, `set_next_episode`,
  `set_premium`, `whitelist_reviewer`) to reach states TMDB/background
  jobs or a not-yet-built payment processor would otherwise gate.
- **Contract**: `test_contract.py` validates real response bodies against
  68 of the backend's 88 documented JSON endpoints (recounted 2026-11-15
  from the OpenAPI schema, when blocking added `GET /users/blocked` and its
  test also validated `GET /media/reviews`), across four functions — three offline, plus `_tmdb`
  against the fake catalog (`live_backend_fake_catalog`) so the rest of the
  suite stays network-free. Of the other 20, these can't run here: `/svc/*`
  (no static admin secret in the test env), the poster/backdrop/still
  *PUT* variants (need real image bytes; DELETE covers the same schema)
  and Turnstile (disabled by design). The rest aren't schema-validated
  yet: `PATCH /media/reviews/{id}`, `GET /media/by_tmdb`,
  `GET /app-releases/latest`, the four confirm-email /
  change-unconfirmed-email endpoints, `POST /import`, `POST /export/data`,
  `GET /diary`, `GET /media/episode-ratings/show` and
  `PUT /media/{id}/seasons/{season}/rating`.
- **Property, unit/integration, visual**: property coverage is broad
  across the pure-function surface; unit/integration sits at 97% branch
  coverage with the residual `xfail`-documented as renderer-only branches;
  visual has baselines for five core screens plus a light-theme and a
  premium-color variant.

Along the way this push also caught and fixed a real production bug:
`serve_web.py` passed `upload_dir`/`assets_dir` to `ft.run(...)` as bare
relative strings resolved against the process's cwd, while `views/ui.py`'s
`UPLOAD_DIR` is an absolute path built from `__file__` — any invocation
with a different cwd (this suite's own `web.exe` launch included) silently
uploaded files to the wrong directory, breaking Import, Premium background
images, and avatar uploads. Fixed by making both paths absolute, built
from the same base directory.

**Why closed instead of left partially open:** the remaining contract gap
is a renar-backend decision (shipping a static `/svc/*` secret for its own
test env, or documenting a schema for a streaming endpoint that
structurally has none) — not frontend engineering work this repo can pick
up on its own. Treating "some of 87" as permanently blocking would keep
this item open indefinitely for reasons outside this repo's control.

---

### Clean-code limits in tests

The clean-code limits (40 lines per function, 4 parameters, no bool flag parameters, nesting of 3, complexity of 10)
apply to test helpers and test code the same way as to application code. One exception is documented here.

**Exception: pytest-injected arguments.** A `test_*` function's arguments that pytest fills in (fixtures, and the
arguments of `@pytest.mark.parametrize`) are dependency injection, not a parameter list. They do not count toward the
four-parameter limit, and a test that needs many fixtures keeps them as arguments. Any other test function or helper
counts its parameters normally.

**Why:** a test declares what it depends on by naming the fixture; wrapping those names in a bundle would hide the
dependency and make the fixture graph harder to read. Helpers receive their inputs explicitly, so their limits apply.

**How the limits were met in helpers:** a bool flag became two named helpers or a value (an enum such as
`ft.ThemeMode`, or an optional exception); a long parameter list became a frozen dataclass (`Reply` in
`test_app_update.py`, `DistSpec` in `test_license_sources.py`, `OpenSetup` in `test_image_position_dialog.py`) or a
`**options` bag read by key in a fake whose signature mirrors the production call; a long integration test became
named step helpers, one per phase of the journey (`tests/integration/test_e2e_*.py`).

### How the limits are enforced

Run `uv run ruff check`: ruff is in the dev group, pinned to one version, so every machine lints and formats the same way. It enforces what ruff can measure (`pyproject.toml`, the same settings as renar-backend): complexity
10 (`C901`), 25 statements, 10 branches, 10 locals, nesting of 3, 6 returns, 5 boolean terms, and no unused or
blanket `noqa` (`RUF100`, `PGH004`). `tests/test_code_limits.py` (logic in `tests/_code_limits.py`, the same checker
as renar-backend's) checks the rest over every Python folder: at most 4 parameters and 3 positional ones (pytest's
injected arguments left out), 40 code lines per function, 500 lines per file, and a reason after the codes of every
`# noqa`. Bool flag parameters aren't checked by either; reviews catch them.

**Parked findings.** When the limits were turned on (2026-12-07), every function over them was parked on the function
itself, naming the BACKLOG item that removes it: `# noqa: <codes> until BACKLOG Bnn splits it` on the `def` line for
ruff, `# Size reason: over the limits until BACKLOG Bnn splits it.` above the `def` for the checker. A file over 500
lines keeps its `# File-size reason:`. Both checks report a park on something within the limits (`RUF100` an unused
`noqa`, the checker a stale reason), so a split must remove its parks, and `grep -rn "BACKLOG Bnn"` lists what an item
has left. The view splits (B36-B45, B60-B62), the test modules (B63) and the remaining modules (B67) held them
all. B33, B36-B45, B60-B65 and B67 were dropped on 2026-12-28, since the Flet app gets no more releases: the marks that name them stay
as the reason their code is long (the share cards were brought within the limits the same day, every card image byte-identical); a new function within the limits needs no marker, and a new one over them fails.

**When a split makes a parameter keyword-only:** the unit tests won't notice a caller that still passes it
positionally where the callee is mocked, because `MagicMock(spec=ApiClient)` checks names, not signatures. List every
reference to the function that isn't a direct call (`page.run_thread(f, …)`, `page.run_task(f, …)`,
`Thread(target=f, args=…)`, a callback stored under another name, a fake in a test) and fix each one, as
renar-backend did (its design decisions, "How the limits are enforced").

**Unused suppressions found on the way:** ruff's E402 already allows imports after a `sys.path` change, and
`PLC0415`, `S105`, `E731` and `E501` markers named rules ruff reports as not enabled here, so those `noqa`s went and their reasons stayed
as plain comments.

---

## Release scope (1.0)

### 2026-09-03 domain split: `renar.app` is the marketing landing page, not the app

`renar.app` root serves the static marketing landing page (`landing/`
in this repo — plain HTML/CSS, no build step). The Flet web build
(`flet build web` output, see `BACKLOG.md`'s "Web build isn't
hosted anywhere yet") goes on **`app.renar.app`**, a separate
subdomain — not a path under the landing page.

**Why:** the landing page needs to be static, instant-loading, and
crawlable (SEO, social-card previews, Play Store review) — none of
which the Flet SPA can offer, since it's a stateful canvas-rendered
app with its own client-side routing. Serving both from the same
origin/path would mean either fighting Flet's router for the root
path or bolting a slow app shell onto what should be a fast static
page. A subdomain split mirrors the existing `api.renar.app`/
`api.dev.renar.app` pattern (see `local-postgres-access.md`-adjacent
backend docs) and lets each side deploy and host independently — the
landing page can go live on Cloudflare Pages today, the app subdomain
waits on the backend HTTPS work already blocking it.

**How to apply:** the landing page's "Get Renar" CTA buttons currently
link to the Play Store/App Store badges (both marked "coming soon");
once `app.renar.app` is actually hosting a build, add a "Use it on the
web" link pointing there. Don't put the Flet app on `renar.app`
directly, and don't put marketing content inside the Flet app's own
views — keep the split.

### 2026-12-29 the web version is at `renar.app` itself

Replaces the split above. The web version is the Rust app built for the
browser, published on Cloudflare Pages at the root of `renar.app`, with the
legal pages beside it. There is no `app.renar.app`, and the landing page stays
unpublished (`BACKLOG.md` B20), so it needs another address if it goes live.

**Why:** the owner chose the shorter address. The reason for the split, a
crawlable static page at the root, waits until there is a home page to publish.

### 2026-08-11 full reassessment of every `[Blocking for 1.0]` backlog item

Every item tagged `[Blocking for 1.0]` in `TODO.md` (both repos) was
walked one-by-one with the owner and explicitly re-confirmed or moved to
`[Future]` — not a stale carry-forward from when each item was first filed.
See `TODO.md`'s git history around this date for the resulting tag
changes; the reasoning for each individual call lives inline in its backlog
entry, not duplicated here. Re-run this kind of pass periodically rather
than treating the tag as permanent once set — priorities shift as scope
(mobile-first, Android-before-iOS, admin-granted-premium-before-real-IAP)
gets clearer.

### Reviews restricted to a reviewer whitelist, not open to every user

The planned Reviews feature (longer write-ups alongside the casual Comments
thread) is scoped to a whitelisted set of reviewers, not a compose button
every account sees.

**Why:** unrestricted long-form reviews from any account risk becoming a
lower-signal duplicate of Comments rather than the more considered,
editorial content Reviews is meant to be.

**How to apply:** the composer needs to be gated client-side (hidden/
disabled for non-whitelisted users), not just rejected server-side with a
403 after the fact — see `TODO.md`'s Reviews entry for the concrete
touch points once the backend's whitelist mechanism (flag vs. table, not
yet decided — see renar-backend's `TODO.md`) lands.

### Titles are shared from one sheet that remembers, with a link

"Share" on a title, an episode or a season opens a small sheet (`rust/crates/ui/share/src/sheet.rs`): a preview, the
picture (the poster, the poster over the header, or none), the language of the title's name, and a link. It opens as it
was last sent (a title without a page changes neither the link nor "No picture", which it doesn't offer), so sharing as the last time takes two taps. A language picked under More is for that time only. Picture
and link can't both be off: turning one off turns the other on. Comments and reviews are still sent at once, as pictures.

A series' grades are one more picture there, with whose grades under it (`ui/title/src/grades/share.rs`). They are loaded
when somebody picks them, so sharing a poster never waits for them, and on their own, because the page they are asked
from may be gone before the sheet. The grid is picked for that time only: next time the sheet opens as it was, with the
poster or the header.

The link is `https://renar.app/t/<the server's title id>`. It goes as text beside the picture and is written under
Renar's mark on it, because some apps drop the text of a picture.

**Why:** the owner chose one sheet over several buttons on 2026-12-26: choosing must not make sharing slower. The poster
without the header is the default because the title reads better on a plain ground. The link needs a page that anyone
can see without an account, or it would lead nowhere: **no version with this sheet is released before that page is
live**.

On Android, with Renar installed, the link opens the title in the app. The system starts `LinkActivity`
(`rust/packaging/android/LinkActivity.kt`), which shows nothing, keeps the address on the device and opens the app as its
icon does; the app asks for the address when it opens and each time it comes back. **Why not hand it to the app's own
activity:** that one can run only once in a process, and Android would start a second one for an address. **Why keep it on
the device:** the reader may have to sign in first, or the app may open in a new process, and the title still opens
afterwards. On Windows the link opens the browser: Windows gives a site's addresses only to apps installed as a package,
and Renar has an installer of its own.

Card colors are a fixed Gruvbox-dark palette (`share_palette.py`'s `_BG`/
`_FG`/`_ACCENT`), independent of the viewer's own active theme — a shared
image is seen by people who never opened the app, so it should look the
same regardless of what theme happened to be active when it was generated,
not vary session to session.

Every card gets a file name of its own, and making one deletes the cards older
than an hour: whatever app a card was shared to has read it long before.

### Share cards bundle Poppins rather than using Pillow's default font

The first version of the share cards used Pillow's own bundled default
font (`ImageFont.load_default(size=...)`) — a real, scalable font since
Pillow 10.1, but a single weight. Every piece of text (eyebrow label,
title, meta line) ended up the same visual weight at different sizes,
which reads as flat/generic rather than as a designed hierarchy. Reworked
(2026-08-14) to bundle **Poppins** (OFL-licensed, `assets/fonts/`:
Regular/Medium/SemiBold/ExtraBold — ~470KB total), not text stamped
straight onto the photo with no weight variation. Same reasoning as the
scrim-legibility fix above — a flat guessed layout doesn't hold up once
real (non-flat-color) photos are involved, verified again here against
several real photos before considering it done. (Title/episode/season
cards' own layout — backdrop + elevated poster tile, not poster-as-
background inside a rounded sheet — was reworked again the same day; see
"Share cards: backdrop + poster, not poster-as-background" below.)

**Why:** real weight variation (SemiBold eyebrow, ExtraBold title/rating,
Regular meta) is most of what makes the card read as "designed" instead
of "text on a photo" — a constraint Pillow's own font can't satisfy since
it has no bold/black variant. Poppins was picked over Pillow's font (not
over other options in depth) for being a common, license-clear, geometric
sans with a full static-weight set already published at a stable path in
google/fonts' repo.

**How to apply:** `share_text.py`'s `_font(weight, size)` is the only
place that touches the bundled files — any new card element should go
through it rather than reaching for `ImageFont` directly, so a future
font swap stays a one-function change. Keep `assets/fonts/OFL.txt`
alongside the `.ttf` files; it's the license, not incidental clutter.

### Share cards take what Poppins lacks from its own letters and from the device's fonts (Rust app)

Poppins has neither Esperanto's ĉ ĝ ĥ ĵ ŝ nor any Cyrillic, Greek, Japanese, Korean or Chinese, and the cards drew an
empty box for each. Now (`rust/crates/platform/share/src/`):

- **Esperanto's letters are made of Poppins' own letters and its own circumflex** (`accents.rs`), placed where the
  typeface puts the mark of a like letter (č, š, ğ, Ê); the j loses its dot. **Why not a second font in the app:** made
  so they have the exact weight and shape of the letters beside them, on every device, add no file and need no licence.
- **Other scripts come from the device's fonts** (`device.rs`): Segoe UI, Yu Gothic, Malgun Gothic and Microsoft YaHei
  on Windows, Roboto and Noto Sans CJK on Android, bold for the bold weights where there is one. Until Android 14, Noto
  Sans CJK has one weight, so a Japanese title is thinner there. **Why not in the app:** one such font has 10 to 20 MB.
  A file is opened only for a letter that needs it and is mapped into memory, not read, until the card is drawn.
- **Chinese characters take Japan's shapes** when the card has kana, or a character that only Japan writes; Korea's beside
  hangul; else China's. The server doesn't say a title's language, so "東京物語" alone gets the Chinese shapes.
- **What no font has is left out** (`legible.rs`), with its space. On Android that is most emoji, whose font has pictures
  and no outlines; Windows has outlines, drawn in the text's colour. The skin colour of an emoji, flags and the
  further parts of a joined one are left out everywhere. A text of which nothing is left reads "…".
- **A title's name that can't be written whole gives way to its name in the app's language on the picture.** The words sent beside
  it keep the name that was picked, since any app shows them. "Original" stays on offer: knowing beforehand would mean
  opening fonts each time the sheet opens.
- **Arabic, Hebrew, the scripts of India, Thai and others that aren't written one letter after the other count as what
  no font has.** One by one, from left to right, their letters would be wrong. Shaping them needs two more crates and
  about 0.5 MB (BACKLOG.md, B70).

Chinese and Japanese lines break between letters, never before a closing mark or after an opening one.

### Share cards: match home_view.py's hero card, not a new lookalike layout

Title/episode/season cards (`share_title_cards.py`, `_hero_card`) were reworked
(2026-08-14) six times in the same day. The first pass moved from a
full-bleed poster stretched to fill the whole card, with title/rating in a
separate opaque rounded sheet on top, to a bottom-aligned poster next to
the title over a scrimmed backdrop (1080×960). The second pass went
further: rather than invent its own "backdrop + poster" arrangement, it
copies `home_view.py`'s `render_hero_card` outright — a full-bleed
backdrop with a **top-left** poster tile, a solid accent capsule top-right
(the `kind`/show-name label, in the "CONTINUE" badge's exact spot), and
title/meta bottom-left over the scrim — and shrank the canvas again to
1080×600, a short wide banner matching the hero card's own proportions
instead of a tall portrait shape. The third pass, on user feedback against
the second pass's actual render: grew the poster tile again (124×186 →
340×510) and doubled the whole canvas to 2160×1200 for a crisper export
(shared images get recompressed by whatever platform they land on —
Telegram, WhatsApp — so the source render deliberately carries more
resolution than the canvas needs to draw); moved the grade badge off the
poster's right edge (it started colliding once the poster grew) to below
the corner pill instead, still floating over the open backdrop, not
touching the poster; and replaced the bottom-right branding pill (logo +
"RENAR" side by side) with `_branding_mark` — a bigger logo leading, with
the wordmark stacked as a caption underneath instead of next to it. The
fourth pass, again on feedback against the third pass's render: dropped
that branding mark's rounded-panel background entirely — it read as a
heavy UI chip sitting on the photo — for a soft drop shadow under the logo
and `_draw_tracked_halo` (a dark stroke per glyph, no fill box) under the
wordmark, the same "stroke behind the shape" legibility trick already used
everywhere else on the card; changed the grade badge's source mark from
literal "RENAR"/"TMDB" text to the actual glyphs `rating_widget.py`'s own
`mini_arc_badge` shows (the Renar app icon, or a hand-drawn TMDB favicon
replica — navy rounded square, green-to-blue gradient pill), via the new
`_source_glyph()`; and split what had been one "·"-joined meta line into
one line per fact (release date/episode tag on its own line, each
`show_facts()` item on its own line below) once TV show cards started
carrying three or four facts at once and running them together stopped
being scannable. The fifth pass: grew the poster tile again (340×510 →
400×600, still 2:3 — canvas headroom easily absorbs it, poster/badge/pill
all live in the open top area and text is bottom-anchored independently);
colored the ongoing/ended fact line green (still going) or red (ended/
canceled) — Gruvbox's own `_GREEN`/`_RED`, the same accent-key vocabulary
`branding/themes.py`'s status dots draw from elsewhere in the app — instead
of the same dim color as every other fact; and fixed a real bug in
`media_labels.show_facts()`: `total_episodes` is independently nullable
from `total_seasons` in the schema (`tmdb_store.py`), so a show with a
season count but no episode count yet was rendering a literal "None
episodes". The sixth pass, again on feedback against the fifth pass's
render: dropped the top-right accent-pill `kind`/show-name label entirely
— on a real render it read as a UI chip glued onto the photo, and for the
season card specifically the user asked for the show's name to sit
directly above "Season N" rather than floating in the opposite corner —
so `_hero_card`'s `corner_label` became `eyebrow`: a tracked halo label
(`_draw_tracked_halo`, same legibility trick as `_branding_mark`'s
wordmark) sitting right above the title, no pill/panel behind it. That
freed the whole top-right corner for the grade badge alone, which grew
again (r=72→108) and switched its progress-arc fill from a flat `_ACCENT`
orange to `_score_color()` — the same score-band cutoffs/colors as
`rating_widget.py`'s `compact_rating_chip` (garnet→red→orange→yellow→
green→blue→purple→tyrian, redrawn as RGB since Pillow can't resolve Flet
color names), with a full rainbow sweep for a perfect 100 mirroring that
same chip's own 100 special-case — so how good a score actually is reads
at a glance instead of every score looking the same shade of orange. The
number also moved from low in the bowl (`ccy + r*0.52`) to close to the
arc's own center (`ccy + r*0.18`), matching how `mini_arc_badge` nests its
own number near the arc's center rather than hanging it near the bottom
edge. The season card gained the show's run-years
(`media_labels.show_years_fact` — "2013–2019"/"2013–present"/"2013") and
its own ongoing/ended fact, colored the same green/red as the title card;
`show_status_fact()` was split out of `show_facts()` so the season card
(which already shows its own episode count, not the show-wide total)
could get the same status wording/coloring without a duplicate
season-count line. Comment cards were **not** touched by any of the six
passes — a quote still reads better inside a real floating sheet over a
blurred backdrop, so they keep that older shape (their *header*, though,
was later brought into the same eyebrow/subtitle/title language — see
"Comment card header matches the hero card too" below); the hero card has no
quote-card equivalent to copy.

**Why:** the app already has a polished "art + poster + status + title"
component that ships on the home screen every day — reusing its exact
proportions and slot placement (not just the general idea) means a shared
image reads as "the same app," and any future hero-card polish (new
gradient stops, new pill styling) is one glance away from knowing whether
the share cards should follow. A tall portrait card also left a large dead
gap between the top row (poster/badge/pill) and the bottom text block once
badge+poster moved off the bottom edge; matching the hero card's short,
wide aspect removes that gap by removing the excess height, not by
padding the middle with more content.

Grade badge (title and episode cards, and a season card once the viewer
has graded that season) is a semicircle "bowl" arc,
same geometry as `rating_widget.py`'s `mini_arc_badge`/`_arc_shapes`
(track 180°→360°, progress arc filled to value/100), redrawn flat in
Pillow. No backing plate: legibility comes from a dark halo stroke drawn
under the arc and the number instead (`_grade_badge`'s halo passes), the
same "stroke behind the shape" trick used for all overlay text now that
there's no opaque panel guaranteeing contrast. The progress arc is colored
by score band (`_score_color`, mirroring `compact_rating_chip`'s own
bands, rainbow sweep at 100) rather than a flat accent — see the
sixth-pass note above. It floats over the open backdrop top-right — the
second pass put it just past the poster (`render_hero_card`'s own
progress-ring slot), the poster grew into that space in the third pass so
it moved below the corner pill instead, and the sixth pass removed that
pill entirely, so the badge now owns the whole corner outright rather than
sharing it. Source precedence is
Renar's community average, falling back to TMDB, **never** the viewer's
own personal rating — see `TODO.md`'s "grade with the viewer's own
rating" entry for why that's deliberately deferred rather than folded in
here. The badge always renders (filled or an explicit empty state — dashed
track, em dash, no source mark) rather than disappearing when there's no
score, so the row doesn't visibly lose an element.

TV show cards also carry the same season/episode count and ongoing/ended
(+ end year once ended) facts the title page's own info section shows.
`media_labels.show_facts(data, _)` is the one implementation both read —
`title_view.py`'s `facts_text` and the title share card's `extra_meta`
build from the identical call, so the two can't drift the way two
hand-written copies of "seasons · episodes, Ended (year)" eventually
would. `data` takes any dict carrying `total_seasons`/`total_episodes`/
`show_status`/`last_air_year` (a TMDB details blob or a `LibraryEntryOut`
row), missing fields treated as unknown rather than raising — the library
share button passes the row's own fields straight through and simply gets
a shorter facts line (no `last_air_year` on that lightweight schema, so an
ended show's line has no year suffix).

No-backdrop empty state (unreleased titles routinely have a poster but no
backdrop yet — checked against TMDB directly) went through two designs.
The first centered a large, low-opacity Renar logo mark in the empty
space and looked weak in practice — small and insubstantial against a
big flat dark field. The shipped version instead treats the mark as a
background *texture*: it bleeds off the top-right corner at ~10% opacity
behind a warm off-center accent glow, rather than sitting alone,
centered, at low intensity. `_empty_backdrop(w, h)` is sized off whatever
canvas calls it, so it didn't need touching when the card shrank.

**How to apply:** any further title/episode/season card layout change
should stay in sync with `render_hero_card` rather than drift into its own
lookalike design — if the hero card's gradient stops, pill style, or
poster placement change, `_hero_card` should follow. `_bottom_scrim`'s
default `top_frac`/`max_alpha` are deliberately the same numbers as the
hero card's `LinearGradient` stops/opacity; don't retune one without the
other. `_grade_badge`'s arc math should stay in step with
`rating_widget.py`'s `_arc_shapes` if that ever changes (same 180°→360°
convention, same value/100 fill fraction) even though the two aren't
literally shared code — one is Flet canvas shapes, the other is Pillow.

### Ring badge stroke width scales with size instead of a fixed 3px

`_ring_badge()`'s `stroke_width` is now `max(4, round(size * 0.12))`
instead of a hardcoded `3` shared by every badge size. Within a badge, the
outer (series) ring gets `stroke_width + 1` when `backed` is `False` (the
small row context only) — the hero badge's two rings already read as a
matched pair at its larger size, so only the row badge needed the outer
ring nudged to stop reading as thin next to the inner one.

**Why:** requested directly, twice — first to thicken the hero ring
specifically, then to extend the same treatment to the row-context
badges so the two don't look like different stroke qualities depending on
where they're rendered.

### Episode/season air-status facts get their own color scheme, separate from the show's red/green

The episode share card now carries two independent status facts: the
show's own airing/ended status (`show_status_fact`, next to the show-name
subtitle — already existed on the season card, extended to the episode
card) and the episode's own aired/unaired fact
(`episode_air_status_fact`, a fact line below the title). They're kept
separate rather than merged, since a still-airing show can have plenty of
already-aired episodes and a soon-ending show can still have one unaired
episode queued up — collapsing them into one fact would misreport either
case.

A season was previously reusing the show-level "Airing"/"Ended" wording
for its own status (`season_run_fact`), which was simply wrong — a season
is never itself "ended" the way a cancelled show is; TMDB never marks a
season cancelled, it just has episodes that have or haven't aired yet.
`season_run_fact` now reports three states judged off the season's own
first/last episode dates: `"unaired"` (not started), `"airing"` (mid-run),
`"aired"` (fully out). `episode_air_status_fact` is the simpler two-state
version for a single episode (no mid-run state possible for one date).

Color scheme (`share_palette.py`'s `_GREEN`/`_BLUE`/`_AQUA`): the show's own
ended/ongoing fact keeps its existing red/green pairing (`_RED` really
does mean bad news — a cancelled show). Episode/season aired/airing/
unaired facts are never red — none of those three states is bad news, just
different degrees of "is there anything to watch." Green marks "there's
something to watch right now" (an aired episode, a mid-run/"airing"
season). A new muted blue (`_BLUE`, Gruvbox's own blue accent) marks
"unaired" — scheduled, not here yet, but explicitly not framed as bad
news the way red would. The season's own "aired" state (fully out, no
episodes left coming) needed a *third* color distinct from "airing"'s
green — reusing green there would make a finished season indistinguishable
from a still-airing one by color alone — so it gets a separate aqua
(`_AQUA`, Gruvbox's own aqua accent) instead of falling back to plain dim
gray.

**Why:** requested directly — first to put the show's status on the
episode card, then to fix the season's borrowed "Ended" wording, then
through several rounds of "needs to be colored too" / "what about
airing" / "I want colors for all" until every one of the three season
states (and both episode states) had its own visually distinct color
rather than two of them sharing one.

**How to apply:** any new aired/airing/unaired-shaped status fact should
follow the same rule — every distinct state gets its own color, not a
shared "highlight vs. dim" binary, and red stays reserved for something
that's genuinely bad news (a cancelled/ended show), never for "hasn't
happened yet."

### Not-yet-released badges only appear for the unreleased state, never for "already out"

Movies/shows/seasons/episodes that haven't been released yet now carry a
visible badge everywhere they can be seen — the title page header
(`upcoming_fact()` in `media_labels.py`, rendered as a `countdown_pill`
next to the poster/title), the season header (`season_status_text`, built
from the existing `season_run_fact`), the season's episode-list rows, and
the episode detail page (both reuse `is_future_episode()`/
`format_air_date()`, already used to disable the watched-checkmark, to
also print a colored "Unaired · <date>" label in place of the plain air
date). Previously only the disabled checkmark hinted at this — no visible
label or date anywhere, and movies/whole series had no treatment at all.

Deliberately asymmetric: none of the four levels shows a badge once the
item *has* released — only the movie/season/episode-row/episode-page
badge is conditional on `upcoming_fact()`/`season_run_fact()`'s "unaired"
kind returning non-None. An already-aired season's "Aired" state
(`season_run_fact`'s other two kinds) stays as a share-card-only fact, not
promoted to an on-page label — a badge on every already-released season
would be noise; the useful signal is specifically "this isn't out yet."

Reuses the existing "Upcoming"/"Unaired" translation keys (already
present in every locale, from the Upcoming nav tab and the season share
card's status wording) rather than adding new i18n strings.

Needed a backend addition: `routers/tmdb.py`'s `/tmdb/details` payload
now passes through the raw TMDB `release_date`/`first_air_date` (whichever
applies) as `"release_date"`, alongside the existing derived `"year"` —
the year alone can't distinguish an already-released title from one
premiering later the same year. `LibraryEntryOut`/`TitleOut`'s own
`release_date` field is film-only (`Title.release_date`'s docstring in
`models.py` — TV timing lives in `next_episode_air_date` instead), so the
title page prefers the TMDB detail payload's date when available and
falls back to that film-only field otherwise.

**Why:** backlog item — the watched-checkmark's disabled state was a
"quiet guard," easy to miss, with no date shown anywhere; a user adding an
unreleased title (or browsing to one) had no clear signal it hadn't come
out yet.

**How to apply:** any future not-yet-released surface (e.g. a grid tile)
should reuse `upcoming_fact()`/`is_future_episode()` rather than
re-deriving the date comparison, and stay badge-only-when-unreleased
rather than also badging the released state.

### Every small shape on a share card is drawn supersampled

`share_badges.py`'s `_grade_badge`/`_mini_grade_pill` always drew their
pill onto its own 4x-oversized layer, then resized down with LANCZOS —
the only way to get an anti-aliased edge out of Pillow, which has no
native anti-aliasing on `ellipse()`/`polygon()`/`rounded_rectangle()`.
Every other small hand-drawn shape on a card had been left at native
resolution and read visibly jagged once actually inspected at real size:
the comment card's avatar circle and colored ring (`_draw_avatar`), the
poster/thumbnail's rounded corners (`_poster_tile`), the quote panel's
own corners (`_rounded_panel`), the premium crown/verified seal badge
artwork (`_draw_badge_glyph`), the "seen" checkmark (`_draw_seen_glyph`),
the TMDB source glyph (`_source_glyph`), and the like/dislike triangles
(`_reaction_pill`). All of these now follow the grade badge's own
pattern (2026-08-17).

Three of them (`_draw_badge_glyph`, `_draw_seen_glyph`, the triangle half
of `_reaction_pill`) used to draw straight onto the card's shared
`ImageDraw` — supersampling those meant changing their signature to take
the `canvas` instead, build a small local `RGBA` tile in its own
coordinate space, and `alpha_composite` the downsampled result in at the
right offset, rather than drawing in the canvas's own coordinate space
at 1x. `_rounded_panel` uses 2x rather than 4x — it spans nearly the
whole card, and a full 4x canvas at that size wastes memory for a corner
radius that's already large enough in absolute pixels to look reasonably
smooth even before the fix; every other shape here is small enough
(≈10-70px) that 4x was worth the cost. `_poster_tile`/`_draw_avatar`
supersample only the mask/ring, not the underlying photo — the photo is
already at its own correct resolution via `_fetch_cover`'s own LANCZOS
resize, so re-supersampling it too would just blur it against no benefit.

**Why:** flagged directly ("the profile picture and colored rim is not
quality enough"), then generalized to "make all elements have high
definition" once the avatar fix made the gap against the still-jagged
badge/panel/glyph shapes obvious by comparison.

**How to apply:** any new hand-drawn (non-text, non-photo) shape added to
a share card should draw on its own supersampled tile and downsample with
LANCZOS before compositing, the same pattern every shape in this file now
follows — plain-resolution `ellipse`/`polygon`/`rounded_rectangle` calls
are the wrong default here. Text doesn't need this: Pillow's own text
rendering is already anti-aliased.

### Comment card header matches the hero card too, and the author row gained watch stats

The comment card's own header (what it was commented on) started as a
small "COMMENTED ON" tracked label over a plain poster/still thumbnail and
a show-title/meta text block — a plain list row, not styled like anything
else on the card. Reworked (2026-08-17) to drop that caption entirely and
use `_hero_card`'s own eyebrow/subtitle/title stack instead: a tracked
accent-colored `kind` eyebrow ("Film"/"TV Show"/"TV Show · Episode"), the
show name as a subtitle for an episode comment, and a big title line
(`"3×01 · Episode Name"` for an episode, just the title otherwise) next to
the poster. The poster itself was also wrong for episode comments —
`comments_widget.py`'s episode-page call was passing the episode's own
16:9 still into the card's 2:3 poster tile, which read soft/smeared once
actually compared side by side against the show poster every other card
uses; it now always passes the show's own poster, matching `_hero_card`.

The author row also gained: the comment's own post date; a green "seen"
checkmark (`_draw_seen_glyph` — a plain filled circle, deliberately not
`_draw_badge_glyph`'s scalloped verified-seal shape, so it can't be
mistaken for the account's own verified badge) when the commenter has
actually watched the title/episode; and a small score-banded pill
(`_mini_grade_pill`) showing the commenter's own personal rating if they
graded it. Both come from a new backend field pair
(`seen_by_author`/`author_rating` — see renar-backend's CHANGELOG,
`comments.py`'s `_build_watch_info`), resolved from the commenter's own
library entry/episode-watch row, never another user's or TMDB's rating.
A first version placed the seen glyph immediately next to the date with
only a plain gap, which on a real render looked like the checkmark was
dating the watch to the comment's own posting day — fixed with a thin
vertical divider tick plus a wider gap on both sides, separating "when
this comment was posted" from "the commenter's own watch stats for this
title" as two visually distinct clusters. Deliberately does **not** show
the actual watched-at timestamp (`EpisodeWatch.watched_at`/
`LibraryEntry.last_watched_at` — both exist and are queryable) in place of
the checkmark: asked directly, and the answer was that the card should
only show whether the commenter saw it and what they graded it, not when
they watched it.

The premium/verified badge also moved further from the username (16px gap
→ 26px) — it used to sit close enough to read as part of the name itself.
The like/dislike row (`_reaction_pill`) no longer composites a translucent
tinted chip as a separate layer under an independently-drawn count; the
triangle and the count are now both drawn directly against one shared
vertical center, reading as one mark instead of an icon floating over its
own background panel. The footer now calls `_branding_mark(..., scale=
0.55)` — the same bottom-right logo-over-wordmark mark the title/episode/
season cards end on — instead of the comment card's own separate inline
logo+text footer style, which `_branding_mark` gained a `scale` parameter
specifically to support.

**Why:** requested directly, comparing the comment card's header against
the already-reworked title/episode/season cards side by side — "those
look good, [comment] doesn't." The date/seen ambiguity and badge spacing
were both flagged the same way, against an actual render.

**How to apply:** any further comment-card change should keep checking it
against `_hero_card`'s own layout the same way the six-pass rework above
did for title/episode/season cards — the two are meant to read as the
same design system, not converge by coincidence. If `_branding_mark` or
`_mini_grade_pill`/`_grade_badge`'s shared logic changes, the comment
card inherits it automatically since it calls the same functions rather
than keeping its own copies.

### Custom Lists reorder is up/down `IconButton`s, not drag-and-drop

`views/library/lists_view.py`'s list-detail screen reorders items via a
pair of up/down arrow buttons per row (calling `api.reorder_list_items`
with the whole swapped id order), not `ft.ReorderableListView` or a custom
drag gesture.

**Why:** no drag-reorder pattern exists anywhere else in this codebase to
extend consistently, and introducing one for a single, usually-short list
screen isn't worth the extra interaction paradigm — up/down buttons are
immediately discoverable with no gesture to learn, at the cost of more taps
for a large reorder.

**How to apply:** if a future screen needs the same "manually order a small
curated list" shape, reuse this up/down pattern rather than introducing
drag-and-drop piecemeal; revisit only if a genuinely large, frequently
reordered list makes taps-per-move painful.

### Reviews composer hides silently for non-whitelisted users, no explanatory message

`views/title/reviews_widget.py`'s `build_reviews()` shows the "Write a
review" composer only when `api.me()`'s `can_review` flag is true — a
non-whitelisted user sees the Reviews section (read-only) with no composer
and no "you're not eligible" text anywhere.

**Why:** no existing gated feature in this app explains *why* something is
hidden — the pattern throughout (premium features, admin-only actions) is
silent absence, not a locked/disabled control with an explanation. Reviews
follows the same convention rather than introducing a new one for a single
feature.

**How to apply:** if this changes to an actively-solicited whitelist users
can request (rather than purely admin-granted), that's a product decision
that would also need an explanatory affordance — not just flipping this
one composer's visibility logic.

### Comments: a newest/oldest toggle next to the input, remembered per account

The comment input row has a sort button between the text field and Send.
It switches the thread between newest first (the default) and oldest
first, and the choice is saved per account on the device. Replies stay
oldest first under their parent in both modes.

**Why a toggle button and not a dropdown:** there are two values; one tap
switches, and the icon and tooltip name the current order.

In the Rust app the comments on screen stay until the other order is there. If it can't be loaded, the button and the
saved choice go back to the order shown: a control never says another order than the one below it. The next page asked
for meanwhile waits for the turn to end.

### Reviews have the same like/dislike pills as comments, plus share

`views/title/reactions.py` builds the like and dislike pills and applies a
tap (optimistic count change, rolled back with a message when the request
fails) for both `comments_widget.py` and `reviews_widget.py`. A review's
row also has a share button, which builds the same image card a comment
uses, labelled "Review".

**Why one module:** the two rows behave the same; a second copy would
drift.

### Block and report: one overflow menu, two shared helpers

Someone else's profile (`/user`), comment and review each have an overflow
menu (⋮) with "Report" and a block entry ("Block" on the profile, "Block
author" on a comment or review). Your own content never shows either. The
two actions live in `views/social/`:

- `report_action.py`: `toggle_report` and `report_menu_item`, used by all
  three. The report is a toggle (choosing it again takes it back), flips the
  local `reported_by_me` and repaints from the data already loaded, with no
  refetch. The comment toggle moved here from `comments_widget.py`.
- `block_action.py`: `confirm_block` (dialog, API call, snackbar, error
  handling). On a profile, a confirmed block goes back to the previous
  screen, since the profile is now a 404; in a comment or review thread it
  reloads the thread, since the server drops their content (and the replies
  under it).

Profile → Social → "Blocked users" (`/profile/blocked`,
`views/profile/blocked_users_view.py`) lists them with an inline Unblock
button; unblocking removes the row in place.

**Why a confirmation dialog for Block (and none for Report):** a block is
the one social action with side effects the user can't see coming. It ends
the follows in both directions, and unblocking doesn't bring them back. A
report is a private signal that is undone by tapping it again, so asking
first would only add a step. The dialog is a Cancel / Block decision, the
allowed exception to the X-close rule.

**Why one module per action:** three screens doing the same thing would
drift (wording, error handling, what happens after). **Why different
icons:** `Icons.BLOCK` is the action, `Icons.PERSON_OFF_OUTLINED` the
Blocked users page; two different controls never share an icon.

### Season grade: offered only on a fully watched season

The season header on a show's page has a rate button for the selected
season. It is enabled once every aired episode of the season is watched
(the backend refuses a grade before that), opens the same rating gauge as
a title, and shows the grade once given. Marking the last episode watched
enables it without a reload. The season share card carries the grade.

### Which seasons there are is the catalog's to say (Rust app)

A series may leave a number out, start at its third season or number them by the year, so no season is asked for because
its number comes before or after another. Marking an episode looks for skipped ones only in the earlier seasons the
catalog lists (`earlier_seasons` in `ui/title/src/marks.rs`), and a swipe past the end of a season goes to the next one
listed. An episode's page, which opens without the list, asks for it then and not before: most visits never need it.
Without the list nothing is offered, as a count that leaves seasons out would be wrong. A swipe then tries the number
beside, one request.

**Why no more than 60 seasons:** the server has no call for the episodes of several seasons, so each is a request, and
600 a minute is what it allows a computer. Seasons that are here already, or that the server says are watched whole, are
not asked for and don't count.

**An episode's number doesn't say how far its season is.** Some series number a season on from the one before (13 to 24).
The season a page opens at is the one of the server's `next_season`. Without it, a season is over when as many of its
episodes are watched as it has.

### The season's button counts the episodes that can be marked (Rust app)

"Mark season watched" turns into "Unmark season as watched" when every episode that can be marked is: those that are out,
and those without a day, which the server takes too. As the whole show's button, it doesn't wait for what is to come. It
used to, so in a season still airing it offered to mark what was marked already and did nothing. Before the
first episode is out the button can't be pressed. Unmarking takes the mark off every episode of the season, also off one
whose day was moved to later after it was marked; the server passes over those that have none.

### Library page size is a premium preference kept on the device

Profile has a "Library page size" row (30, 60, 120 or 240 items per
request; 60 by default). Free accounts see it locked and always use 60. A
size saved while premium is kept but ignored after premium lapses.

**Why on the device and not on the server:** it only tunes how this client
pages through `GET /media`; a phone and a desktop can reasonably want
different sizes.

The server enforces the plan's cap itself (60 free, 240 premium) and sends
the size it used in `X-Page-Size`. The library (`api_client.list_media_page`)
judges "there is more" against that size, not the one it asked for, so an
app that still thinks it is premium keeps paging through capped pages
instead of stopping after the first; without the header (an older server)
the asked size is used.

### Share cards can carry the user's own rating

A Profile switch, "My rating on share cards", makes title, episode
and season cards show the user's own grade in place of the community
average. It is off by default, saved per account on the device, and falls
back to the average for anything the user hasn't rated. The badge then
shows the number with no Renar or TMDB mark.

**Why no mark:** those marks say "this is that source's average". A
personal grade under either would misstate where the number comes from.

### Episode grade grid: a whole series' grades at a glance

"Episode grades", under the ratings on a series' page, opens a screen of its own with a column per season and a row per
episode, each cell in the colour of its grade's band with the grade written on it. "Share" on its bar opens the share sheet
with the grid picked, and "Share" on the series' page offers the grid there too. (Rust app: `ui/title/src/grades.rs`, `platform/share/src/grid_card.rs`.
The Flet app only shares the picture, from the season header.)

**Why a labelled button under the ratings:** the grid used to be an icon in the season's row that only shared a picture,
and was easy to miss. The button takes its place.

**Whose grades:** Mine (only for a series of the reader's library), Renar's, where every reader starts, and Metagrades. The
owner chose these three on 2026-12-27: TMDB's grades alone say little beside the mean, so TMDB only votes in it. The choice
is kept on the device for each reader and holds for every series. The metagrades are the mean of the sources that grade the
episode, one vote per source and never the reader's own. So they can differ from the "Overall" of an episode's shared card, which
weighs each source by how many people voted: here a source with few votes must not vanish beside TMDB's thousands. While
a source with a vote is missing or has failed there are no metagrades, because a mean without it would pass for the whole.

**Adding a source:** one entry in `SOURCES` (`ui/title/src/grades/source.rs`) with its name, whether the reader can
pick it, whether it votes, and where its grades come from: a field of the catalog's episodes, or one request for the whole series. The buttons, the picture
and the metagrades take it from there. IMDb is not one: its free data is for non-commercial use only.

**Why it only offers the metagrades:** when more than half the cells are empty and they fill some, a line offers to
change to them. It never changes by itself, or the reader would take one source's grades for another's.

**Rows are places in the season**, not the catalog's episode numbers: some catalogs number a season on from the one
before (62, 63…), which would leave a staircase of empty rows. A cell's own label has the real number.

**The colours** are the grade bands of every other coloured grade in the app, the same in every theme, each with the text
that reads on it (at least 4.5:1, checked by `ui/shared/tests/styles.rs`): `grade-<band>` in the shared stylesheet, which
Explore and the diary use too. In a picture `clearest_on` picks the text.

**The picture's size:** 2160x1200, and the cells shrink to fit until they are 40 pixels high. From there the picture
grows instead (30 seasons still fit; 100 episodes make it about 4,900 pixels tall), so a grade is always written in its
cell. Past 7,400 pixels of grid the cells shrink again, to bound the memory a phone needs.

**Spoilers:** nothing is hidden, because Renar hides no grade or name of an episode the reader hasn't seen anywhere
else, and the server has no setting for it. If it ever does, the rule belongs in `Known::grades` for the grades, and in
the cell's label for the names.

**Why seasons are fetched four at a time:** a long show has dozens of
seasons; one request after another keeps the user waiting, and all at once
would spend a large part of the per-minute request budget in one burst. The columns are there from the start, as long as
the catalog says, and fill in as each season comes.

### Comments and Reviews share one tab strip on the title page, not two stacked sections

`title_view.py`'s `build()` used to render Comments and Reviews as two
back-to-back sections, each with its own list. They now share a
`ft.Tabs`/`ft.TabBar` strip (Comments selected by default) with a single
content `Container` swapped between the two already-built widgets on tab
change — same content-swap shape as `social_view.py`'s Feed/Find/Following
tabs (a `Tabs`+`TabBar` driving a plain `Container`, not a `TabBarView`,
since both live inside `title_view`'s own outer scrolling `body` Column and
don't need their own bounded-height swipe view).

**Why:** two long, independently-scrolling lists competing for the same
page read as a wall of content rather than two distinct things a reader
picks between — comments are the casual reaction thread, reviews are the
considered write-ups, and a tab makes that distinction the primary way of
navigating between them instead of just a section header.

**How to apply:** both `build_comments()`/`build_reviews()` stay built
lazily exactly once per page load (`cached["comments"]`/`cached["reviews"]`)
same as before — only the surrounding tab chrome (`cached["activity_tabs"]`)
is new, also cached so switching tabs across a `build()` rebuild (e.g. after
a status/rating change) doesn't lose the selected tab's widget identity.

### Reviewer badge next to the username, alongside (not instead of) the premium/verified badge

Comments, reviews and profiles now show a small badge (green star,
`branding.reviewer_badge_icon`) next to a whitelisted reviewer's username,
appended *before* `badge_icon`'s existing premium/verified badge in
`username_controls()` rather than replacing it.

**Why:** reviewer-whitelist membership is orthogonal to premium/verified
status — a free account can be a reviewer, a premium account might not be
— so it can't reuse `badge_icon`'s single-badge slot (verified-replaces-
premium) without losing information for a user who is both.

**How to apply:** the icon is `ft.Icons.STAR` — a deliberate choice after
several custom clay-tablet/cuneiform SVG marks were prototyped and shelved
(see `BACKLOG.md`) because they didn't hold up at the badge's actual
14-20px render size. Known tension: `ft.Icons.STAR` is also used
elsewhere for unrelated affordances (`stats_view.py`'s average-rating
stat, `stats_ratings_view.py`'s rating tile), which cuts against the
app-wide "no icon reuse across different affordances" rule — accepted
knowingly for legibility at this size rather than revisited case-by-case.
No embedded SVG asset exists for this badge (unlike the premium/verified
badges); `_badge_image`'s plain-`ft.Icon` fallback is the only rendering,
which is fine since that fallback path is already exercised for missing
assets elsewhere. The backend renders this as `is_reviewer` in every
payload that already carries `flair()` output (comments, reviews, profile,
feed) plus on `UserOut` for the owner's own view — see renar-backend's
design-decisions.md for the batching rationale.

### Testers' sailboat: "First crew", beside the other badges

The closed-test testers get a violet sailboat (`assets/badge_tester.svg`, `branding.tester_badge_icon`) first after
their name, and a line under it on the profile (`views/profile/crew_line.py`). The server sends `is_tester`.

**Why:** Renar means journey and vessel, so the first people aboard are its first crew; "beta tester" would say
nothing once the beta is over. It is a thank-you nobody can earn later, so it is neither a tier of the achievement
badges nor a value of `badge`, which shows one mark and goes when premium lapses. Violet because gold, blue and green
are taken by premium, verified and reviewer, and red means bad news. Checked at 14, 18 and 20 px on light and dark.

### Both legal rows open hosted pages; `--publish` can carry a Cloudflare Access token

Profile → Legal → Terms of Service opens <https://renar.app/terms/>
(`TERMS_OF_SERVICE_URL` in `views/profile/legal_view.py`), like the Privacy
Policy row. The greyed-out "coming soon" row and its translation key are
gone: `legal_link` now always takes a URL. The page is
`landing/terms/index.html`, generated from renar-backend's
`docs/terms-of-service.md` (Spanish law, EU consumer protections kept).

**Why:** Google Play expects terms for an app with accounts and
user-written content, and one code path for both rows is simpler than a
second inert variant. The link ships before the page is deployed, so the
site deploy must come before the next app release (TODO item 25).

`uv run build apk --split --publish` reads two optional keyring entries,
`<host>:cf_access_client_id` and `<host>:cf_access_client_secret`, and sends
them as `CF-Access-Client-Id` / `CF-Access-Client-Secret` on every upload.

**Why:** once prod's admin path sits behind Cloudflare Access
(renar-backend TODO item 30), Cloudflare stops any request without an
identity before the server sees it; a service token is the way a script
passes. Both-or-neither is enforced before the slow build, and a 302/403
answer is reported as "Cloudflare Access blocked the upload" instead of a
page of Cloudflare HTML. The secret is never logged.

## Books (TODO 62–67)

### Books come through the backend, never from Open Library

The app calls `/catalog/*` for books (with `?type=book`) and the book side of `/media/*` only. The backend reads Open
Library and Wikidata, so the client has one host, one cache and no third-party User-Agent. `api_catalog.py` is a mixin
`ApiClient` inherits, so the client module doesn't grow with each catalog feature.

### A book is a book by its work id, not its edition

`views/home/explore_books.py: book_key` keys a book by `("book", title_id)`. Every edition of one work is
the same title for "already in library" and for ratings. The edition is a separate choice (`edition_picker.py`).

### Editions are chosen by id or ISBN, never both

The server refuses an `edition_id` and an `isbn` in one request (422). A scanned or typed ISBN is sent as
`isbn` alone; a list row is sent as `openlibrary_edition_id`. The edition's tag follows the server's
`edition_source`: "Guessed" for the app's guess, "Scanned" for an ISBN, none for a picked edition.

### A book's page never calls TMDB

`title_view` hands a book context to `book_page.py` before it loads anything. The title context carries
`media_type` (set by Library, Home, the diary and Explore), so the book page is chosen without a round trip.

### Page progress saves once

The inline page field saves on Enter or blur, and an unchanged value sends nothing (`book_progress.py`). Home's
quick "+10" and "+25" move the shown page at once and send one request after 600 ms of no taps
(`views/home/quick_pages.py`). Both show the server's entry afterwards.

### Book ↔ screen links: a missing Wikidata is "try later", not an error

A 503 "Wikidata is unavailable" hides the row for that visit, with a DEBUG log and no SnackBar. Any other failure
shows the usual SnackBar. Home asks for a book's links once per session (`book_home_card.py: _LINKS`) and asks again
only after a 503.

### ISBN is checked before it is sent

`isbn_rules.py` verifies the check digit of ISBN-10 and ISBN-13 (hyphens and spaces allowed), so a typo never costs a
request. The backend checks the same rule. `barcode_scanner.py` releases the camera on every exit path. The
camera is the local `flet_barcode_scanner` extension (`flutter_packages/flet_barcode_scanner/`): a Python `Service`
(`BarcodeCamera.scan(texts)`, wrapped by `barcode_scanner.FletScanner`) and a Dart screen on `mobile_scanner`
(EAN-13 only). The Dart side returns the ISBN-13 of
the first 978/979 code, `""` when closed, `"type"` when the reader chose to type it, `"denied"` or `"error:<code>"`. The words on the screen come from the app,
so the native side has no translations. Only Android gets a camera (`is_android(page)`); desktop and web, and a build
without the extension, get `NoScanner` and the ISBN field. The Dart side compiled and ran on the emulator; the scan
on a real phone is still open (TODO 67). A scan can be checked on the emulator too: start it with `-camera-back
virtualscene -virtualscene-poster wall=<picture of an EAN-13>` and turn the virtual camera to the wall (position
-2.057 0.32 3.151, rotation 0 -150 0, over the emulator's gRPC `setPhysicalModel`).

### The ISBN panel opens only when a scan has something to say (2026-12-20)

On a phone, Explore's scan button opens the camera and nothing else. Closing the camera leaves the screen as it was. The
panel under the button (`IsbnEntry.dock`) opens for a code being looked up, a refused or broken camera, or "Type the
ISBN" on the camera screen, and has its own close button at the end of the field (beside it, the button wrapped alone
onto a second line on a phone). The reason for the camera permission is shown on the camera
screen, behind the system's question. The screen is drawn by `scan_frame.dart` and tested with a fake camera in
`test/scan_page_test.dart` (run `flutter test` in a copy of the package: it writes build folders). It is dark in both
themes, since it lies over a dimmed picture; only its accent follows the theme. Flet draws the app with the `material_ui`
package, not with Flutter's own `material.dart`: the two hold separate copies of `Theme`, so a Dart screen of ours must
import `material_ui` to see the app's colors (with the other one the frame was Flutter's default lilac).

### Book covers in Explore are whole and large (2026-12-20)

Covers come in every shape, so a book's card uses `BoxFit.CONTAIN`; film posters are 2:3 and still fill their tile. The
grid's cell ratio (0.46) leaves a 2:3 picture area after the title, author and buttons. A 120 px column is 360 real
pixels on a phone, so films ask for `w342` and books for `w500`: Open Library has covers about 40, 180 and 500 px wide,
and only the last is wide enough.

## Rendered desktop tests of the updater (TODO 77)

### The test seams live in the test launcher, not in the app

`tests/rendered/app_launcher.py` starts the real `main` and patches the update seams before the updater modules are
imported: the release target, the update HTTP client, the download client, the release key, the first-check delay and
the clock. Nothing in `src/` is changed for the tests. The fake forges (`fake_forge.py`) answer the real GitHub and GitLab
addresses through an in-process `httpx.MockTransport`, so no socket is opened and no request leaves the machine.

### The user's data is never read or written

Flet's `SharedPreferences` lives in the roaming profile (`%APPDATA%\Breren\Renar\shared_preferences.json`), and the
Flutter client keeps its storage paths out of reach of environment variables. So the launcher replaces
`SharedPreferences`, `StoragePaths` and secure storage with scratch-folder stand-ins. The test run verified that the
user's preference file keeps its size and modification time.

### The window is nearly transparent, not hidden

Three ways to keep the window out of sight were tried on Windows:

- moving it off screen stops Flutter painting, so `PrintWindow` returns a stale or blank frame;
- `DwmSetWindowAttribute(DWMWA_CLOAK)` is refused for a window owned by another process;
- launching the Flet client on a separate desktop did not put its window there.

What works is a layered window at alpha 1 of 255, kept out of the taskbar. Flutter keeps painting it, and nothing is
visible. Alpha 0 also stops the repaints, so frames came back mixed. After each theme switch the launcher also resizes
the window by one pixel and back, so the whole surface is redrawn.

### Captures are of the client area, settled, and cropped to the Updates block

The window frame changes with focus and with the real mouse pointer (a hovered close button turns red), so the captures
take the client area only. A capture is taken once three frames in a row match. Settings captures are cropped to the
Updates block; the author block below it is left out so no personal detail is baselined. Banner captures are the whole
client area with the Profile scrolled to the top, which shows only the fake account.

### Pixel comparison

A pixel counts as different when its luminance differs by more than 32 steps, and a capture matches when at most 2% of
its pixels differ. The differences seen with the anti-aliasing and the repaints were under 64 steps; a stale theme shows
far more.

### Machine-independent text

The app runs with `TZ=UTC0`, so "Checked at HH:MM" reads the same on every machine. The updater's clock is pinned.

### Baselines are reviewed by eye

Every PNG under `tests/rendered/baselines/` was looked at before it was accepted. A run that fails writes its capture to
`RENDERED_ACTUAL_DIR` when that variable is set, for review. Refresh the baselines only with `UPDATE_SNAPSHOTS=1`.

### The "not installed" notice has its own app start

The notice is read once when the app starts, from `last-install.json`, so `test_update_after_failed_install.py` starts
its own process with the marker in place.


## Title ids and the supplier-neutral catalog (TODO 78)

### The app names every title by its Renar id

The backend answers with Renar's title id (`title_id`) for films, series and books, and with its own `/images/...`
picture URLs. The supplier's own ids (TMDB ids, Open Library work and edition ids) and supplier-named routes and fields
are gone from the API (renar-backend item 85, no backward compatibility before 1.0), so the app keeps none of them: a
title in a session store, a view, a list or a cache key is its `title_id`.

### The vocabulary is converted at one edge

The catalog says `id` and `type` (`film`, `series`, `book`); the stored media types are `film`, `tv_show`, `book`. The
conversion lives in `api_catalog.py` (`catalog_type`, `_title`) and nowhere else, so a view never sees `series`
and the catalog never sees `tv_show`.

### Pictures come from Renar, and only a title's poster or backdrop is resized

`ApiClient.poster_src` prefixes the base URL to a `/images/...` path. A `size` replaces the size of a title's poster or
backdrop (the only pictures with several sizes on the backend); a person's photo, a still or an artwork keeps the size
the backend gave it. The app never builds a supplier image URL.

### The supplier is named only where it is credited

The attribution page (Legal) and the score-source marks on rating badges and share cards name TMDB, because TMDB's terms
ask for its credit where its data is shown. Nothing else in the app names a supplier: `tests/test_no_supplier_names.py`
scans the syntax tree of every module and fails on a supplier name in code outside those files.

### A book page makes no film or series call (decided 2026-12-11)

Opening a book asks only for the book (`/catalog/{id}`) and its screen adaptations (`/catalog/{id}/adaptations`): no
seasons, credits or artwork. The backend may fetch a linked film's or series' details once to fill its "On screen" card,
then serves them from its cache; that is the card's own data, not a film call from the book page.

## Readable username colours

### A premium name colour is moved in lightness, never refused or hidden

A premium user picks any hex for `name_color` (the palette is a suggested list). Drawn as-is, a colour can vanish into
its backdrop: `#3F51B5` is 1.7:1 on the dark theme's card. `branding.name_contrast.readable_name_color` keeps the hue and
saturation and moves only the HLS lightness, toward white on a dark backdrop and toward black on a light one, in steps of
1/255, until the contrast is at least 4.5:1 (WCAG relative luminance) on the rounded 8-bit colour. A colour already that
readable is returned unchanged. Pure black or white always reaches 4.5:1 on the side it moves to, so the search always
ends.

### The backdrop is the hardest one the name can sit on, not a guess

Text is checked against one backdrop per brightness, chosen so that every real surface of that brightness is no harder:
the lightest dark surface (`app_backdrop(False)`), or the darkest light one (`app_backdrop(True)`). A colour that reads
on the hardest surface reads on every easier one, because contrast only grows as the surface moves away from the text's
side. The candidates are every explicit surface of every built-in theme (page and card roles) plus the Material 3 tonal
surfaces Flet derives for seed-only and custom themes (dark tones 6 to 24, light tones 87 to 100). Those tones are the
Material 3 tone table; the rendered colour is not reproduced locally, so the bound assumes Flet's tonal surfaces stay in
that range. A rendered check on a theme that departs from it would show it.

- Profile headers with a background image sit under a 60% black scrim: the lightest possible result is a white image
  under it, `#666666` (`SCRIM_BACKDROP`). `header_backdrop(user, api)` is the one answer both the header and its names
  use, so a header that shows no image is read on the app surface, not the scrim.
- Share cards paint a fixed opaque sheet (`#282828`), so their name is read on that sheet, whatever the app theme is.

### A theme switch re-reads the name

`username_controls` takes `page` (a required keyword) and registers the name's colour with `follow_theme`, so a switch
between dark and light re-reads it through `_refresh_followers`, like the logos. Without that, a name built under the
dark theme would keep its dark-theme colour after `themed_view` keeps the screen alive.

### The halo stays a separate decision

`needs_halo` still decides the soft glow for neutral colours (a swatch-border and ring concern with six other callers).
The glow is decoration; the contrast fix does not depend on it.

## Start-up colours on Android (TODO 60)

### Screens that follow the OS name a splash style with a night version

Android draws the system splash from the style named last (`setSplashScreenTheme`) before any app code runs. Signed
out, with no theme chosen, the app follows the OS, and up to 0.29.0 it named the fixed style of the look on show:
`renar_splash_gruvbox_light` on a light OS, `renar_splash_gruvbox` on a dark one. After the OS switched between light
and dark, the next cold start therefore showed about 0.75 s of the other look before the app took over (seen on the
API 34 AVD on 2026-12-22, in both directions).

Those screens now name `renar_splash_follow_os` (`FOLLOW_OS_STYLE` in `branding/system_splash.py`). It is Gruvbox light
in `res/values/` and Gruvbox in `res/values-night/`, both written by `branding-tools/gen_splash_theme_android.py`, so
Android resolves it against the OS mode at launch. `show_theme` sends it whenever `page._renar_follows_os` is set,
`match_signed_out_theme` sends it when only the following changed, and the boot screen's `kSignedOutLight` /
`kSignedOutDark` name it too (`launcher.py` `_stamp_boot_screen`), so no part of the start pins the last run's look.
A built-in theme's style has no night version: its splash is by the theme's brightness, not the OS's.

### The status bar takes the page's colour, with the icons by brightness, and no framework scrim

Measured on the AVD (API 34), a transparent status bar that is not contrast-checked is drawn at 0.75 times the page
colour, so the boot screen's bar read darker than its page on every theme (the cause of the 0.75 factor is not
confirmed; the fix does not depend on it) (Gruvbox light `#bab393` over `#f9efc4`). The fix sets the
bar to the page colour in three places: the generated splash styles (`statusBarColor`, `windowLightStatusBar`,
`enforceStatusBarContrast=false`, from THEMES in `branding/system_splash.py`), the plugin's `paintWindow` (the same
attributes on the activity window), and the boot screen's own `AnnotatedRegion<SystemUiOverlayStyle>`.

The boot screen names the navigation bar as well (the look's page colour), since 0.30.0 still showed a black strip
under it while the app loaded.

From the first page on, each theme carries its own bars (`branding/system_bars.py`, set in `paint_theme_slots`). Without
it the navigation bar, which nobody named, stayed black. `paintWindow` sets the icon brightness through
`WindowInsetsControllerCompat`, as Flutter does. The platform's own `setSystemBarsAppearance`, used before, outranks
that helper for good, so in a light theme the barcode camera kept dark icons over a dark picture.

### The first page state carries the cached theme, so Flutter's default never paints

Flet's `before_main` hook runs while the client registers, after the platform and brightness are known and before the
first page state goes out. `paint_before_first_state` (branding/themes.py) sends the cached theme there. Before, the
theme came in a later update, and the first route painted Flutter's own default theme for one frame: `#111111` in OS
dark and `#ffffff` in OS light. The activity window was never the source: it already had the theme's colour.

### A named accent is cached as the boot screen's grey

Midnight's accent is a named colour, which Dart can't paint. The start-up cache used to drop the whole entry for such a
theme, so the next cold start had no cache and painted the signed-out look (Gruvbox soft or light) until the saved
theme arrived. The cache now keeps the background and stores the neutral grey the boot screen paints for a theme with
no hex accent (`#757575` light, `#bdbdbd` dark).

### The boot screen's guess is not painted again

Flet's boot overlay can build the boot screen a second time before the first screen is up (the trace shows a second
`RenarBootScreen` state about 80 ms after the first one read the saved look). The new state started from the OS's
signed-out guess (Gruvbox light on a light OS, Gruvbox soft on a dark one) and painted it for the frames its own
preferences read took: one frame of Gruvbox light in 2 of 10 pre-fix custom-light starts (two builds) (`initState` then the guess
drawn 28 ms before the saved look), and the guess also repainted the window's splash style. Now the process keeps the
look it last read (`lastReadBootLook` in `boot_saved_look.dart`), a screen built again starts from it, and only a look
that was read paints the window. The boot screen's first state can still show the guess until its first read ends; no
such frame appeared in 40 cold starts after the fix (the matrix in the next paragraph).

Some frames of the earlier matrix were another app's: a Gruvbox-coloured launch screen of another app on the shared
phone. The matrix now starts from the launcher and checks that Renar is the foreground activity after each start, so a
frame of another app cannot count as Renar's. On the fixed build, 40 cold starts (default, Gruvbox hard, Midnight and a
light custom theme, 5 each in OS dark and OS light) showed no frame off the theme's background from launch to Home.

The first-read case is now closed by construction: until a saved look is read, the boot screen paints nothing of its
own (a transparent scaffold, so the window shows through), and no OS guess reaches the window. A screen built before the
first read is the only one that waits for the read to end.

Phase 2 check, on that build: 40 cold starts (default, Gruvbox hard, Midnight and a light custom theme, 5 each in OS dark
and OS light) with every page-margin frame off the theme's background: none, after the launcher and the Android splash.
Two starts (default dark 3 and Gruvbox hard light 2) each had one black frame, while another emulator was
running on the same host; both were re-run and the re-runs were clean. A clean-install first launch (no saved theme) shows the signed-out look
for the OS, Gruvbox light on a light OS, with no off-theme frame.

Still open (TODO 60 (a)): the light-to-light status-bar switch was not captured with the app in front; the owner's
OS-dark Midnight case, about 1 s of Gruvbox soft's `#272727` in 1 of 3 starts on an earlier build, was not reproduced
(15 pre-fix and 10 fixed-build starts, plus 5 more here) and its cause is not known.

## Window tests of the Windows program (2026-12-28)

### The program itself is pressed, not its components

The app closed when a reader saved a new username, while more than 700 unit tests passed. The main thread of a Windows
program has a small stack, and a save with one piece of work inside another filled it: something no test of a component
can see, because a test runs on a thread of its own with a stack of its own. So `rust/window-tests/` starts the program
and presses it. The copy it starts has 1 MB of stack, what Windows gives a program that asks for nothing, and an eighth
of what ours ships with: work that needs more and more of it fails there first. Half was tried, and the old fault passed. What was saved is asked of the server and never read off the screen, which shows a change before it is stored.

### The program takes a test's word only in a debug build

`platform/vault/src/rehearsal.rs` is the only place that reads what a test says: a server on this computer, and a folder
for everything the app keeps. Settings, cache, the credentials' names, the check for a second copy, and the dialogs that
open or save a file all ask it. In a release build it has no code and no variable names: `scripts/ci.sh` runs its test in
the release profile, and `packaging/release_env.py` refuses an artifact that holds the names.

### The windows are on a desktop of their own

Windows can hold several desktops and shows one. The tests make another (`window_desktop.py`) and start the program there,
so its window is drawn and lives as any other, but can't come on the screen, into the taskbar or Alt+Tab, or take the
keyboard. Tried first and dropped: a window the program itself cloaked. It was out of sight, but WebView2 took the
keyboard from whoever was typing each time one started. A hidden or minimised window stops its page.

### A missing server fails the check

It would be easy to skip the group where there is no `renar-backend`, and then nobody notices that it no longer runs.
Only GitHub's runners leave it out, and `scripts/ci.sh` writes that in its results.

## Beyond films, series and books (product direction, open)

Talked through on 2026-12-15; nothing is built and nothing is planned in TODO.md yet.

- **One app to open.** The owner wants Renar to grow into the one app where a life is logged (concerts and museums
  are already B3/B4; training was the case discussed), not a set of separate apps. Renar keeps its name: renaming the
  media part felt like a step back, and the name already means "the log of a life" (see
  [name-and-mark.md](name-and-mark.md)). Focused marketing still argues for adding one domain at a time.
- **The app's shape stays.** Rejected in the mock-ups: a central "+ Log" button, moving or replacing the bottom tabs,
  and a new look. A new domain must fit the current Home (Continue hero, "Also in progress", See full library) and
  Library tabs. Showing training only as a Home card was not convincing either.
- **Proposal waiting for the owner's verdict: a training plan works like a series.** Library gets a Training tab with
  the same status chips; a plan's page is a show's page (Status, Rate, Restart for Rewatch, cycles as seasons,
  sessions as the episode grid); a session's page is an episode's page (check, Rate as "how it felt", date ✎,
  Where? as the gym) with its sets typed in place, the only new editor. On a training day the plan is the Continue
  card with "Log session". Today `MediaType` is only film, tv_show and book, so this needs
  a new type and backend tables.
- **Sign in with Renar.** If separate apps ever share the account, the Renar backend acts as the OAuth/OIDC identity
  provider; splitting auth into its own service is not needed for that.
- **A "your own renar" generator** (each person's mark drawn from their own life) was judged a gimmick for now.

### Changing the email asks for the password, and then one code (Rust app)

Saving another address in Edit profile first opens a dialog that asks for the
password, and for the authenticator's code when the account has one, and says
which address the code will go to. Then the code's screen opens by itself and
names that address. Correcting an address that was never confirmed asks for the
same when signed in; after a refused sign-in the password is already known.
(`ui/profile/src/edit/proof.rs`, `ui/auth/src/confirm/edit.rs`.)

**Why:** the first code used to go to the current address and only the second to
the new one. The app said "a new code has been sent" and not where, so whoever
couldn't read the old address waited for a letter that never came, and could
never change it. The password proves more than an old mailbox does, and a phone
left unlocked is no longer enough to begin the change.

### Leaked episodes count as out only for accounts that ask for them (Rust app)

"Leaked episodes" is a setting of the account, off by default. With it off the server says nothing of a leak, so the app
has nothing to hide. With it on, an episode that got out before its air date is treated as one that aired. In the app one
question decides it, `is_to_come` in `ui/watch/src/dates.rs`, and everything that marks episodes asks it: the check, the
season, the whole show, and the offer to mark the earlier ones. `is_leaked` beside it only chooses the label.

- **The label** is "Leaked" with the official date, in the theme's purple. Yellow stays for "Unaired": one can be watched
  and the other can't, and no two states share a colour. Over a picture it is a fixed light purple, because a light theme's
  own doesn't read there, and on Home's large card it has a dark ground too. It goes away on the official date
  of the reader's own clock, whatever the server still sends; an episode with `leaked_at` is never locked. On Home's rows it has a line of its own, because on a phone the episode's name would push it out of the one above.
- **A season that hasn't begun** loses its "Unaired" line once one of its episodes leaked. There is something to watch, and
  every episode says its own day.
- **Shared pictures** go by the official date (`air_of` in `ui/title/src/share.rs`), so they say "Unaired".
- **An older server** sends no `shows_leaks`; the switch then isn't drawn, since it could do nothing.

**Why:** official dates are what most people expect, and showing leaks to everybody could read as encouraging piracy, which
app stores forbid. Whoever does watch early couldn't mark it until the air date.

### The badges of leaked episodes are drawn as time, not as leaks (Rust app)

Time Traveller is a clock whose hands went back along a spiral; Fresh from the Future is a parcel with a clock on it,
still steaming, that has just come through a ring of light. Their small signs are a rewind and a parcel. Neither shows
anything leaking, and both are original drawings, with no film in them. Their texts don't say "leaked" in any language
either: everybody sees the badges of a profile, while the label and the setting are the reader's own.
