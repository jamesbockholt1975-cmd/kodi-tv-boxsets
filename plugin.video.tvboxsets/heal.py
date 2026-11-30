# -*- coding: utf-8 -*-
# SPDX-License-Identifier: GPL-2.0-or-later
"""Follow renames in Kodi's library.

Boxsets store their items by title and year, so renaming a show or movie in Kodi's library would leave the
boxset pointing at a title that no longer exists. The service remembers each boxset item's library id and
unique ids (IMDb, TMDb, TVDb...) in `known-items.json`. When a saved title no longer matches anything but its
remembered item is still in the library under a new name, the boxset entry is renamed to match: in the
boxset's items, its manual order, its left-out list and its watch order.
"""

import json
import os

import library
import store
import watchorder
from library import media_of, ref_for
from store import show_key

KNOWN_FILE = os.path.join(store.DATA_DIR, "known-items.json")


def _id_of(item, media):
    return item.get("movieid") if media == "movie" else item.get("tvshowid")


def _record(item, media):
    ids = {k: str(v) for k, v in (item.get("uniqueid") or {}).items() if v}
    return {"m": media, "id": _id_of(item, media), "u": ids}


def _same(rec, item):
    """Is this library item the one recorded? Unique ids decide when both have them, else the library id."""
    have = {k: str(v) for k, v in (item.get("uniqueid") or {}).items() if v}
    if rec.get("u") and have:
        return any(have.get(k) == v for k, v in rec["u"].items())
    return rec.get("id") is not None and rec.get("id") == _id_of(item, rec["m"])


def _locate(rec, lib):
    items = lib.movies if rec["m"] == "movie" else lib.shows
    same_id = [i for i in items if _id_of(i, rec["m"]) == rec.get("id") and _same(rec, i)]
    if same_id:
        return same_id[0]
    if rec.get("u"):  # removed and scanned again: new library id, same IMDb/TMDb/TVDb id
        hits = [i for i in items if _same(rec, i)]
        if len(hits) == 1:
            return hits[0]
    return None


def refs_of(bs):
    """Every stored title in a boxset (items, order, left-out items, watch order), as plain refs."""
    for name in ("shows", "order", "excluded"):
        for ref in bs.get(name) or []:
            yield ref
    for entry in bs.get("watch") or []:
        yield watchorder.base_ref(entry)


def _dedupe(refs):
    seen, out = set(), []
    for ref in refs:
        if show_key(ref) not in seen:
            seen.add(show_key(ref))
            out.append(ref)
    return out


def rename(bs, old_key, new_ref):
    """Point every stored copy of `old_key` in the boxset at `new_ref` (keeping watch order seasons/ranges)."""
    def fix(ref):
        if show_key(ref) == old_key:
            ref["title"], ref["year"] = new_ref["title"], new_ref.get("year", 0) or 0
    for name in ("shows", "order", "excluded"):
        if bs.get(name):
            for ref in bs[name]:
                fix(ref)
            bs[name] = _dedupe(bs[name])
    for entry in bs.get("watch") or []:
        if show_key(watchorder.base_ref(entry)) == old_key:
            entry["title"], entry["year"] = new_ref["title"], new_ref.get("year", 0) or 0


def _load_known():
    try:
        with open(KNOWN_FILE, encoding="utf-8") as handle:
            known = json.load(handle)
        return known if isinstance(known, dict) else {}
    except (OSError, ValueError):
        return {}


def run(lib=None):
    """Learn ids of boxset items and follow renames. Returns [(boxset, old title, new title)] renamed."""
    data = store.load()
    if not data:
        return []
    lib = lib or library.Library(light=True)
    if not (lib.shows or lib.movies):
        return []  # library empty or offline: learn nothing, change nothing
    known = _load_known()
    fresh, renamed = {}, []
    for bs in data.values():
        for ref in list(refs_of(bs)):
            key, media = show_key(ref), media_of(ref)
            if key in fresh:
                continue
            item = lib.find(ref)
            if item:
                fresh[key] = _record(item, media)
                continue
            rec = known.get(key)
            if not rec or rec.get("m") != media:
                continue
            item = _locate(rec, lib)
            if not item:
                fresh[key] = rec  # not in the library right now: keep what we know for later
                continue
            new_ref = ref_for(item, media)
            if show_key(new_ref) == key:
                continue
            old_title = ref["title"]  # `ref` itself is renamed below
            for other in data.values():
                if any(show_key(r) == key for r in refs_of(other)):
                    rename(other, key, new_ref)
                    renamed.append((other["name"], old_title, new_ref["title"]))
            fresh[show_key(new_ref)] = _record(item, media)
    if renamed:
        store.save(data)
    if fresh != known:
        os.makedirs(store.DATA_DIR, exist_ok=True)
        tmp = KNOWN_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as handle:
            json.dump(fresh, handle, ensure_ascii=False, sort_keys=True)
        os.replace(tmp, KNOWN_FILE)
    for name, old, new in renamed:
        store.dlog("followed a library rename in '{}': '{}' -> '{}'".format(name, old, new))
    return renamed
