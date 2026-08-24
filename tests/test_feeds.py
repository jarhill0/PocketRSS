"""
Regression test for GH issue #2 (jarhill0/PocketRSS):

    KeyError: 'published_parsed'

`time_from()` in feeds.py already falls back from `published_parsed` to
`updated_parsed` for feed entries that lack the former, but still crashes
with `KeyError: 'updated_parsed'` if a feed entry has *neither* field --
which can happen for malformed feeds or entries with unparseable dates
(feedparser omits the *_parsed key entirely when it can't parse a date).

This also verifies get_new_items() (the function whose traceback is
shown in #2) doesn't crash and doesn't lose track of other, dateable
entries when one entry in a feed has no usable date at all.
"""

from unittest.mock import patch

from feedparser import FeedParserDict

from pocketrss import feeds


def test_time_from_returns_none_when_no_date_fields_present():
    """A post with neither published_parsed nor updated_parsed must not
    raise KeyError; there's simply no date information to extract."""
    assert feeds.time_from({}) is None


def test_time_from_prefers_published_over_updated():
    published = (2020, 1, 1, 0, 0, 0, 0, 0, 0)
    updated = (2021, 1, 1, 0, 0, 0, 0, 0, 0)
    post = {"published_parsed": published, "updated_parsed": updated}
    from time import mktime

    assert feeds.time_from(post) == int(mktime(published))


def test_time_from_falls_back_to_updated_parsed():
    updated = (2021, 1, 1, 0, 0, 0, 0, 0, 0)
    post = {"updated_parsed": updated}
    from time import mktime

    assert feeds.time_from(post) == int(mktime(updated))


def test_get_new_items_skips_undateable_entry_without_crashing():
    """A feed entry with no date info should be skipped, not crash the
    whole run or prevent other, dateable entries from being processed."""
    dated_entry = FeedParserDict(
        {
            "link": "http://example.com/dated",
            "published_parsed": (2022, 1, 1, 0, 0, 0, 0, 0, 0),
            "tags": [],
        }
    )
    undateable_entry = FeedParserDict(
        {
            "link": "http://example.com/undateable",
            "tags": [],
            # No published_parsed or updated_parsed at all.
        }
    )

    fake_feed = FeedParserDict(
        {
            "feed": FeedParserDict({"title": "Example Feed"}),
            "entries": [dated_entry, undateable_entry],
        }
    )

    with patch.object(feeds, "get_feeds", return_value=["http://example.com/feed"]), \
         patch.object(feeds, "get_recent_posts", return_value={}), \
         patch.object(feeds, "update_recent_posts") as mock_update, \
         patch.object(feeds, "parse", return_value=fake_feed):
        # Must not raise KeyError.
        items = list(feeds.get_new_items(limit=20))

    urls = [item["url"] for item in items]
    assert "http://example.com/dated" in urls
    assert "http://example.com/undateable" not in urls
    mock_update.assert_called_once()
