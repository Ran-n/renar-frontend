[//]: # ( ---------------------------------------------------------------------- )
[//]: # (+ Authors: 	Ran# <ran.hash@proton.me> )
[//]: # (+ Created: 	2026/07/09 08:00:53.945793 )
[//]: # (+ Revised: 	2026/07/09 08:00:53.945793 )
[//]: # ( ---------------------------------------------------------------------- )

# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Added

- Localization: English, Galego, Português, Español, Esperanto, with a
  language picker in the profile view (`i18n.py`, `translations.py`)
- `uv run app` / `uv run web` launcher entry points that read the serve
  port from `XOUTAIM_FRONTEND_PORT` (`.env`) instead of a random free port
- `.env.example` documenting `XOUTAIM_FRONTEND_PORT` and `XOUTAIM_API_URL`
- Episode detail page (still image, synopsis, guest cast, comments),
  browsable even for shows not yet in the library
- Shared comment threads (title and episode pages) with likes
- Shared 1-10 slider rating dialog for shows/films and individual episodes
- Chunked/lazy list rendering so posters load on scroll instead of all at
  once on first paint
- Shared horizontally scrolling cast/crew and guest-star row component
- Shared status filter chip bar (library and upcoming views)
- On-disk poster/avatar cache (`api_client.py`), so a cold start no longer
  re-downloads images already fetched in a previous run
- Bulk episode watched/unwatched toggling and rewatch tracking, per-title
  and per-episode ratings, and comment thread endpoints in `ApiClient`

### Changed

- Reworked library, title, episode, stats, social, and profile views to
  share the new UI components instead of duplicating layout code
