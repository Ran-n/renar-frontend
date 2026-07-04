"""Per-media-type status wording (a book is 'read', not 'watched')."""

_DEFAULT = {
    "want_to_watch": "Want to watch",
    "watching": "Watching",
    "completed": "Completed",
    "dropped": "Dropped",
}

_BY_TYPE = {
    "book": {
        "want_to_watch": "Want to read",
        "watching": "Reading",
        "completed": "Finished",
        "dropped": "Dropped",
    },
    "youtube": {
        "want_to_watch": "Want to watch",
        "watching": "Watching",
        "completed": "Watched",
        "dropped": "Dropped",
    },
}

STATUS_VALUES = ["want_to_watch", "watching", "completed", "dropped"]


def status_label(media_type: str | None, status: str) -> str:
    return _BY_TYPE.get(media_type or "", _DEFAULT).get(status, status)


def status_options(media_type: str | None, include_dropped: bool = True) -> list[tuple[str, str]]:
    values = STATUS_VALUES if include_dropped else STATUS_VALUES[:-1]
    return [(v, status_label(media_type, v)) for v in values]
