#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-or-later
"""Feature tests for the TV Boxsets add-on, run against stand-in Kodi modules.

Usage:  python3 tests/run_tests.py

Nothing here talks to a real Kodi: tests/kodi_mocks/ fakes the `xbmc*` modules and
everything happens in a throw-away temp folder. It checks the add-on's logic
(views, storage, backups, skin patching); it cannot check how Kodi renders anything.
"""
import atexit
import glob
import os
import shutil
import sys
import tempfile


HERE = os.path.dirname(os.path.abspath(__file__))
ADDON = os.path.abspath(os.path.join(HERE, "..", "plugin.video.tvboxsets"))

ROOT = tempfile.mkdtemp(prefix="tvboxsets-test-")
atexit.register(shutil.rmtree, ROOT, True)
os.environ["TVB_TEST_ROOT"] = ROOT
for d in ("home/addons", "xbmc/addons/skin.estuary/xml", "xbmc/addons/skin.estuary/media",
          "profile/addon_data/skin.estuary", "temp", "log"):
    os.makedirs(os.path.join(ROOT, d))
shutil.copy(os.path.join(HERE, "fixtures", "Home.xml"),
            os.path.join(ROOT, "xbmc/addons/skin.estuary/xml/Home.xml"))
for _name in os.listdir(os.path.join(HERE, "fixtures", "xml")):  # tiny stand-ins for the view files
    shutil.copy(os.path.join(HERE, "fixtures", "xml", _name), os.path.join(ROOT, "xbmc/addons/skin.estuary/xml", _name))
os.environ["TVB_ADDON_PATH"] = ADDON + os.sep
with open(os.path.join(ROOT, "xbmc/addons/skin.estuary/addon.xml"), "w") as f:
    f.write('<addon id="skin.estuary" version="6.0.0" name="Estuary" provider-name="x"><requires/></addon>')
with open(os.path.join(ROOT, "xbmc/addons/skin.estuary/media/Textures.xbt"), "w") as f:
    f.write("x")
with open(os.path.join(ROOT, "profile/addon_data/skin.estuary/settings.xml"), "w") as f:
    f.write('<settings><setting id="home_no_tvshows_categories_widget">false</setting></settings>')
os.chdir(ROOT)

sys.path[:0] = [os.path.join(HERE, "kodi_mocks"), ADDON]
sys.argv = ["plugin://plugin.video.tvboxsets/", "1", ""]

import json  # noqa: E402
import xbmc, xbmcaddon, xbmcgui, xbmcplugin, store, skinpatch, diagnostics  # noqa: E402
import library, ctxutil, badges, service, tagsync, labelimg, skinpatch  # noqa: E402
import main  # noqa: E402

D = xbmcgui.Dialog
CHECKS = [0, 0]


def ok(cond, msg):
    CHECKS[0] += 1
    print(("PASS " if cond else "FAIL ") + msg)
    if not cond:
        CHECKS[1] += 1
        sys.exit("Test failed: " + msg)


def nomod(data):
    return {k: {kk: vv for kk, vv in v.items() if kk != "modified"} for k, v in data.items()}


def run(query, skin="skin.estuary"):
    xbmcplugin.ITEMS.clear(); xbmc.SKIN = skin; xbmc.BUILTINS.clear(); D.Q.clear(); D.LOG.clear()
    main.router(query)
    return list(xbmcplugin.ITEMS)


def runq(query, **scripted):
    xbmcplugin.ITEMS.clear(); xbmc.BUILTINS.clear(); D.LOG.clear()
    D.Q.clear(); D.Q.update({k: list(v) for k, v in scripted.items()})
    main.router(query)
    return list(xbmcplugin.ITEMS)


xbmc.LIB = [
    {"tvshowid": 1, "title": "Alpha", "year": 2010, "art": {"poster": "pA", "fanart": "fA"},
     "episode": 10, "watchedepisodes": 4, "plot": "a", "genre": ["Drama"], "studio": ["HBO"], "tag": ["Franchise"]},
    {"tvshowid": 2, "title": "Beta", "year": 2015, "art": {"poster": "pB"},
     "episode": 8, "watchedepisodes": 8, "plot": "b", "genre": ["Comedy"], "studio": ["HBO"], "tag": []},
    {"tvshowid": 3, "title": "Gamma", "year": 2020, "art": {"poster": "pG", "fanart": "fG"},
     "episode": 5, "watchedepisodes": 0, "plot": "g", "genre": ["Drama", "Sci-Fi"], "studio": ["BBC"], "tag": ["Franchise"]},
]
store.save({"b1": {"name": "Saga", "shows": [
    {"title": "Gamma", "year": 2020}, {"title": "Alpha", "year": 2010},
    {"title": "Beta", "year": 2014}, {"title": "Zeta", "year": 1999}],
    "poster": "", "fanart": ""}})  # Beta's year differs (fuzzy match); Zeta isn't in the library
store.save(store.load())          # second save creates today's automatic backup

print("== root view: progress, missing, tools")
items = run("")
tile = [i for i in items if i[0].label == "Saga"][0][0]
ok(tile.props["TotalEpisodes"] == "23" and tile.props["WatchedEpisodes"] == "12", "tile progress 12/23")
ok("1 not currently" in tile.tag.d["Plot"], "tile plot mentions the missing show")
labels = [i[0].label for i in items]
ok(labels == ["Saga"], "boxset list shows only boxsets (no Create/Tools/setup rows): %s" % labels)
menu_labels = [l for l, _ in main.menu_entries()]
ok(all(any(k in l for l in menu_labels) for k in ("Create new boxset", "Create new smart", "Add 'Boxsets' to the home screen", "Export a backup", "Import a backup", "Restore an automatic", "from Kodi tags", "to Kodi tags", "Refresh the home screen rows", "diagnostics")),
   "everything that used to be a row is in the Boxsets menu")
ok(all(any(k in c[0] for c in tile.ctx) for k in (
    "Play next unwatched", "artwork", "order", "Smart rules", "Mark everything as watched", "Add movies", "Kodi tags", "Boxsets menu")),
   "tile context menu has play/artwork/order/smart/mark/movies/tags and the Boxsets menu")
ok(not [1 for m, p in xbmc.RPC_LOG if m == "VideoLibrary.GetMovies"], "TV-only boxsets never query the movie library")
ok([i[0].label for i in run("action=widget")] == ["Saga"], "widget view shows boxsets only")

print("== open boxset (A-Z, fuzzy year match, missing entry)")
items = run("action=open&bid=b1")
names = [i[0].label for i in items]
ok(names[:3] == ["Alpha", "Beta", "Gamma"], "alphabetical order; Beta matched despite year mismatch")
ok("not in library" in names[3] and items[3][2] is False, "missing show shown greyed, non-folder")
ok(items[1][0].tag.d.get("Playcount") == 1, "fully watched show flagged watched")
ok(items[0][0].props["UnWatchedEpisodes"] == "6", "show unwatched count")
ok(items[0][1].startswith("videodb://tvshows/titles/1/"), "links into the native library node")

print("== manual order")
runq("action=reorder&bid=b1", select=[4, 2, -1], numeric=["1"])
ok(store.load()["b1"]["manual_order"] is True, "manual order saved")
ok(run("action=open&bid=b1")[0][0].label == "Gamma", "Gamma moved to the top")
runq("action=reorder&bid=b1", select=[0])
ok(store.load()["b1"]["manual_order"] is False, "back to A-Z")
runq("action=reorder&bid=b1", select=[4, 0, -1], numeric=["1"])

print("== custom artwork")
runq("action=art&bid=b1&kind=poster", select=[0], browseSingle=["C:/art/saga.jpg"])
runq("action=art&bid=b1&kind=fanart", select=[1, 0])
b = store.load()["b1"]
ok(b["poster"] == "C:/art/saga.jpg", "custom poster from file")
ok(b["fanart"] != "", "fanart taken from a show")
tile = [i for i in run("") if i[0].label == "Saga"][0][0]
ok(tile.art["poster"] == "C:/art/saga.jpg" and tile.art["fanart"] == b["fanart"], "tile uses custom poster + fanart")
runq("action=art&bid=b1&kind=poster", select=[2])
ok(store.load()["b1"]["poster"] == "", "reset to automatic")

print("== play next unwatched")
xbmc.EPISODES = {3: [{"episodeid": 302, "season": 1, "episode": 2}, {"episodeid": 301, "season": 1, "episode": 1}]}
xbmc.RPC_LOG.clear(); runq("action=play_next&bid=b1")
opens = [p for m, p in xbmc.RPC_LOG if m == "Player.Open"]
ok(opens and opens[0]["item"]["episodeid"] == 301 and opens[0]["options"]["resume"], "plays S1E1 of first show with unwatched, resume on")
flt = [p for m, p in xbmc.RPC_LOG if m == "VideoLibrary.GetEpisodes"][0]["filter"]
ok(any(f["field"] == "season" for f in flt["and"]), "specials excluded by filter")
xbmc.EPISODES = {}; xbmc.RPC_LOG.clear(); runq("action=play_next&bid=b1")
ok(not [1 for m, p in xbmc.RPC_LOG if m == "Player.Open"], "nothing to play: no Player.Open")

print("== tags -> boxsets")
xbmc.TAGS = {"tvshow": ["Franchise", "Empty"], "movie": []}
runq("action=from_tags", multiselect=[[0, 1]])
d = store.load(); fid = store.find_by_name(d, "Franchise")
ok(fid and [r["title"] for r in d[fid]["shows"]] == ["Alpha", "Gamma"], "boxset created from tag with its shows")
ok(store.find_by_name(d, "Empty") is None, "tag with no shows ignored")

print("== backup / restore")
os.makedirs("out", exist_ok=True)
runq("action=export", browseSingle=[os.path.abspath("out") + "/"])
files = glob.glob("out/tvboxsets-backup-*.json")
ok(len(files) == 1, "export wrote a file")
d = store.load(); del d[fid]; store.save(d)
ok(store.find_by_name(store.load(), "Franchise") is None, "deleted a boxset")
runq("action=import_backup", browseSingle=[os.path.abspath(files[0])], select=[0])
ok(store.find_by_name(store.load(), "Franchise"), "merge import brought it back")
with open("out/bad.json", "w") as f:
    f.write('{"x": 5}')
runq("action=import_backup", browseSingle=[os.path.abspath("out/bad.json")])
ok(any(k == "ok" and "doesn't look like" in v for k, v in D.LOG), "rejects non-backup files")
ok(len(store.list_auto_backups()) >= 1, "automatic backup exists")
store.save({"only": {"name": "Temp", "shows": []}})
runq("action=restore_auto", select=[0, 1], yesno=[True])
ok(store.find_by_name(store.load(), "Saga"), "restored from automatic backup (replace)")

print("== skin: install, widget, settings seed")
runq("action=install_skin", yesno=[True, False])
cl = "home/addons/skin.estuary.boxsets"
ok(os.path.isdir(cl), "skin copy created")
hx = open(cl + "/xml/Home.xml", encoding="utf-8").read()
ok("Property(id),tvboxsets" in hx and "ActivateWindow(Videos,plugin://plugin.video.tvboxsets/,return)" in hx, "menu item + widget present")
ok("skin.estuary.boxsets" in open(cl + "/addon.xml").read(), "addon id changed")
ok(os.path.isfile("profile/addon_data/skin.estuary.boxsets/settings.xml"), "Estuary skin settings copied across")
ok("skin.estuary.boxsets" in xbmc.ENABLED, "skin enabled via JSON-RPC")
ok(not main.skin_outdated(), "not outdated right after build")
xbmc.SKIN = "skin.estuary"
ok(any(l.startswith("Switch to") for l, _ in main.menu_entries()), "menu offers the switch-to entry")
xbmc.SKIN = "skin.estuary.boxsets"
ok(not any(l.startswith("Switch to") for l, _ in main.menu_entries()), "no switch-to entry once the skin is active")
xbmc.SKIN = "skin.estuary"

import xml.etree.ElementTree as ET, collections  # noqa: E402
tree = ET.parse(cl + "/xml/Home.xml")
ids = [e.get("id") for e in tree.iter("control") if e.get("id")]
ok(not [i for i, c in collections.Counter(ids).items() if c > 1], "patched Home.xml is well-formed with no duplicate control ids")
ok(sum(1 for e in tree.iter("item") if (e.findtext("label") or "").strip() == "TV Boxsets") == 1, "exactly one TV Boxsets menu item")
ok(skinpatch.patch_widget(cl + "/xml/Home.xml") is False, "patching twice is a no-op")

print("== skin: outdated detection + rebuild")
with open("xbmc/addons/skin.estuary/addon.xml", "w") as f:
    f.write('<addon id="skin.estuary" version="6.1.0" name="Estuary" provider-name="x"><requires/></addon>')
ok(main.skin_outdated(), "Estuary update detected")
xbmc.SKIN = "skin.estuary"
ok(any("rebuild" in l.lower() and "updated" in l.lower() for l, _ in main.menu_entries()), "menu flags that Estuary was updated")
with open("profile/addon_data/skin.estuary.boxsets/settings.xml", "w") as f:
    f.write("<settings>MY-CHANGE</settings>")
xbmc.SKIN = "skin.estuary.boxsets"; D.LOG.clear(); main.rebuild_skin()
ok(any(k == "ok" and "can't be rebuilt safely" in v for k, v in D.LOG), "rebuild blocked while the Boxsets skin is active")
xbmc.SKIN = "skin.estuary"; D.Q.clear(); D.Q.update({"yesno": [True, False]}); main.rebuild_skin()
ok('version="6.1.0"' in open(cl + "/addon.xml").read(), "rebuilt from newer Estuary")
ok("Property(id),tvboxsets" in open(cl + "/xml/Home.xml", encoding="utf-8").read(), "rebuilt skin has item + widget")
ok("MY-CHANGE" in open("profile/addon_data/skin.estuary.boxsets/settings.xml").read(), "skin settings kept across rebuild")
ok(not main.skin_outdated(), "no longer outdated")

print("== skin: Estuary changed without a new version number (Kodi 22 RC1 -> RC2)")
import skinupdate as _su  # noqa: E402
ok(skinpatch.built_from(cl) == skinpatch.source_fingerprint("xbmc/addons/skin.estuary"), "the copy records which Estuary it was built from")
ok(_su.notify_rebuild() is False, "no notice while the copy matches Estuary")
with open("xbmc/addons/skin.estuary/xml/Home.xml", "a", encoding="utf-8") as f:
    f.write("<!-- changed by a Kodi update -->\n")
ok(skinpatch.addon_version("xbmc/addons/skin.estuary/addon.xml") == skinpatch.addon_version(cl + "/addon.xml") and main.skin_outdated(),
   "changed Estuary files are detected even though the version number is the same")
ok(any("rebuild" in l.lower() and "updated" in l.lower() for l, _ in main.menu_entries()), "...and the menu offers the rebuild")
ok(_su.notify_rebuild() is True and _su.notify_rebuild() is False, "Kodi's start shows a notice about it, once")
D.Q.clear(); D.Q.update({"yesno": [True, False]}); main.rebuild_skin()
ok(not main.skin_outdated() and _su.notify_rebuild() is False, "after the rebuild the copy is current again")
os.remove(cl + "/" + skinpatch.SOURCE_STAMP)
ok(main.skin_outdated(), "a copy built by an older add-on version (no record) is offered a rebuild")
D.Q.clear(); D.Q.update({"yesno": [True, False]}); main.rebuild_skin()
ok(not main.skin_outdated(), "...and is current after it")
skinpatch.patch_badges(cl + "/xml")
ok(not main.skin_outdated(), "the add-on's own in-place skin updates don't count as an Estuary change")

os.remove("xbmc/addons/skin.estuary/xml/Home.xml")  # break the source: the build must fail safely
with open("xbmc/addons/skin.estuary/addon.xml", "w") as f:
    f.write('<addon id="skin.estuary" version="6.2.0" name="Estuary" provider-name="x"><requires/></addon>')
D.Q.clear(); D.Q.update({"yesno": [True]}); main.rebuild_skin()
ok('version="6.1.0"' in open(cl + "/addon.xml").read() and os.path.exists(cl + "/xml/Home.xml"),
   "failed rebuild leaves the working skin untouched")
ok(os.listdir("temp") == [], "no temp build folders left behind")

print("== context menus")
import context, context_remove  # noqa: E402
store.save({"b1": {"name": "Saga", "shows": [{"title": "Alpha", "year": 2010}]}})
xbmc.INFO.clear(); xbmc.INFO.update({"ListItem.DBID": "3"})
D.Q.clear(); D.Q.update({"multiselect": [[1]], "input": ["New Set"]}); context.main()
d = store.load(); nid = store.find_by_name(d, "New Set")
ok(nid and d[nid]["shows"][0]["title"] == "Gamma", "'Boxsets...' can start a new boxset and add the show")
D.Q.clear(); D.Q.update({"multiselect": [[0]]}); context.main()
ok(len(store.load()[nid]["shows"]) == 1 and D.LAST_MULTI["preselect"] == [0] and "New Set" in D.LAST_MULTI["options"][0], "the boxset it is already in comes up ticked; leaving it ticked changes nothing")
xbmc.INFO.clear()
xbmc.INFO.update({"Container.FolderPath": "plugin://plugin.video.tvboxsets/?action=open&bid=b1",
                  "ListItem.Title": "Alpha", "ListItem.Year": "2010"})
D.Q.clear(); D.Q.update({"yesno": [True]}); context_remove.main()
ok(store.load()["b1"]["shows"] == [], "context 'remove' works")


print("== data format + migration")
v1 = {"v1id": {"name": "Old Set", "shows": [{"title": "Alpha", "year": 2010}], "poster": "", "fanart": ""}}
if os.path.exists(store.PRE_MIGRATION_BACKUP):
    os.remove(store.PRE_MIGRATION_BACKUP)
with open(store.DATA_FILE, "w") as f:
    json.dump(v1, f)  # a bare dict, exactly what 0.5.0 wrote
ok(store.file_format() == 1 and store.load() == v1, "format 1 file loads unchanged")
with open(store.PRE_MIGRATION_BACKUP) as f:
    ok(json.load(f) == v1, "a copy is kept before the file is upgraded")
store.save(store.load())
raw = json.load(open(store.DATA_FILE))
ok(raw["format"] == 3 and nomod(raw["boxsets"]) == v1 and "saved_by" in raw, "saved in format 3")
ok(store.file_format() == 3 and nomod(store.load()) == v1, "format 3 reloads")
ok(store.parse(v1) == v1 and store.parse({"format": 2, "boxsets": v1}) == v1
   and store.parse({"x": 5}) is None and store.parse([1]) is None, "parse() accepts both formats, rejects junk")
future = {"format": 99, "boxsets": {"x": {"name": "Future", "shows": []}}}
with open(store.DATA_FILE, "w") as f:
    json.dump(future, f)
before = open(store.DATA_FILE).read()
ok(store.is_newer_format(), "newer format detected")
runq("action=create", input=["Should Not Save"])
ok(open(store.DATA_FILE).read() == before, "newer-format file left untouched")
ok(any(k == "ok" and "newer version" in v for k, v in D.LOG), "user is told to update the add-on")
runq("action=widget")
ok(not any(k == "ok" for k, v in D.LOG), "home widget stays silent (no dialog) on a newer file")
store.save(v1)

print("== settings")
for f in glob.glob(os.path.join(store.BACKUP_DIR, "boxsets-*.json")):
    os.remove(f)
for day in ("20240101", "20240102", "20240103", "20240104", "20240105"):
    with open(os.path.join(store.BACKUP_DIR, "boxsets-{}.json".format(day)), "w") as f:
        f.write(store.dump_text({}))
xbmcaddon.SETTINGS["keep_backups"] = 3
store.save(store.load())
left = sorted(f for f in os.listdir(store.BACKUP_DIR) if f.startswith("boxsets-"))
ok(len(left) == 3 and left[0] == "boxsets-20240104.json", "keep_backups=3 trims old backups: %s" % left)
ok(os.path.exists(store.PRE_MIGRATION_BACKUP), "pre-migration copy is never trimmed")
xbmcaddon.SETTINGS["keep_backups"] = 10
store.save({"b1": {"name": "Saga", "shows": [{"title": "Alpha", "year": 2010}, {"title": "Zeta", "year": 1999}]}})
ok(any("not in library" in i[0].label for i in run("action=open&bid=b1")), "missing shows shown by default")
xbmcaddon.SETTINGS["show_missing"] = False
ok(not any("not in library" in i[0].label for i in run("action=open&bid=b1")), "show_missing off hides them")
xbmcaddon.SETTINGS["show_missing"] = True
xbmc.LOGS.clear(); run("")
ok(not any("list_boxsets" in m for _, m in xbmc.LOGS), "no extra logging by default")
xbmcaddon.SETTINGS["debug_logging"] = True
xbmc.LOGS.clear(); run("")
ok(any("[TV Boxsets] list_boxsets" in m for _, m in xbmc.LOGS), "debug_logging adds [TV Boxsets] lines")
xbmcaddon.SETTINGS["debug_logging"] = False

print("== diagnostics report")
xbmc.INFO.clear()
xbmc.INFO.update({"System.BuildVersion": "22.0-RC1 (test)", "System.OSVersionInfo": "Windows 11 test"})
home = os.path.expanduser("~")
with open("log/kodi.log", "w") as f:
    f.write("\n".join(["INFO other stuff", "ERROR [TV Boxsets] skin build failed: {}/x".format(home),
                       "noise", "INFO plugin.video.tvboxsets did a thing", "INFO unrelated"]))
store.save({"b1": {"name": "Secret Boxset Name", "shows": [
    {"title": "Alpha", "year": 2010}, {"title": "Zeta Missing", "year": 1999}]}})
runq("action=diagnostics", select=[0])
text = [v for k, v in D.LOG if k == "textviewer"][0]
ok("22.0-RC1" in text and "Windows 11 test" in text, "report has Kodi + OS version")
ok("Boxsets: 1" in text and "Show entries in boxsets: 2" in text and "Entries not found in the library: 1" in text, "report has counts")
ok("Data file format: 3" in text and "supports" not in text.split("[Add-on]")[0], "report has data format")
ok(all(n not in text for n in ("Secret Boxset Name", "Alpha", "Zeta Missing")), "no show or boxset names in the report")
ok(home not in text and "<user-home>" in text, "user's home path scrubbed")
ok("skin build failed" in text and "did a thing" in text and "other stuff" not in text and "unrelated" not in text,
   "only the add-on's own log lines included")
runq("action=diagnostics", select=[1], browseSingle=[os.path.abspath("out") + "/"])
ok(len(glob.glob("out/tvboxsets-diagnostics-*.txt")) == 1, "report can be saved to a folder")
ok(diagnostics.scrub("/a/b/c", [("/a", "<A>"), ("/a/b", "<AB>")]) == "<AB>/c", "scrub replaces longest path first")
ok(len(diagnostics.filter_log(["[TV Boxsets] %d" % i for i in range(500)])) == diagnostics.MAX_LOG_LINES, "log lines capped")


print("== format 2 -> 3 migration")
d2 = {"format": 2, "saved_by": "0.6.1", "boxsets": {"x": {"name": "Two", "shows": [{"title": "Alpha", "year": 2010}], "poster": "", "fanart": ""}}}
if os.path.exists(store.PRE_MIGRATION_BACKUP):
    os.remove(store.PRE_MIGRATION_BACKUP)
with open(store.DATA_FILE, "w") as f:
    json.dump(d2, f)
ok(store.file_format() == 2 and "x" in store.load(), "format 2 file loads")
ok(os.path.exists(store.PRE_MIGRATION_BACKUP) and "pre-format3" in store.PRE_MIGRATION_BACKUP
   and json.load(open(store.PRE_MIGRATION_BACKUP)) == d2, "copy of the old file kept before upgrading to format 3")
store.save(store.load())
ok(store.file_format() == 3, "saved as format 3")

print("== smart-boxset rules (pure logic)")
import rules  # noqa: E402
item = {"title": "Star Trek", "year": 1966, "genre": ["Sci-Fi", "Drama"], "studio": ["Paramount"], "tag": ["Classic"]}
ok(rules.matches({"genre": "drama"}, item) and not rules.matches({"genre": "Comedy"}, item), "genre match, case-insensitive")
ok(rules.matches({"studio": "paramount", "tag": "classic"}, item), "studio + tag")
ok(not rules.matches({}, item) and not rules.matches({"media": "both"}, item), "rules with no filters match nothing")
ok(rules.matches({"year_min": 1960, "year_max": 1970}, item) and not rules.matches({"year_min": 1970}, item)
   and not rules.matches({"year_max": 1950}, item), "year range")
ok(not rules.matches({"year_min": 1900}, {"title": "x", "year": 0}), "unknown year never matches a year rule")
ok(rules.matches({"title_contains": "TREK"}, item) and not rules.matches({"title_contains": "wars"}, item), "title contains")
ok(not rules.matches({"genre": "Drama", "year_min": 2000}, item), "all filters must match (AND)")
ok(rules.media({}) == "tv" and rules.media({"media": "both"}) == "both" and rules.media({"media": "junk"}) == "tv", "media defaults to tv")
ok(rules.describe({"media": "both", "genre": "Drama", "year_min": 2010, "year_max": 2020}) == "TV shows and movies; genre = Drama; years 2010-2020", "rules described in words")
ok(rules.facet([{"genre": ["drama", "Sci-Fi"]}, {"genre": ["Drama"]}], "genre") == ["drama", "Sci-Fi"], "facet de-duplicates case-insensitively")

print("== movies: mixed boxsets")
xbmc.MOVIES = [
    {"movieid": 10, "title": "Film One", "year": 2012, "art": {"poster": "pM1"}, "plot": "m", "genre": ["Drama"], "studio": ["Acme"], "tag": [], "playcount": 0},
    {"movieid": 11, "title": "Film Two", "year": 2015, "art": {}, "plot": "", "genre": ["Action"], "studio": [], "tag": [], "playcount": 1},
]
store.save({"m1": {"name": "Mixed", "shows": [{"title": "Alpha", "year": 2010}], "poster": "", "fanart": ""}})
runq("action=add_movies&bid=m1", multiselect=[[0, 1]])
refs = store.load()["m1"]["shows"]
ok([r.get("type") for r in refs] == [None, "movie", "movie"] and refs[1]["title"] == "Film One", "movies added with type 'movie'")
ok(store.show_key({"title": "Film Two", "year": 2015}) != store.show_key({"title": "Film Two", "year": 2015, "type": "movie"}), "a movie and a show with the same title are different entries")
tile = [i for i in run("") if i[0].label == "Mixed"][0][0]
ok(tile.props["TotalEpisodes"] == "12" and tile.props["WatchedEpisodes"] == "5", "progress counts episodes + movies (%s/%s)" % (tile.props["WatchedEpisodes"], tile.props["TotalEpisodes"]))
ok(tile.tag.d["Plot"].startswith("1 show(s), 2 movie(s); 5 of 12 watched"), "tile summary mentions movies")
items = run("action=open&bid=m1")
names = [i[0].label for i in items]
ML = lambda t: t + " [COLOR lightskyblue][Movie][/COLOR]"  # noqa: E731
ok(names[:3] == ["Alpha", ML("Film One"), ML("Film Two")] and items[0][2] is True, "mixed boxset lists shows and movies A-Z, movies labelled [Movie]")
ok("[Movie]" not in items[0][0].label, "shows are not labelled")
mi = items[1][0]
ok(mi.tag.d.get("Title") == ML("Film One") and mi.props.get("boxset_title") == "Film One", "the title the skin draws carries [Movie]; the real title is kept in a property")
ok(mi.props.get("boxset_movie") == "true" and "boxset_movie" not in items[0][0].props, "movies (not shows) are marked for the skin's MOVIE tag")
ok(items[1][2] is False and "action=play_movie&id=10" in items[1][1] and items[1][0].tag.d["MediaType"] == "movie", "movie item plays through the add-on")
ok(items[2][0].tag.d.get("Playcount") == 1, "watched movie flagged watched")
xbmc.RPC_LOG.clear(); runq("action=play_movie&id=10")
ok(any(m == "Player.Open" and p["item"] == {"movieid": 10} and p["options"]["resume"] for m, p in xbmc.RPC_LOG), "play_movie opens the movie with resume")
xbmc.EPISODES = {1: [{"episodeid": 101, "season": 1, "episode": 1, "playcount": 1}]}
xbmc.RPC_LOG.clear(); runq("action=play_next&bid=m1")
ok(any(m == "Player.Open" and p["item"] == {"movieid": 10} for m, p in xbmc.RPC_LOG), "play-next moves on to the first unwatched movie")
d = store.load(); d["m1"]["shows"].append({"title": "Ghost Film", "year": 1990, "type": "movie"}); store.save(d)
ghost = [i for i in run("action=open&bid=m1") if "Ghost Film" in i[0].label][0][0]
ok("not in library" in ghost.label and ghost.art["icon"] == "DefaultMovies.png", "missing movie shown greyed with a movie icon")
d = store.load(); d["m1"]["shows"] = [r for r in d["m1"]["shows"] if r["title"] not in ("Film Two", "Ghost Film")]; store.save(d)
xbmc.INFO.clear(); xbmc.INFO.update({"ListItem.DBID": "11", "ListItem.DBType": "movie"})
D.Q.clear(); D.Q.update({"multiselect": [[0]]}); context.main()
added = [r for r in store.load()["m1"]["shows"] if r["title"] == "Film Two"]
ok(added and added[0]["type"] == "movie" and added[0]["year"] == 2015, "right-click on a library movie adds it to a boxset")
xbmc.INFO.clear()
xbmc.INFO.update({"Container.FolderPath": "plugin://plugin.video.tvboxsets/?action=open&bid=m1", "ListItem.Title": "Film Two", "ListItem.Year": "2015", "ListItem.DBType": "movie"})
D.Q.clear(); D.Q.update({"yesno": [True]}); context_remove.main()
left = [r["title"] for r in store.load()["m1"]["shows"]]
ok("Film Two" not in left and "Alpha" in left and "Film One" in left, "context remove takes out just that movie")

print("== smart boxsets")
store.save({})
runq("action=create_smart", input=["Dramas"], select=[1, 2, 9])
d = store.load(); sid = store.find_by_name(d, "Dramas")
ok(sid and d[sid]["rules"] == {"media": "tv", "genre": "Drama"}, "smart boxset built through the rule editor")
ok([i[0].label for i in run("action=open&bid=%s" % sid)][:2] == ["Alpha", "Gamma"], "smart boxset fills itself from the library")
tile = [i for i in run("") if i[0].label == "Dramas"][0][0]
ok("Smart boxset: TV shows only; genre = Drama" in tile.tag.d["Plot"], "tile describes the rules")
runq("action=add&bid=%s" % sid, multiselect=[[1]])
ok([i[0].label for i in run("action=open&bid=%s" % sid)][:3] == ["Alpha", "Beta", "Gamma"], "a hand-picked show joins the smart matches")

def remove_via_context(bid, title, year, dbtype="tvshow"):
    xbmc.INFO.clear()
    xbmc.INFO.update({"Container.FolderPath": "plugin://plugin.video.tvboxsets/?action=open&bid=%s" % bid,
                      "ListItem.Title": title, "ListItem.Year": str(year), "ListItem.DBType": dbtype})
    D.Q.clear(); D.Q.update({"yesno": [True]}); context_remove.main()

remove_via_context(sid, "Alpha", 2010)
b = store.load()[sid]
ok([r["title"] for r in b["excluded"]] == ["Alpha"], "removing a rule match adds it to the exclusions")
ok([i[0].label for i in run("action=open&bid=%s" % sid)][:2] == ["Beta", "Gamma"], "excluded item stays out")
remove_via_context(sid, "Beta", 2015)
b = store.load()[sid]
ok(b["shows"] == [] and len(b["excluded"]) == 1, "removing a hand-picked show deletes it (no exclusion needed)")
d = store.load(); d[sid]["shows"] = [{"title": "Gamma", "year": 2020}]; d[sid]["manual_order"] = True; d[sid]["excluded"] = []; store.save(d)
ok([i[0].label for i in run("action=open&bid=%s" % sid)][:2] == ["Gamma", "Alpha"], "manual order: saved entries first, then smart matches A-Z (no duplicates)")
runq("action=create_smart", input=["Recent"], select=[4, 9], numeric=["2012", "2018"])
rid = store.find_by_name(store.load(), "Recent")
ok(store.load()[rid]["rules"] == {"media": "tv", "year_min": 2012, "year_max": 2018}, "year rule saved")
ok([i[0].label for i in run("action=open&bid=%s" % rid)][:1] == ["Beta"], "year rule selects only Beta (2015)")
runq("action=create_smart", input=["Nothing"], select=[9, -1])
ok(any(k == "ok" and "at least one rule" in v for k, v in D.LOG), "saving with no rules is refused")
ok(store.find_by_name(store.load(), "Nothing") is None, "cancelled smart boxset is not kept")
d = store.load(); d[rid]["rules"] = {"media": "both", "genre": "Drama"}; store.save(d)
ok([i[0].label for i in run("action=open&bid=%s" % rid)][:3] == ["Alpha", ML("Film One"), "Gamma"], "smart rules can include movies")
runq("action=rules&bid=%s" % rid, select=[10])
ok("rules" not in store.load()[rid], "rules can be removed, leaving a normal boxset")

print("== mark watched / unwatched")
store.save({"w1": {"name": "Watchlist", "shows": [{"title": "Alpha", "year": 2010}, {"title": "Film One", "year": 2012, "type": "movie"}], "poster": "", "fanart": ""}})
xbmc.MOVIES[0]["playcount"] = 0
xbmc.EPISODES = {1: [{"episodeid": 101, "season": 1, "episode": 1, "playcount": 1}, {"episodeid": 102, "season": 1, "episode": 2, "playcount": 0}]}
def sets():
    return [(m, p) for m, p in xbmc.RPC_LOG if m.startswith("VideoLibrary.Set")]
xbmc.RPC_LOG.clear(); runq("action=mark&bid=w1&watched=1", yesno=[False])
ok(not sets(), "cancelling the confirmation changes nothing")
xbmc.RPC_LOG.clear(); runq("action=mark&bid=w1&watched=1", yesno=[True])
calls = sets()
ok(sorted((m.split(".")[1], p.get("episodeid") or p.get("movieid")) for m, p in calls) == [("SetEpisodeDetails", 102), ("SetMovieDetails", 10)], "only items that weren't watched are updated")
ok(all(p["playcount"] == 1 and "lastplayed" in p and p["resume"] == {"position": 0, "total": 0} for _, p in calls), "marked watched with a play date and cleared resume points")
xbmc.RPC_LOG.clear(); runq("action=mark&bid=w1&watched=0", yesno=[True])
ok(sorted(p.get("episodeid") or p.get("movieid") for _, p in sets()) == [10, 101, 102] and all(p["playcount"] == 0 for _, p in sets()), "mark unwatched resets episodes and the movie")

print("== write boxsets to Kodi tags")
xbmc.LIB[0]["tag"] = ["Franchise", "Boxset: Old Set", "MyOwn"]; xbmc.LIB[1]["tag"] = []; xbmc.LIB[2]["tag"] = ["Franchise"]
xbmc.MOVIES[0]["tag"] = ["Boxset: Gone"]; xbmc.MOVIES[1]["tag"] = []
store.save({"s2": {"name": "Saga2", "shows": [{"title": "Alpha", "year": 2010}, {"title": "Beta", "year": 2015}, {"title": "Film Two", "year": 2015, "type": "movie"}], "poster": "", "fanart": ""}})
xbmcaddon.SETTINGS["tag_prefix"] = "Boxset:"
xbmc.RPC_LOG.clear(); runq("action=tag_sync")
tv = {p["tvshowid"]: p["tag"] for m, p in xbmc.RPC_LOG if m == "VideoLibrary.SetTVShowDetails"}
mv = {p["movieid"]: p["tag"] for m, p in xbmc.RPC_LOG if m == "VideoLibrary.SetMovieDetails"}
ok(tv.get(1) == ["Franchise", "MyOwn", "Boxset: Saga2"], "your own tags are kept, stale boxset tag replaced: %s" % tv.get(1))
ok(tv.get(2) == ["Boxset: Saga2"] and 3 not in tv, "other shows tagged only where needed")
ok(mv.get(11) == ["Boxset: Saga2"] and mv.get(10) == [], "movies tagged, and a stale boxset tag removed")
xbmc.RPC_LOG.clear(); runq("action=tag_sync")
ok(not [1 for m, p in xbmc.RPC_LOG if m.startswith("VideoLibrary.Set")], "running it again changes nothing")
xbmcaddon.SETTINGS["tag_prefix"] = ""
xbmc.RPC_LOG.clear(); runq("action=tag_sync")
ok(not [1 for m, p in xbmc.RPC_LOG if m.startswith("VideoLibrary.Set")] and any(k == "ok" and "prefix" in v for k, v in D.LOG), "an empty prefix is refused (so user tags can't be touched)")
xbmcaddon.SETTINGS["tag_prefix"] = "Set:"
xbmc.RPC_LOG.clear(); runq("action=tag_sync")
tv = {p["tvshowid"]: p["tag"] for m, p in xbmc.RPC_LOG if m == "VideoLibrary.SetTVShowDetails"}
ok("Set: Saga2" in tv.get(1, []) and "Boxset: Saga2" in tv.get(1, []), "a different prefix is a separate namespace")
xbmcaddon.SETTINGS["tag_prefix"] = "Boxset:"
xbmc.TAGS = {"tvshow": ["Boxset: Stripped"], "movie": []}
xbmc.LIB[2]["tag"] = ["Boxset: Stripped"]
runq("action=from_tags", multiselect=[[0]])
ok(store.find_by_name(store.load(), "Stripped"), "importing tags strips the boxset prefix from the name")

print("== sorting boxsets + continue-watching row")
store.save({"a": {"name": "Aaa-complete", "shows": [{"title": "Beta", "year": 2015}], "poster": "", "fanart": ""},
            "b": {"name": "Bbb-new", "shows": [{"title": "Gamma", "year": 2020}], "poster": "", "fanart": ""},
            "c": {"name": "Ccc-partial", "shows": [{"title": "Alpha", "year": 2010}], "poster": "", "fanart": ""}})
d = store.load(); d["a"]["modified"] = 200; d["b"]["modified"] = 300; d["c"]["modified"] = 100; store.save(d)
order = lambda q="": [i[0].label for i in run(q) if i[0].label in ("Aaa-complete", "Bbb-new", "Ccc-partial")]  # noqa: E731
ok(order() == ["Aaa-complete", "Bbb-new", "Ccc-partial"], "sort: name")
xbmcaddon.SETTINGS["boxset_sort"] = 1
ok(order() == ["Ccc-partial", "Bbb-new", "Aaa-complete"], "sort: in progress first, then unwatched, then finished")
xbmcaddon.SETTINGS["boxset_sort"] = 2
ok(order() == ["Bbb-new", "Aaa-complete", "Ccc-partial"], "sort: recently changed first")
xbmcaddon.SETTINGS["boxset_sort"] = 0
cw = run("action=widget&filter=in_progress")
ok([i[0].label for i in cw] == ["Alpha"] and cw[0][0].label2 == "Ccc-partial", "continue-watching row shows the show (boxset name as the second line)")
ok(cw[0][1].startswith("videodb://tvshows/titles/1/") and cw[0][2] is True and "Next up in the boxset 'Ccc-partial'" in cw[0][0].tag.d["Plot"], "tile opens the show's own seasons page")
runq("action=rename&bid=c", input=["Ccc-renamed"])
after = store.load()
ok(after["a"]["modified"] == 200 and after["b"]["modified"] == 300 and after["c"]["modified"] > 300, "only the boxset that changed gets a new 'modified' time")

print("== more artwork types")
store.save({"b1": {"name": "Art", "shows": [{"title": "Gamma", "year": 2020}], "poster": "", "fanart": ""}})
xbmc.LIB[2]["art"].update({"clearlogo": "clG", "landscape": "lsG"})
runq("action=art&bid=b1", select=[2, 0], browseSingle=["C:/art/banner.png"])
runq("action=art&bid=b1", select=[3, 1, 0])
runq("action=art&bid=b1&kind=landscape", select=[1, 0])
b = store.load()["b1"]
ok(b.get("banner") == "C:/art/banner.png" and b.get("clearlogo") == "clG" and b.get("landscape") == "lsG", "banner, clear logo and landscape can be set")
tile = [i for i in run("") if i[0].label == "Art"][0][0]
ok(tile.art["banner"] == "C:/art/banner.png" and tile.art["clearlogo"] == "clG" and tile.art["landscape"] == "lsG", "tile carries all artwork types")
before = store.load()["b1"].copy()
runq("action=art&bid=b1&kind=nonsense")
ok(store.load()["b1"] == before, "unknown artwork kind is ignored")

print("== home widget v2 upgrade")
fx = open(os.path.join(HERE, "fixtures", "Home.xml"), encoding="utf-8", newline="").read()
old_block = ('\t\t\t<control type="group" id="99000">\n'
             '\t\t\t\t<visible>String.IsEqual(Container(9000).ListItem.Property(id),tvboxsets)</visible>\n'
             '\t\t\t\t<control type="grouplist" id="99001">\n'
             '\t\t\t\t\t<include content="WidgetListPoster">\n'
             '\t\t\t\t\t\t<param name="content_path" value="plugin://plugin.video.tvboxsets/?action=widget"/>\n'
             '\t\t\t\t\t</include>\n\t\t\t\t</control>\n\t\t\t</control>\n')
os.makedirs("oldhome", exist_ok=True)
with open("oldhome/Home.xml", "w", encoding="utf-8", newline="") as f:
    f.write(fx.replace('\t\t\t<control type="group" id="7000">', old_block + '\t\t\t<control type="group" id="7000">', 1))
ok(not skinpatch.has_widget("oldhome/Home.xml"), "an old (v1) widget block is not counted as current")
ok(skinpatch.patch_widget("oldhome/Home.xml") is True and skinpatch.has_widget("oldhome/Home.xml"), "old block upgraded in place")
tree = ET.parse("oldhome/Home.xml")
groups = [e for e in tree.iter("control") if e.get("id") == "99000"]
rows = [i.find('param[@name="content_path"]').get("value") for i in groups[0].findall('.//include[@content="WidgetListPoster"]')]
ok(len(groups) == 1 and rows == [skinpatch.WIDGET_PATH, skinpatch.WIDGET_CONTINUE_PATH, skinpatch.WIDGET_NEXT_PATH],
   "exactly one group, three rows (Boxsets, Continue watching, Next up); & correctly escaped and values read back unchanged")
ok(all("reload=$INFO[Window(Home).Property(tvboxsets_reload)]" in r for r in rows), "both rows carry the reload value")
skinpatch.patch_home_xml("oldhome/Home.xml")  # the menu item too, as an older copy would have it
# simulate the previous (v2) block: older marker, no reload value
text = open("oldhome/Home.xml", encoding="utf-8", newline="").read()
had_menu = "<label>TV Boxsets</label>" in text
text = text.replace("<label>TV Boxsets</label>", "<label>Boxsets</label>").replace('value="TV Boxsets"', 'value="Boxsets"')
text = text.replace("tvboxsets-widget v5", "tvboxsets-widget v2").replace("&amp;reload=$INFO[Window(Home).Property(tvboxsets_reload)]", "")
with open("oldhome/Home.xml", "w", encoding="utf-8", newline="") as f:
    f.write(text)
ok(not skinpatch.has_widget("oldhome/Home.xml") and skinpatch.patch_widget("oldhome/Home.xml") is True, "a v2 block (no reload value) is upgraded to the current version")
ok(sum(1 for e in ET.parse("oldhome/Home.xml").iter("control") if e.get("id") == "99000") == 1, "still exactly one widget group after upgrading from v2")
ok(skinpatch.patch_widget("oldhome/Home.xml") is False, "upgrade is idempotent")
nh = open("oldhome/Home.xml", encoding="utf-8").read()
ok(had_menu and nh.count("<label>TV Boxsets</label>") == 1 and "<label>Boxsets</label>" not in nh and 'widget_header" value="TV Boxsets"' in nh,
   "an older copy's \"Boxsets\" menu item and first row are renamed \"TV Boxsets\"")

print("== diagnostics knows the new things")
store.save({"m1": {"name": "Mixed", "shows": [{"title": "Film One", "year": 2012, "type": "movie"}], "rules": {"media": "tv", "genre": "Drama"}, "poster": "", "fanart": ""}})
runq("action=diagnostics", select=[0])
text = [v for k, v in D.LOG if k == "textviewer"][0]
ok("Movie entries: 1; smart boxsets: 1" in text and "boxset_sort=0" in text and "tag_prefix='Boxset:'" in text, "report includes movie/smart counts and the new settings")


print("== home rows refresh when boxsets change (the reload fix)")
import service  # noqa: E402
prop = skinpatch.RELOAD_PROPERTY
def current():
    return xbmcgui.Window(10000).getProperty(prop)
store.save({"r1": {"name": "Refresh", "shows": [], "poster": "", "fanart": ""}})
first = current()
ok(first != "", "saving boxsets sets the home-window reload value")
import time as _t; _t.sleep(0.01)
runq("action=create", input=["Brand New"], yesno=[False])
ok(current() != first, "creating a boxset changes the reload value (so the row reloads)")
second = current(); _t.sleep(0.01)
runq("action=add&bid=r1", multiselect=[[0]])
ok(current() != second, "adding a show changes the reload value")
third = current(); _t.sleep(0.01)
xbmc.INFO.clear(); xbmc.INFO.update({"ListItem.DBID": "1", "ListItem.DBType": "tvshow"})
D.Q.clear(); D.Q.update({"multiselect": [[0]]}); context.main()
ok(current() != third, "the right-click 'Boxsets...' also refreshes the rows")
before = current(); _t.sleep(0.01)
runq("action=refresh_widgets")
ok(current() != before, "Tools > Refresh the home screen rows works as a manual fallback")
ok(all(skinpatch.RELOAD_PROPERTY in r for r in (skinpatch.WIDGET_PATH, skinpatch.WIDGET_CONTINUE_PATH, skinpatch.WIDGET_NEXT_PATH)), "row addresses reference the property the add-on sets")

now = [100.0]
deb = service.Debouncer(quiet=2.0, clock=lambda: now[0])
ok(not deb.due(), "debouncer: nothing pending at first")
deb.event(); now[0] = 100.5; deb.event(); now[0] = 101.9
ok(not deb.due(), "debouncer: still busy while events keep arriving")
now[0] = 102.6
ok(deb.due(), "debouncer: fires once things have been quiet for 2 seconds")
deb.fired()
ok(not deb.due(), "debouncer: a burst of events gives just one refresh")
w = service.Watcher()
w.onNotification("xbmc", "Player.OnStop", "{}")
ok(w.debounce.pending, "service reacts to playback stopping")
w.debounce.fired(); w.onNotification("xbmc", "VideoLibrary.OnUpdate", "{}")
ok(w.debounce.pending, "service reacts to library updates")
w.debounce.fired(); w.onNotification("xbmc", "Application.OnVolumeChanged", "{}")
ok(not w.debounce.pending, "service ignores unrelated notifications")
mark = current(); _t.sleep(0.01)
service.run()
ok(current() != mark, "service refreshes the rows when it starts")
svc = ET.parse(os.path.join(ADDON, "addon.xml")).getroot().find("extension[@point='xbmc.service']")
ok(svc is not None and svc.get("library") == "service.py" and os.path.exists(os.path.join(ADDON, "service.py")), "addon.xml registers the service")


print("== cleaner lists: the extra rows moved into the right-click menu")
store.save({})
items = run("")
ok(len(items) == 1 and "Create your first boxset" in items[0][0].label and "action=create" in items[0][1]
   and any("Boxsets menu" in c[0] for c in items[0][0].ctx), "empty list: one 'create your first boxset' row, with the menu on right-click")
store.save({"e1": {"name": "Empty", "shows": [], "poster": "", "fanart": ""}})
items = run("action=open&bid=e1")
ok(len(items) == 1 and "empty" in items[0][0].label.lower() and "action=add" in items[0][1], "empty boxset: one 'add shows' row, nothing else")
store.save({"b1": {"name": "Saga", "shows": [{"title": "Alpha", "year": 2010}, {"title": "Beta", "year": 2015}], "poster": "", "fanart": ""}})
ok([i[0].label for i in run("action=open&bid=b1")] == ["Alpha", "Beta"], "inside a boxset: just the shows (no Play/Add rows)")
labels = [l for l, _ in main.menu_entries()]
runq("action=menu", select=[labels.index("Create new boxset")], input=["Via Menu"], yesno=[False])
ok(store.find_by_name(store.load(), "Via Menu"), "choosing 'Create new boxset' in the Boxsets menu works")
runq("action=tools", select=[-1])
ok(any(k == "select" for k, _ in D.LOG), "the old Tools link now opens the same menu")

print("== continue watching: the show to carry on with")
xbmc.MOVIES[0].update({"playcount": 0, "tag": []})
xbmc.LIB[0]["episode"], xbmc.LIB[0]["watchedepisodes"] = 10, 4
xbmc.LIB[1]["episode"], xbmc.LIB[1]["watchedepisodes"] = 8, 8
xbmc.LIB[2]["episode"], xbmc.LIB[2]["watchedepisodes"] = 5, 0
A, B, G = ({"title": "Alpha", "year": 2010}, {"title": "Beta", "year": 2015}, {"title": "Gamma", "year": 2020})
F1 = {"title": "Film One", "year": 2012, "type": "movie"}
box = lambda name, shows: {"name": name, "shows": shows, "poster": "", "fanart": ""}  # noqa: E731
store.save({"p1": box("P1", [G, A]), "p2": box("P2", [B, G]), "p3": box("P3", [A, F1]), "p4": box("P4", [B, F1]),
            "p5": box("P5", [B]), "p6": box("P6", [G])})
cw = run("action=widget&filter=in_progress")
ok([i[0].label for i in cw] == ["Alpha", "Gamma", "Film One"], "partly-watched show preferred, else first unwatched, shows listed once: %s" % [i[0].label for i in cw])
ok([i[0].label2 for i in cw] == ["P1", "P2", "P4"], "each tile names its boxset on the second line")
ok(cw[2][2] is False and "action=play_movie&id=10" in cw[2][1], "an unwatched movie is offered as a play tile")
ok("P5" not in [i[0].label2 for i in cw] and "P6" not in [i[0].label2 for i in cw], "finished and not-started boxsets are left out")

print("== move up / move down")
from urllib.parse import urlencode  # noqa: E402
def mv(bid, title, year, delta, media="tvshow"):
    xbmc.INFO["System.CurrentControlID"] = "50"
    xbmc.BUILTINS.clear()
    runq("action=move&" + urlencode({"bid": bid, "title": title, "year": year, "media": media, "delta": delta}))
    return [c for c in xbmc.BUILTINS if c.startswith("Control.Move")]
titles = lambda bid: [i[0].label for i in run("action=open&bid=" + bid)]  # noqa: E731
store.save({"mv": box("Order", [A, B, G])})
ok(mv("mv", "Gamma", 2020, -1) == ["Control.Move(50,-1)"] and titles("mv") == ["Alpha", "Gamma", "Beta"], "move up (A-Z becomes a manual order); highlight follows the item")
b = store.load()["mv"]
ok(b["manual_order"] is True and [r["title"] for r in b["order"]] == ["Alpha", "Gamma", "Beta"] and [r["title"] for r in b["shows"]] == ["Alpha", "Beta", "Gamma"], "order saved separately; membership untouched")
ok(mv("mv", "Alpha", 2010, 1) == ["Control.Move(50,1)"] and titles("mv") == ["Gamma", "Alpha", "Beta"], "move down")
ok(mv("mv", "Gamma", 2020, -1) == [] and titles("mv") == ["Gamma", "Alpha", "Beta"], "already first: nothing changes, no highlight move")
ok(mv("mv", "Beta", 2015, 1) == [] and titles("mv") == ["Gamma", "Alpha", "Beta"], "already last: nothing changes")
ok(mv("mv", "Alpha", 1999, 1) != [] and titles("mv") == ["Gamma", "Beta", "Alpha"], "a year mismatch falls back to the title")
d = store.load(); d["mv"]["shows"].append({"title": "Film One", "year": 2012, "type": "movie"}); store.save(d)
ok(titles("mv") == ["Gamma", "Beta", "Alpha", ML("Film One")], "something added later goes to the end of a manual order")
ok(mv("mv", "Film One", 2012, -1, "movie") != [] and titles("mv")[2] == ML("Film One"), "movies move too")
store.save({"sm": dict(box("Smart", [B]), rules={"media": "tv", "genre": "Drama"})})
ok(titles("sm") == ["Alpha", "Beta", "Gamma"], "smart boxset starts A-Z")
ok(mv("sm", "Gamma", 2020, -1) != [] and titles("sm") == ["Alpha", "Gamma", "Beta"], "smart boxsets can be ordered too")
ok([r["title"] for r in store.load()["sm"]["shows"]] == ["Beta"], "smart matches were not turned into saved entries")
runq("action=reorder&bid=sm", select=[4, 1, -1], numeric=["1"])  # starts from the order shown: Alpha, Gamma, Beta
ok(titles("sm")[0] == "Gamma" and [r["title"] for r in store.load()["sm"]["shows"]] == ["Beta"], "the 'Change show order' dialog also works on smart boxsets")
runq("action=reorder&bid=sm", select=[0])
ok("order" not in store.load()["sm"] and titles("sm") == ["Alpha", "Beta", "Gamma"], "choosing A-Z again clears the manual order")

print("== right-click scripts inside a boxset")
import runpy  # noqa: E402
xbmc.INFO.clear()
xbmc.INFO.update({"Container.FolderPath": "plugin://plugin.video.tvboxsets/?action=open&bid=mv",
                  "ListItem.Title": "Gamma", "ListItem.Year": "2020", "ListItem.DBType": "tvshow"})
def run_script(name):
    xbmc.BUILTINS.clear()
    runpy.run_path(os.path.join(ADDON, name), run_name="__main__")
    return xbmc.BUILTINS[-1]
cmd = run_script("ctx_move_up.py")
ok(cmd.startswith("RunPlugin(plugin://plugin.video.tvboxsets/?") and all(x in cmd for x in ("action=move", "bid=mv", "title=Gamma", "year=2020", "media=tvshow", "delta=-1")), "Move up script hands the right details to the add-on")
ok("delta=1" in run_script("ctx_move_down.py") and "action=move" in run_script("ctx_move_down.py"), "Move down script")
ok("action=play_next" in run_script("ctx_play_next.py") and "bid=mv" in run_script("ctx_play_next.py"), "Play next script")
ok("action=add&" in run_script("ctx_add_shows.py") + "&" and "bid=mv" in run_script("ctx_add_shows.py"), "Add shows script")
ok("action=add_movies" in run_script("ctx_add_movies.py"), "Add movies script")
ok("action=menu" in run_script("ctx_menu.py"), "Boxsets menu script")
xbmc.INFO["ListItem.DBType"] = "movie"
ok("media=movie" in run_script("ctx_move_up.py"), "Move script knows when the highlighted item is a movie")
addon_root = ET.parse(os.path.join(ADDON, "addon.xml")).getroot()
ctx_items = list(addon_root.iter("item"))
ok(all(os.path.exists(os.path.join(ADDON, i.get("library"))) for i in ctx_items), "every right-click item's script file exists (%d items)" % len(ctx_items))
ok(len({i.findtext("label") for i in ctx_items}) == len(ctx_items), "right-click labels are all different")
inside = [i for i in ctx_items if i.get("library") != "context.py"]
ok(all(("action=open" in i.findtext("visible") or "action=watch" in i.findtext("visible")) for i in inside), "in-boxset items only show while browsing a boxset or its watch order")
ok(all("boxset_action" in i.findtext("visible") for i in inside if i.get("library") in ("ctx_move_up.py", "ctx_move_down.py", "context_remove.py", "ctx_watch_remove.py")), "Move/Remove are hidden on placeholder rows")

print("== place an item after another")
store.save({"pl": box("Placing", [A, B, G, {"title": "Film One", "year": 2012, "type": "movie"}])})
plain = lambda bid: [__import__("re").sub(r"\s*\[[^\]]*\]", "", t).strip() for t in titles(bid)]  # noqa: E731
def place(bid, title, year, media, pick):
    runq("action=place&" + urlencode({"bid": bid, "title": title, "year": year, "media": media}), select=[pick])
ok(plain("pl") == ["Alpha", "Beta", "Film One", "Gamma"], "starting order is A-Z")
place("pl", "Film One", 2012, "movie", 1)  # list: [At the start], 1. Alpha, 2. Beta, 3. Gamma -> after Alpha
ok(plain("pl") == ["Alpha", "Film One", "Beta", "Gamma"], "a movie can be placed straight after a chosen show")
place("pl", "Film One", 2012, "movie", 0)
ok(plain("pl")[0] == "Film One", "or at the very start")
place("pl", "Film One", 2012, "movie", 3)
ok(plain("pl") == ["Alpha", "Beta", "Gamma", "Film One"], "or at the very end (after the last item)")
b = store.load()["pl"]
ok(b["manual_order"] is True and len(b["shows"]) == 4, "placing sets a manual order and keeps membership")
place("pl", "Gamma", 2020, "tvshow", -1)
ok(plain("pl") == ["Alpha", "Beta", "Gamma", "Film One"], "cancelling the dialog changes nothing")
store.save({"one": box("Solo", [A])})
place("one", "Alpha", 2010, "tvshow", 0)
ok(plain("one") == ["Alpha"], "a single item has nothing to be placed next to")
xbmc.INFO["ListItem.DBType"] = "movie"; xbmc.INFO["ListItem.Title"] = "Film One"; xbmc.INFO["ListItem.Year"] = "2012"
cmdp = run_script("ctx_place.py")
ok(all(x in cmdp for x in ("action=place", "bid=mv", "media=movie")) and "Film" in cmdp, "Place script hands the right details to the add-on")
xbmc.INFO["ListItem.Title"] = ML("Film One"); xbmc.INFO["ListItem.Property(boxset_title)"] = "Film One"
ok("title=Film+One&" in run_script("ctx_place.py") + "&" and "%5B" not in run_script("ctx_move_up.py"), "right-click scripts send the real title, not the labelled one")
ok(any(i.get("library") == "ctx_place.py" and "boxset_action" in i.findtext("visible") for i in ctx_items), "Place is hidden on placeholder rows")

wlist_entries = lambda b: [dict(e) for e in b.get('watch', [])]  # noqa: E731
print("== watch order: seasons and movies in a sequence you choose")
import watchorder, wopack  # noqa: E402
xbmc.SEASONS = {1: [{"season": 1, "episode": 10, "watchedepisodes": 4, "art": {"poster": "pA-s1"}},
                    {"season": 2, "episode": 6, "watchedepisodes": 0, "art": {}}],
                2: [{"season": 1, "episode": 8, "watchedepisodes": 8, "art": {}}],
                3: [{"season": 0, "episode": 2, "watchedepisodes": 0, "art": {}}, {"season": 1, "episode": 5, "watchedepisodes": 0, "art": {}}]}
store.save({"wo": box("Saga", [A, G, F1])})
wcands = watchorder.candidates(store.load()["wo"], library.Library())
ok([watchorder.entry_label(e) for e, _, _ in wcands] == ["Alpha - Season 1", "Alpha - Season 2", "Film One [Movie]", "Gamma - Specials", "Gamma - Season 1"],
   "candidates: every season of each show (specials too) and the movies, in the boxset's order")
wlist = lambda: [i for i in run("action=watch&bid=wo")]  # noqa: E731
wlabels = lambda: [watchorder.entry_label(e) for e in store.load()["wo"].get("watch", [])]  # noqa: E731
wi = wlist()
ok(len(wi) == 1 and wi[0][0].props.get("boxset_action") == "1" and "action=watch_add" in wi[0][1], "an empty watch order offers a way in")
runq("action=watch_add&bid=wo", multiselect=[[4, 0, 2]])
ok(wlabels() == ["Alpha - Season 1", "Film One [Movie]", "Gamma - Season 1"], "added the chosen seasons and movies (in list order)")
ok(store.load()["wo"]["shows"] == [A, G, F1], "the boxset's own membership is untouched")
wi = wlist()
ok([wi[0][0].label, wi[2][0].label] == ["Alpha - Season 1", "Gamma - Season 1"] and wi[1][0].label.startswith("Film One"), "the watch order lists them in the saved order")
ok(wi[0][1] == "videodb://tvshows/titles/1/1/" and wi[0][2] is True and wi[2][1] == "videodb://tvshows/titles/3/1/", "a season links to Kodi's own season screen")
ok(wi[1][2] is False and "action=play_movie&id=10" in wi[1][1] and wi[1][0].props.get("boxset_movie") == "true", "a movie plays, and is marked for the MOVIE tag")
ok(wi[0][0].props["TotalEpisodes"] == "10" and wi[0][0].props["WatchedEpisodes"] == "4" and wi[0][0].art.get("poster") == "pA-s1", "a season shows its own progress and poster")
ok(wi[0][0].props["boxset_key"] == "season:alpha|2010|1" and wi[1][0].props["boxset_key"] == "movie:film one|2012", "each row carries its key for the right-click scripts")
runq("action=watch_add&bid=wo", multiselect=[[0]])
ok(wlabels() == ["Alpha - Season 1", "Film One [Movie]", "Gamma - Season 1", "Alpha - Season 2"], "adding later puts new entries at the end; the dialog no longer offers what is already in")
runq("action=watch_move&bid=wo&key=season:alpha|2010|2&delta=-1")
ok(wlabels()[2:] == ["Alpha - Season 2", "Gamma - Season 1"], "move up")
ok(any(c.startswith("Control.Move") for c in xbmc.BUILTINS), "the highlight follows the moved row")
runq("action=watch_move&bid=wo&key=season:alpha|2010|1&delta=-1")
ok(wlabels()[0] == "Alpha - Season 1", "already first: nothing changes")
runq("action=watch_place&bid=wo&key=season:alpha|2010|2", select=[1])  # [start], 1 Alpha S1 ...
ok(wlabels() == ["Alpha - Season 1", "Alpha - Season 2", "Film One [Movie]", "Gamma - Season 1"], "place a season straight after another")
runq("action=watch_place&bid=wo&key=movie:film one|2012", select=[0])
ok(wlabels()[0] == "Film One [Movie]", "or at the start")
runq("action=watch_place&bid=wo&key=movie:film one|2012", select=[-1])
ok(wlabels()[0] == "Film One [Movie]", "cancelling the place dialog changes nothing")
runq("action=watch_remove&bid=wo&key=season:gamma|2020|1")
ok("Gamma - Season 1" not in wlabels() and store.load()["wo"]["shows"] == [A, G, F1], "removing from the watch order keeps the show in the boxset")
runq("action=watch_fill&bid=wo")
ok(wlabels() == ["Film One [Movie]", "Alpha - Season 1", "Alpha - Season 2", "Gamma - Specials", "Gamma - Season 1"], "'Fill from boxset' appends everything missing")
runq("action=watch_fill&bid=wo")
ok(len(wlabels()) == 5, "filling again adds nothing")
d = store.load(); d["wo"]["shows"] = [A, F1]; store.save(d)
ok(not any("Gamma" in i[0].label for i in wlist()), "when a show leaves the boxset its seasons leave the watch order view")
d = store.load(); d["wo"]["shows"] = [A, G, F1]; store.save(d)
ok(any("Gamma" in i[0].label for i in wlist()), "...and come back in the same place if it returns before the order is changed")
d = store.load(); d["wo"]["watch"].append({"title": "Alpha", "year": 2010, "season": 9}); store.save(d)
miss = [i for i in wlist() if "Season 9" in i[0].label]
ok(len(miss) == 1 and "not in library" in miss[0][0].label, "a season the library doesn't have is shown as missing")
d = store.load(); d["wo"]["watch"].pop(); store.save(d)
# play next in the watch order
xbmc.EPISODES = {1: [{"episodeid": 101, "season": 1, "episode": 1, "playcount": 1}, {"episodeid": 102, "season": 1, "episode": 2, "playcount": 0},
                     {"episodeid": 201, "season": 2, "episode": 1, "playcount": 0}]}
d = store.load(); d["wo"]["watch"] = [{"title": "Alpha", "year": 2010, "season": 2}, {"title": "Alpha", "year": 2010, "season": 1}]; store.save(d)
xbmc.RPC_LOG.clear(); runq("action=play_next&bid=wo&watch=1")
opened = [p for m, p in xbmc.RPC_LOG if m == "Player.Open"]
ok(opened and opened[0]["item"] == {"episodeid": 201}, "play next follows the watch order (season 2 first here)")
# right-click scripts
xbmc.INFO.clear()
xbmc.INFO.update({"Container.FolderPath": "plugin://plugin.video.tvboxsets/?action=watch&bid=wo", "ListItem.Title": "Alpha - Season 2",
                  "ListItem.Property(boxset_key)": "season:alpha|2010|2", "ListItem.DBType": "season"})
cmd_up = run_script("ctx_move_up.py")
ok(all(x in cmd_up for x in ("action=watch_move", "bid=wo", "delta=-1")) and "key=season%3Aalpha%7C2010%7C2" in cmd_up, "Move up in the watch order sends the row's key")
ok("action=watch_place" in run_script("ctx_place.py"), "Place sends the watch order action")
ok("action=watch_remove" in run_script("ctx_watch_remove.py") and "key=season" in xbmc.BUILTINS[-1], "'Remove from the watch order' takes just that entry out of the order")
d = store.load(); d["wo"]["watch"] = [{"title": "Alpha", "year": 2010, "season": 2}, {"title": "Film One", "year": 2012, "type": "movie"}]; d["wo"]["shows"] = [A, G, F1]; store.save(d)
xbmc.INFO.update({"ListItem.Title": "Film One [Movie]", "ListItem.Property(boxset_title)": "Film One", "ListItem.Year": "2012", "ListItem.DBType": "movie"})
D.Q.clear(); D.Q.update({"yesno": [True]}); context_remove.main()
dd = store.load()["wo"]
ok([r["title"] for r in dd["shows"]] == ["Alpha", "Gamma"] and not any("Film One" in i[0].label for i in wlist()), "'Remove from this boxset' in the watch order removes the movie from the boxset (and so from the order)")
d = store.load(); d["wo"]["shows"] = [A, G, F1]; store.save(d)

ok("watch=1" in run_script("ctx_play_next.py"), "Play next knows it is in the watch order")
ok("action=watch_add" in run_script("ctx_watch_add.py") and "action=watch_fill" in run_script("ctx_watch_fill.py"), "Add and Fill scripts")
xbmc.INFO["Container.FolderPath"] = "plugin://plugin.video.tvboxsets/?action=open&bid=wo"
ok("action=watch_open" in run_script("ctx_watch_open.py"), "'Watch order...' is reachable from inside a boxset")
xbmc.BUILTINS.clear(); runq("action=watch_open&bid=wo")
ok(any(c.startswith("Container.Update(") and "action=watch&bid=wo" in c for c in xbmc.BUILTINS) and "Container.Refresh" not in xbmc.BUILTINS, "opening it uses Container.Update and no refresh")
vis = {i.get("library"): i.findtext("visible") for i in addon_root.iter("item")}
ok("action=watch" in vis["ctx_watch_add.py"] and "action=open" not in vis["ctx_watch_add.py"], "Add/Fill entries only show inside the watch order")
ok("action=open" in vis["ctx_watch_open.py"], "'Watch order...' shows inside a boxset")
bk = store.dump_text({"w": dict(box("W", [A]), watch=[{"title": "Alpha", "year": 2010, "season": 1}])})
ok(json.loads(bk)["boxsets"]["w"]["watch"][0]["season"] == 1, "the watch order is saved in the data file")
cur = {"x": box("W", [A])}; store.merge(cur, {"w": dict(box("W", [A]), watch=[{"title": "Alpha", "year": 2010, "season": 1}])})
ok(cur["x"].get("watch") and cur["x"]["watch"][0]["season"] == 1, "importing a backup brings a watch order into a boxset that has none")

print("== watch order: crossover episodes")
xbmc.EPISODES = {1: [{"episodeid": 100 + n, "season": 1, "episode": n, "title": "T%d" % n, "playcount": 1 if n <= 4 else 0, "plot": "", "art": {}} for n in range(1, 11)]
                 + [{"episodeid": 200 + n, "season": 2, "episode": n, "title": "U%d" % n, "playcount": 0, "plot": "", "art": {}} for n in range(1, 7)]}
d = store.load(); d["wo"]["watch"] = [{"title": "Alpha", "year": 2010, "season": 1}, {"title": "Film One", "year": 2012, "type": "movie"}]; store.save(d)
runq("action=watch_add_eps&bid=wo", select=[0, 0], multiselect=[[7, 8]])
ok(wlabels() == ["Alpha - S1 up to E7", "Alpha - S1E8-E9", "Alpha - S1E10+", "Film One [Movie]"], "a crossover splits the season's entry around it: before, the crossover, after")
wi = wlist()
ok(wi[1][2] is True and "action=wo_range" in wi[1][1] and wi[1][0].props["TotalEpisodes"] == "2", "a range of several episodes is a folder with its own progress")
ok(wi[2][2] is False and "action=play_episode&id=110" in wi[2][1] and wi[2][0].tag.d.get("MediaType") == "episode", "a single episode plays directly")
ok(wi[0][0].props["TotalEpisodes"] == "7" and wi[0][0].props["WatchedEpisodes"] == "4", "the first part counts only its own episodes (7, 4 watched)")
runq("action=watch_add_eps&bid=wo", select=[0, 0], multiselect=[[2]])
ok(wlabels()[:3] == ["Alpha - S1 up to E2", "Alpha - S1E3", "Alpha - S1E4-E7"], "an episode inside an existing part splits that part again")
n_before = wlabels()
runq("action=watch_add_eps&bid=wo", select=[0, 0], multiselect=[[2]])
ok(wlabels() == n_before, "adding the same episode again changes nothing")
runq("action=watch_add&bid=wo", multiselect=[None])
ok("Alpha - Season 1" not in D.LAST_MULTI["options"] and any(o.startswith("Alpha - Season 2") for o in D.LAST_MULTI["options"]), "the season dialog no longer offers a season that already has entries")
runq("action=watch_fill&bid=wo")
ok(not any(l == "Alpha - Season 1" for l in wlabels()) and "Alpha - Season 2" in wlabels(), "'Fill' skips a season that is already in the order, in parts")
kk = "season:alpha|2010|1|8-9"
rv = run("action=wo_range&bid=wo&key=" + kk)
ok(len(rv) == 2 and all(i[2] is False and "action=play_episode" in i[1] for i in rv) and rv[0][0].label.startswith("Alpha - S1E8"), "opening a range lists its episodes, playable")
d = store.load(); d["wo"]["watch"] = [e for e in d["wo"]["watch"] if watchorder.entry_key(e) != "season:alpha|2010|2"]; store.save(d)
d = store.load(); d["wo"]["watch"] = [e for e in d["wo"]["watch"] if e.get("type") == "movie" or e.get("season") == 1]; store.save(d)
xbmc.RPC_LOG.clear(); runq("action=play_next&bid=wo&watch=1")
opened = [p for m, p in xbmc.RPC_LOG if m == "Player.Open"]
ok(opened and opened[0]["item"] == {"episodeid": 105}, "play next goes through the parts in order: episode 5 is the first unwatched")
runq("action=watch_remove&bid=wo&key=" + kk)
ok("Alpha - S1E8-E9" not in wlabels() and "Alpha - S1E10+" in wlabels(), "removing a part leaves the others where they are")
b, c = {"title": "A", "year": 1}, [{"title": "A", "year": 1, "season": 3}]
lab = lambda es: [watchorder.entry_label(e) for e in es]  # noqa: E731
ok(lab(watchorder.insert_runs(c, b, 3, [(1, 2)], 22)[0]) == ["A - S3E1-E2", "A - S3E3+"], "a crossover at the start leaves no empty part before it")
ok(lab(watchorder.insert_runs(c, b, 3, [(21, 22)], 22)[0]) == ["A - S3 up to E20", "A - S3E21-E22"], "...and none after it when it runs to the end")
ok(lab(watchorder.insert_runs([], b, 3, [(8, 9)], 22)[0]) == ["A - S3E8-E9"], "with no entry for the season it is simply added")
ok(watchorder.runs([9, 8, 12, 8]) == [(8, 9), (12, 12)], "chosen episodes are grouped into consecutive runs")
xbmc.INFO.clear()
xbmc.INFO["Container.FolderPath"] = "plugin://plugin.video.tvboxsets/?action=wo_range&bid=wo&key=x"
import ctxutil as _cu  # noqa: E402
ok(not _cu.in_watch_order() and "action=watch" not in xbmc.INFO["Container.FolderPath"], "inside a range folder the watch-order menu entries stay hidden")
xbmc.INFO["Container.FolderPath"] = "plugin://plugin.video.tvboxsets/?action=watch&bid=wo"
ok("action=watch_add_eps" in run_script("ctx_watch_add_eps.py"), "Add episodes script")

print("== hide the Categories rows (setting)")
cat_home = os.path.join(ROOT, "cat_home.xml")
open(cat_home, "w", encoding="utf-8").write("""<window>
  <include content="WidgetListCategories" condition="Library.HasContent(movies) + !Skin.HasSetting(home_no_movies_categories_widget)"/>
  <include content="WidgetListCategories" condition="Library.HasContent(tvshows) + !Skin.HasSetting(home_no_tvshows_categories_widget)"/>
  <include content="WidgetListCategories" condition="Library.HasContent(musicvideos) + !Skin.HasSetting(home_no_musicvideos_categories_widget)"/>
  <include content="WidgetListCategories" condition="Library.HasContent(music) + !Skin.HasSetting(home_no_music_categories_widget)"/>
  <include content="WidgetListCategories" condition="!Skin.HasSetting(home_no_addons_categories_widget)" >
  </include>
  <include content="WidgetListCategories" condition="System.HasPVRAddon + !Skin.HasSetting(home_no_tv_categories_widget)"/>
  <include content="WidgetListCategories" condition="System.HasPVRAddon + !Skin.HasSetting(home_no_radio_categories_widget)"/>
  <include content="WidgetListCategories" condition="Library.HasContent(tvshows) + !Skin.HasSetting(home_no_tvshows_genres_widget)"/>
  <include content="WidgetListCategories"><param name="content_path" value="library://video/"/></include>
  <item>
    <onclick condition="Library.HasContent(tvshows) + Skin.HasSetting(home_no_tvshows_categories_widget) + !System.GetBool(myvideos.flatten)">ActivateWindow(Videos,videodb://tvshows/,return)</onclick>
    <onclick condition="Library.HasContent(tvshows) + Skin.HasSetting(home_no_tvshows_categories_widget) + System.GetBool(myvideos.flatten)">ActivateWindow(Videos,videodb://tvshows/titles/,return)</onclick>
    <onclick condition="Library.HasContent(tvshows) + !Skin.HasSetting(home_no_tvshows_categories_widget)">ActivateWindow(Videos,videodb://tvshows/titles/,return)</onclick>
  </item>
  <item>
    <onclick condition="Library.HasContent(movies) + Skin.HasSetting(home_no_movies_categories_widget) + !System.GetBool(myvideos.flatten)">ActivateWindow(Videos,videodb://movies/,return)</onclick>
  </item>
  <item>
    <onclick>ActivateWindow(Videos,musicvideos,return)</onclick>
  </item>
</window>
""")
ok(not skinpatch.has_categories(cat_home), "a Home.xml without the hide-categories patch is out of date")
ok(skinpatch.patch_categories(cat_home) is True and skinpatch.has_categories(cat_home), "patched")
ct = open(cat_home, encoding="utf-8").read()
flag = "Property(tvboxsets_hide_categories)"
ET.fromstring(ct)
hidden = [l for l in ct.splitlines() if "WidgetListCategories" in l and "String.IsEqual(Window(Home)." + flag in l]
ok(len(hidden) == 7 and all("_categories_widget)" in l for l in hidden),
   "all seven Categories rows (movies, TV shows, music videos, music, add-ons, TV, radio) hide when the flag is on")
ok(all("tvboxsets_hide" not in l for l in ct.splitlines() if "genres_widget" in l or 'value="library://video/"' in l),
   "the Genres rows and the Videos menu's own rows are left alone")
ok('<onclick condition="Library.HasContent(tvshows) + Skin.HasSetting(home_no_tvshows_categories_widget) + !System.GetBool(myvideos.flatten)">ActivateWindow(Videos,videodb://tvshows/titles/,return)</onclick>' in ct
   and '<onclick condition="Library.HasContent(movies) + Skin.HasSetting(home_no_movies_categories_widget) + !System.GetBool(myvideos.flatten)">ActivateWindow(Videos,videodb://movies/titles/,return)</onclick>' in ct
   and "videodb://tvshows/,return" not in ct and "videodb://movies/,return" not in ct,
   "with the row hidden (by Estuary's own switch or this setting) clicking TV shows / Movies opens the titles, never the category list")
ok('<onclick condition="Library.HasContent(tvshows) + !Skin.HasSetting(home_no_tvshows_categories_widget)">' in ct, "the normal click (titles straight away) is untouched")
ok('condition="Skin.HasSetting(home_no_musicvideos_categories_widget) | String.IsEqual(Window(Home).' + flag + ',true)">ActivateWindow(Videos,videodb://musicvideos/titles/' in ct
   and 'ActivateWindow(Videos,musicvideos,return)' in ct, "music videos: titles when its row is hidden (either way), the usual screen otherwise")
ok(skinpatch.CATEGORIES_MARKER in ct and ct.count(skinpatch.CATEGORIES_MARKER) == 1, "the version marker is in Home.xml once")
# a Home.xml patched by 0.15.x (version 1) is brought up to date
v1 = open(os.path.join(ROOT, "v1_home.xml"), "w", encoding="utf-8")
v1.write("""<window>
  <include content="WidgetListCategories" condition="Library.HasContent(tvshows) + !Skin.HasSetting(home_no_tvshows_categories_widget) + !String.IsEqual(Window(Home).Property(tvboxsets_hide_categories),true)"/>
  <item>
    <onclick condition="Library.HasContent(tvshows) + Skin.HasSetting(home_no_tvshows_categories_widget) + !System.GetBool(myvideos.flatten) + !String.IsEqual(Window(Home).Property(tvboxsets_hide_categories),true)">ActivateWindow(Videos,videodb://tvshows/,return)</onclick>
    <onclick condition="Library.HasContent(tvshows) + Skin.HasSetting(home_no_tvshows_categories_widget) + !System.GetBool(myvideos.flatten) + String.IsEqual(Window(Home).Property(tvboxsets_hide_categories),true)">ActivateWindow(Videos,videodb://tvshows/titles/,return)</onclick>
    <onclick condition="Library.HasContent(tvshows) + Skin.HasSetting(home_no_tvshows_categories_widget) + System.GetBool(myvideos.flatten)">ActivateWindow(Videos,videodb://tvshows/titles/,return)</onclick>
  </item>
  <item>
    <onclick condition="!String.IsEqual(Window(Home).Property(tvboxsets_hide_categories),true)">ActivateWindow(Videos,musicvideos,return)</onclick>
    <onclick condition="String.IsEqual(Window(Home).Property(tvboxsets_hide_categories),true)">ActivateWindow(Videos,videodb://musicvideos/titles/,return)</onclick>
  </item>
</window>
""")
v1.close()
v1p = os.path.join(ROOT, "v1_home.xml")
ok(not skinpatch.has_categories(v1p), "a Home.xml patched by 0.15.x counts as out of date")
ok(skinpatch.patch_categories(v1p) is True and skinpatch.has_categories(v1p), "...and is upgraded")
v2 = open(v1p, encoding="utf-8").read(); ET.fromstring(v2)
ok("videodb://tvshows/,return" not in v2 and v2.count("tvshows/titles/,return") == 2 and v2.count("Property(tvboxsets_hide_categories)") == 3 and v2.count("<onclick") == 4,
   "the old paired lines are replaced, not duplicated (2 TV clicks, 2 music video clicks)")
ok(skinpatch.patch_categories(v1p) is False, "upgrading twice changes nothing")
ok(skinpatch.patch_categories(cat_home) is False and open(cat_home, encoding="utf-8").read() == ct, "patching again changes nothing")
ok(skinpatch.has_categories(os.path.join(HERE, "fixtures", "Home.xml")), "a skin whose Home.xml has no such rows has nothing to patch (counts as current)")
xbmcaddon.SETTINGS.pop("hide_categories", None); xbmcgui.Window(10000).setProperty("tvboxsets_hide_categories", "x")
store.publish_flags()
ok(xbmcgui.Window(10000).getProperty("tvboxsets_hide_categories") == "", "setting off: the flag is empty")
xbmcaddon.SETTINGS["hide_categories"] = True; w = service.Watcher(); w.onSettingsChanged()
ok(xbmcgui.Window(10000).getProperty("tvboxsets_hide_categories") == "true", "turning the setting on publishes the flag straight away")
xbmcaddon.SETTINGS["hide_categories"] = False; w.onSettingsChanged()
ok(xbmcgui.Window(10000).getProperty("tvboxsets_hide_categories") == "", "turning it off clears it")
ok(any(st.get("id") == "hide_categories" for st in ET.parse(os.path.join(ADDON, "resources", "settings.xml")).getroot().iter("setting")), "the setting exists in the settings page")

print("== boxset items carry the full information")
full_tv = dict(xbmc.LIB[0], originaltitle="Alpha Original", mpaa="TV-MA", premiered="2010-01-05", runtime=2700, imdbnumber="tt0000001",
               rating=8.4, votes=1200, ratings={"imdb": {"rating": 8.4, "votes": 1200, "default": True}}, userrating=9,
               cast=[{"name": "A. Actor", "role": "Hero", "order": 0, "thumbnail": "t.jpg"}], uniqueid={"imdb": "tt0000001"},
               dateadded="2020-01-01 10:00:00", studio=["HBO"])
orig_rpc = xbmc.executeJSONRPC
def rpc_full(req):
    q = json.loads(req)
    if q["method"] == "VideoLibrary.GetTVShowDetails" and q["params"]["tvshowid"] == 1:
        RPC_PROPS.append(q["params"]["properties"])
        return json.dumps({"result": {"tvshowdetails": full_tv}})
    return orig_rpc(req)
RPC_PROPS = []
xbmc.executeJSONRPC = rpc_full
store.save({"fi": box("Info", [A, F1])})
fi = run("action=open&bid=fi")
xbmc.executeJSONRPC = orig_rpc
td = fi[0][0].tag.d
ok(td.get("Mpaa") == "TV-MA" and td.get("Premiered") == "2010-01-05" and td.get("OriginalTitle") == "Alpha Original" and td.get("IMDBNumber") == "tt0000001",
   "a show in a boxset carries certificate, premiere date, original title and IMDb number")
ok(td.get("Duration") == 2700 and td.get("UserRating") == 9 and td.get("Studios") == ["HBO"] and td.get("UniqueIDs") == {"imdb": "tt0000001"}, "runtime, your rating, studio and ids are carried too")
ok(td.get("Cast") and td["Cast"][0].name == "A. Actor" and td["Cast"][0].role == "Hero", "the cast list is carried")
ok(td.get("Rating") is not None and RPC_PROPS and "cast" in RPC_PROPS[0] and "ratings" in RPC_PROPS[0], "ratings are carried, and the full record is asked for one show at a time")
ok(fi[1][0].tag.d.get("Title") == ML("Film One") and fi[1][0].tag.d.get("Plot") == "m", "a movie still carries the [Movie] title and its plot")

print("== media info for movies in a boxset")
mv = dict(xbmc.MOVIES[0], streamdetails={"video": [{"codec": "hevc", "width": 3840, "height": 2160, "aspect": 1.78, "duration": 7200, "hdrtype": "hdr10"}],
                                          "audio": [{"codec": "eac3", "channels": 6, "language": "eng"}, {"codec": "ac3", "channels": 2, "language": "fra"}],
                                          "subtitle": [{"language": "eng"}]})
real_movies = list(xbmc.MOVIES); xbmc.MOVIES[0] = mv
store.save({"mi": box("Media Info", [F1])})
mi = run("action=open&bid=mi")
md = [i for i in mi if i[0].props.get("boxset_movie")][0][0].tag.d
ok(md.get("VideoStreams") and md["VideoStreams"][0].height == 2160 and md["VideoStreams"][0].codec == "hevc" and md["VideoStreams"][0].hdrType == "hdr10", "a movie in a boxset carries its video stream (resolution, codec, HDR)")
ok([a.channels for a in md["AudioStreams"]] == [6, 2] and md["AudioStreams"][1].language == "fra" and md["SubtitleStreams"][0].language == "eng", "...its audio streams and subtitle languages")
xbmc.MOVIES[:] = real_movies
store.save({"mi": box("Media Info", [F1])})
ok(run("action=open&bid=mi") and True, "a movie with no stream details still lists fine")
ok("streamdetails" in library.MOVIE_DETAIL, "the full movie record asks Kodi for the stream details")

print("== next up (home row) and the play queue")
xbmc.SEASONS = {1: [{"season": 1, "episode": 10, "watchedepisodes": 4, "art": {}}, {"season": 2, "episode": 6, "watchedepisodes": 0, "art": {}}],
                2: [{"season": 1, "episode": 8, "watchedepisodes": 8, "art": {}}],
                3: [{"season": 1, "episode": 5, "watchedepisodes": 0, "art": {}}]}
def eps_for_show1(season2_watched=0):
    return [{"episodeid": 100 + n, "season": 1, "episode": n, "title": "T%d" % n, "playcount": 1 if n <= 4 else 0, "plot": "p", "art": {}} for n in range(1, 11)] + [
        {"episodeid": 200 + n, "season": 2, "episode": n, "title": "U%d" % n, "playcount": 1 if n <= season2_watched else 0, "plot": "", "art": {}} for n in range(1, 7)]
xbmc.EPISODES = {1: eps_for_show1()}
xbmc.MOVIES[0]["playcount"] = 0
store.save({"nu": dict(box("Nu", [A, G, F1]), watch=[{"title": "Alpha", "year": 2010, "season": 2}, {"title": "Film One", "year": 2012, "type": "movie"},
                                                       {"title": "Alpha", "year": 2010, "season": 1}]),
            "plain": box("Plain", [A])})
nr = run("action=widget&filter=next_up")
ok(len(nr) == 1 and nr[0][0].label2 == "Nu" and nr[0][0].label == "Alpha - S2E1: U1" and "action=play_episode&id=201" in nr[0][1] and nr[0][2] is False,
   "Next up: one tile per boxset WITH a watch order (not the plain one), the first unwatched episode, playable")
ok("watch order of 'Nu'" in nr[0][0].tag.d.get("Plot", ""), "the tile says which boxset it is from")
ok(nr[0][0].props.get("boxset_tile") == "Nu", "...and carries the name for the skin to draw on the poster")
xbmc.EPISODES = {1: eps_for_show1(season2_watched=6)}
nr = run("action=widget&filter=next_up")
ok(len(nr) == 1 and "action=play_movie&id=10" in nr[0][1] and nr[0][0].props.get("boxset_movie") == "true", "after season 2 the next thing in the order is the movie")
xbmc.MOVIES[0]["playcount"] = 1
nr = run("action=widget&filter=next_up")
ok(nr[0][0].label == "Alpha - S1E5: T5", "then the first unwatched episode of the last season in the order")
xbmc.EPISODES = {1: [dict(e, playcount=1) for e in eps_for_show1(6)]}
ok(run("action=widget&filter=next_up") == [] or all(i[0].label2 != "Nu" for i in run("action=widget&filter=next_up")), "a fully watched watch order has no tile")
# the play queue
xbmc.EPISODES = {1: eps_for_show1()}; xbmc.MOVIES[0]["playcount"] = 0
def rpc_calls(*names):
    return [(m, p) for m, p in xbmc.RPC_LOG if m in names]
xbmc.RPC_LOG.clear(); runq("action=queue&bid=nu&watch=1", select=[0])
adds = rpc_calls("Playlist.Add")
ids = [list(p["item"].values())[0] for _, p in adds]
ok(ids == [201, 202, 203, 204, 205, 206, 10, 105, 106, 107, 108, 109, 110], "the queue follows the watch order: season 2, the movie, the rest of season 1 (unwatched only)")
ok([m for m, _ in rpc_calls("Playlist.Clear", "Player.Open")] == ["Playlist.Clear", "Player.Open"] and rpc_calls("Player.Open")[0][1]["item"] == {"playlistid": 1, "position": 0},
   "'Play them now' clears the queue and starts at the first item")
xbmc.RPC_LOG.clear(); runq("action=queue&bid=nu&watch=1", select=[1])
ok(len(rpc_calls("Playlist.Add")) == 13 and not rpc_calls("Playlist.Clear", "Player.Open"), "'Add to the end of the queue' only adds")
xbmc.RPC_LOG.clear(); runq("action=queue&bid=nu&watch=1", select=[-1])
ok(not rpc_calls("Playlist.Add", "Playlist.Clear", "Player.Open"), "cancelling the dialog queues nothing")
xbmc.RPC_LOG.clear(); runq("action=queue&bid=nu", select=[0])
ids = [list(p["item"].values())[0] for _, p in rpc_calls("Playlist.Add")]
ok(ids == [105, 106, 107, 108, 109, 110, 201, 202, 203, 204, 205, 206, 10], "without 'watch' the boxset's own order is used (Alpha's unwatched episodes, then the movie)")
xbmc.EPISODES = {1: [dict(e, playcount=1) for e in eps_for_show1(6)]}; xbmc.MOVIES[0]["playcount"] = 1
xbmc.RPC_LOG.clear(); runq("action=queue&bid=nu&watch=1", select=[0])
ok(not rpc_calls("Playlist.Add") and not rpc_calls("Player.Open") and not any(m == "select" for m, _ in D.LOG[-1:]), "nothing unwatched: nothing is queued and no dialog is shown")
xbmc.EPISODES = {1: eps_for_show1()}; xbmc.MOVIES[0]["playcount"] = 0
xbmc.INFO.clear(); xbmc.INFO["Container.FolderPath"] = "plugin://plugin.video.tvboxsets/?action=watch&bid=nu"
ok("watch=1" in run_script("ctx_queue.py") and "action=queue" in xbmc.BUILTINS[-1], "the right-click entry knows when it is in the watch order")
xbmc.INFO["Container.FolderPath"] = "plugin://plugin.video.tvboxsets/?action=open&bid=nu"
ok("watch=1" not in run_script("ctx_queue.py"), "...and when it is in the plain boxset")
vis = {i.get("library"): i.findtext("visible") for i in addon_root.iter("item")}
ok("action=open" in vis["ctx_queue.py"] and "action=watch" in vis["ctx_queue.py"], "Play all unwatched shows in both views")
tiles = run("")
ctx_labels = [c[0] for c in [t for t in tiles if t[0].label == "Nu"][0][0].ctx]
ok("Play all unwatched (queue)..." in ctx_labels and "Watch order (seasons and movies)..." in ctx_labels, "the boxset tile's right-click menu has the queue and the watch order")

print("== create boxsets from Kodi movie sets")
xbmc.SETS = [{"setid": 1, "title": "Film Saga", "art": {"poster": "setP", "fanart": "setF"},
              "movies": [{"movieid": 10, "title": "Film One", "year": 2012}, {"movieid": 11, "title": "Film Two", "year": 2015}]},
             {"setid": 2, "title": "Lonely", "art": {}, "movies": [{"movieid": 12, "title": "Solo", "year": 2001}]},
             {"setid": 3, "title": "Empty Set", "art": {}, "movies": []}]
store.save({"x1": box("Lonely", [])})
runq("action=import_sets", multiselect=[[0, 1]])
mo = store.load()
sid = store.find_by_name(mo, "Film Saga")
ok(sid and [r["title"] for r in mo[sid]["shows"]] == ["Film One", "Film Two"] and all(r.get("type") == "movie" for r in mo[sid]["shows"]), "a movie set becomes a boxset of movies")
ok(mo[sid]["poster"] == "setP" and mo[sid]["fanart"] == "setF", "the set's poster and fanart become the boxset's artwork")
ok(len([b for b in mo.values() if b["name"] == "Lonely"]) == 1 and [r["title"] for r in mo["x1"]["shows"]] == ["Solo"], "a set whose name matches an existing boxset extends it (no duplicate)")
ok("Empty Set" not in D.LAST_MULTI["options"] and not any("Empty Set" in o for o in D.LAST_MULTI["options"]), "sets with no movies are not offered")
ok(any(o.startswith("Lonely (1 movie)") and "already a boxset" in o for o in D.LAST_MULTI["options"]) and any(o == "Film Saga (2 movies)" for o in D.LAST_MULTI["options"]), "the list shows how many movies, and which already exist")
before = store.load()
runq("action=import_sets", multiselect=[None])
ok(store.load() == before, "cancelling changes nothing")
runq("action=import_sets", multiselect=[[0]])
ok([r["title"] for r in store.load()[sid]["shows"]] == ["Film One", "Film Two"], "importing the same set again adds nothing twice")
xbmc.SETS = []
runq("action=import_sets")
ok(any(k == "ok" for k, _ in D.LOG[-2:]), "no movie sets: a clear message")
ok("Create boxsets from Kodi movie sets..." in [l for l, _ in main.menu_entries()], "the Boxsets menu offers it")

print("== share a watch order as a file")

share_dir = tempfile.mkdtemp()
saved_lib, saved_movies, saved_store = list(xbmc.LIB), list(xbmc.MOVIES), store.load()
xbmc.LIB[0]["uniqueid"] = {"imdb": "tt001", "tvdb": "111"}
xbmc.LIB[1]["uniqueid"] = {"imdb": "tt002"}
store.save({"s1": dict(box("Saga Order", [A, {"title": "Beta", "year": 2015}]), watch=[{"title": "Alpha", "year": 2010, "season": 1, "first": 2, "last": 3},
                                                            {"title": "Beta", "year": 2015, "season": 1}])})
runq("action=watch_export&bid=s1", browseSingle=[share_dir])
out = os.path.join(share_dir, "watchorder-saga-order.json")
ok(os.path.exists(out), "export writes watchorder-<name>.json into the chosen folder")
pack = json.load(open(out, encoding="utf-8"))
ok(pack["format"] == "tvboxsets-watchorder" and pack["name"] == "Saga Order" and len(pack["entries"]) == 2, "file has the format, name and entries")
ok(pack["entries"][0] == {"title": "Alpha", "year": 2010, "season": 1, "first": 2, "last": 3, "ids": {"imdb": "tt001", "tvdb": "111"}}, "ranges and ids are exported")
ok("/" not in json.dumps(pack) and "poster" not in json.dumps(pack) and "playcount" not in json.dumps(pack), "no paths, artwork or watched state in the file")
store.save({"e": box("Empty", [A])})
runq("action=watch_export&bid=e", browseSingle=[share_dir])
ok(not os.path.exists(os.path.join(share_dir, "watchorder-empty.json")) and not any(k == "ok" for k, _ in D.LOG), "nothing to export: no file is written")
ok(wopack.parse(pack) and wopack.parse({"format": "other", "entries": [{"title": "x"}]}) is None and wopack.parse({"format": wopack.FORMAT, "version": 99, "entries": [{"title": "x"}]}) is None and wopack.parse([]) is None, "parse accepts ours, rejects other, newer and non-objects")
bad = wopack.parse({"format": wopack.FORMAT, "version": 1, "entries": [{"title": ""}, "junk", {"title": "Ok", "year": "2001", "season": "2", "first": "x"}]})
ok(bad and bad["entries"] == [{"title": "Ok", "year": 2001, "season": 2}], "junk entries are dropped and values cleaned")

# Someone else's library: Alpha has a different year and title spelling but the same imdb id; Beta is absent
xbmc.LIB[:] = [dict(xbmc.LIB[0], title="Alpha (US)", year=2011, tvshowid=1)]
store.save({})
runq("action=watch_import", browseSingle=[out], select=[0])
imp = store.load()
iid = store.find_by_name(imp, "Saga Order")
ok(iid and [r["title"] for r in imp[iid]["shows"]] == ["Alpha (US)", "Beta"], "import creates the boxset; matched by id the library's own title/year is used")
ok(imp[iid]["watch"][0] == {"title": "Alpha (US)", "year": 2011, "season": 1, "first": 2, "last": 3}, "the range survives the import")
ok(any(k == "ok" and "Beta" in str(v) and "not in your library" in str(v) for k, v in D.LOG), "the summary names what is missing")
runq("action=watch_import", browseSingle=[out], select=[0], yesno=[False])
ok(len(store.load()) == 1 and len(store.load()[iid]["watch"]) == 2, "importing twice into the same boxset asks before replacing; 'no' keeps it as is")
store.save({"z": box("Other", [])})
runq("action=watch_import", browseSingle=[out], select=[1, 0])
ok([e["title"] for e in store.load()["z"]["watch"]] == ["Alpha (US)", "Beta"], "can be put into an existing boxset")
runq("action=watch_import", browseSingle=[out], select=[-1])
ok(len(store.load()) == 1, "cancelling at the menu changes nothing")
junk = os.path.join(share_dir, "junk.json"); open(junk, "w").write("not json")
before = store.load()
runq("action=watch_import", browseSingle=[junk])
ok(store.load() == before and any(k == "ok" for k, _ in D.LOG), "a file that isn't a watch order is refused with a message")
runq("action=watch_import", browseSingle=[""])
ok(store.load() == before, "no file chosen: nothing happens")
ok("Import a watch order file..." in [l for l, _ in main.menu_entries()] and "Export a watch order file..." in [l for l, _ in main.menu_entries()], "the Boxsets menu offers import and export")
store.save({"s1": dict(box("Saga Order", [A]), watch=[{"title": "Alpha", "year": 2010, "season": 1}]), "n": box("No Order", [A])})
os.remove(out)
D.Q.clear(); D.Q.update({"select": [0], "browseSingle": [share_dir]}); main.watch_export_pick()
ok(os.path.exists(out), "Boxsets menu export: lists only boxsets with a watch order and saves the chosen one")
before = store.load()
D.Q.clear(); D.Q.update({"select": [-1]}); main.watch_export_pick()
ok(store.load() == before, "cancelling the export picker does nothing")
ok("action=watch_export" in run_script("ctx_watch_export.py"), "export context script")
ok(vis.get("ctx_watch_export.py") and "action=watch" in vis["ctx_watch_export.py"], "the export entry is shown in the watch order view")
xbmc.LIB[:] = saved_lib; xbmc.MOVIES[:] = saved_movies; store.save(saved_store)

print("== the skin copy updates itself when the add-on needs it to")
import skinupdate  # noqa: E402
sk_xml = os.path.join(ROOT, "home/addons/skin.estuary.boxsets/xml")
ok(os.path.isdir(sk_xml), "(a Boxsets skin copy exists from the earlier tests)")
inc_path = os.path.join(sk_xml, "Includes_TvBoxsets.xml")
if os.path.exists(inc_path):
    inc_now = open(inc_path, encoding="utf-8").read()
    skinpatch.patch_badges(sk_xml)
    ok(skinupdate.current() and skinupdate.run() is False, "an up-to-date copy is left alone")
    old = open(inc_path, encoding="utf-8").read().replace(skinpatch.BADGE_MARKER, "tvboxsets-badge v6")
    open(inc_path, "w", encoding="utf-8").write(old)
    ok(not skinupdate.current(), "a copy from an older add-on version is out of date")
    xbmcaddon.SETTINGS["auto_skin_update"] = False
    ok(skinupdate.run() is False and not skinupdate.current(), "with the setting off nothing is changed")
    xbmcaddon.SETTINGS["auto_skin_update"] = True
    xbmc.SKIN = "skin.estuary"; xbmc.BUILTINS.clear()
    ok(skinupdate.run() is True and skinupdate.current(), "with the setting on, the service patches the copy by itself")
    ok(not any("ReloadSkin" in b for b in xbmc.BUILTINS), "...and does not reload the screen when you are in a different skin")
    open(inc_path, "w", encoding="utf-8").write(old)
    xbmc.SKIN = "skin.estuary.boxsets"; xbmc.BUILTINS.clear()
    ok(skinupdate.run() is True and any("ReloadSkin" in b for b in xbmc.BUILTINS), "if the Boxsets skin is the one in use it is reloaded once")
    xbmc.SKIN = "skin.estuary"
    ok(skinupdate.run() is False, "and then there is nothing more to do")
    svc_old = open(inc_path, encoding="utf-8").read().replace(skinpatch.BADGE_MARKER, "tvboxsets-badge v6")
    open(inc_path, "w", encoding="utf-8").write(svc_old)
    service.run()
    ok(skinupdate.current(), "the service does it when Kodi starts")
import shutil as _sh
_sh.rmtree(os.path.join(ROOT, "home/addons/skin.estuary.boxsets_absent"), ignore_errors=True)

print("== sorting a boxset by release year")
F1_ = {"title": "Film One", "year": 2012, "type": "movie"}
store.save({"yr": box("Years", [G, F1_, {"title": "Zeta", "year": 1999}, A, B])})
def order_of(bid):
    return [r["title"] for r, _ in library.ordered_entries(store.load()[bid], library.Library())]
ok(order_of("yr") == ["Alpha", "Beta", "Film One", "Gamma", "Zeta"], "A to Z is still the default")
runq("action=reorder&bid=yr", select=[1])
ok(order_of("yr") == ["Zeta", "Alpha", "Film One", "Beta", "Gamma"], "oldest first: shows and movies mixed by release year (a missing item uses its saved year)")
runq("action=reorder&bid=yr", select=[2])
ok(order_of("yr") == ["Gamma", "Beta", "Film One", "Alpha", "Zeta"], "newest first")
store.save({"yr": dict(store.load()["yr"], shows=store.load()["yr"]["shows"] + [{"title": "Nodate", "year": 0}])})
ok(order_of("yr")[-1] == "Nodate", "items with no year always go last")
runq("action=reorder&bid=yr", select=[0])
ok("sort" not in store.load()["yr"] and order_of("yr")[0] == "Alpha", "A to Z puts it back")
runq("action=reorder&bid=yr", select=[1]); runq("action=reorder&bid=yr", select=[4, 0, -1], numeric=["1"])
ok(store.load()["yr"]["manual_order"] is True, "Arrange manually still works after a year sort")

print("== progress label on boxset tiles")
store.save({"pg": box("Progress", [A, G]), "pc": box("Done", [B])})
tiles = {t[0].label: t[0] for t in run("")}
ok(tiles["Progress"].props.get("boxset_progress") == "4 of 15 watched", "a boxset tile carries 'x of y watched'")
ok(tiles["Done"].props.get("boxset_progress") == "[COLOR lightgreen]Complete[/COLOR]", "...and 'Complete' when everything is watched")
store.save({"em": box("Nothing", [])})
ok("boxset_progress" not in [t[0] for t in run("")][0].props, "an empty boxset has no progress label")
pdir = os.path.join(ROOT, "progress-skin")
shutil.copytree(os.path.join(HERE, "fixtures", "xml"), pdir)
skinpatch.patch_badges(pdir)
xdir = pdir
pv2 = open(os.path.join(xdir, "View_54_InfoWall.xml"), encoding="utf-8").read()
ok(pv2.count('content="TvBoxsetsProgress"') == 0, "the skin no longer draws our own progress pill (Kodi's own badge already shows it)")
ok(open(os.path.join(xdir, "View_501_Banner.xml"), encoding="utf-8").read().count('TvBoxsetsProgress"') == 0, "...but not on banners, which have their own title strip")

print("== progress for skins: WatchedEpisodePercent, PercentPlayed, play count, last played")
saved_movies = [dict(m) for m in xbmc.MOVIES]; saved_lib = [dict(s) for s in xbmc.LIB]
xbmc.LIB[0].update({"lastplayed": "2026-11-20 20:00:00", "playcount": 0})
xbmc.LIB[1].update({"lastplayed": "2026-10-01 20:00:00", "playcount": 2})
xbmc.MOVIES[:] = [{"movieid": 30, "title": "Half Film", "year": 2019, "art": {}, "plot": "", "genre": [], "studio": [], "tag": [],
                   "playcount": 3, "lastplayed": "2026-11-25 21:00:00", "resume": {"position": 1800.0, "total": 6000.0}}]
store.save({"pp": box("Percent", [A, B]), "pd": box("AllDone", [B])})
tiles = {t[0].label: t[0] for t in run("")}
pt = tiles["Percent"]
ok(pt.props.get("WatchedEpisodePercent") == "67" and pt.props.get("NumEpisodes") == "18", "a boxset tile has Kodi's WatchedEpisodePercent (12 of 18 = 67) and NumEpisodes")
ok("ResumePoint" not in pt.tag.d, "...but no resume point: ListItem.PercentPlayed is for movies and episodes only")
ok(pt.tag.d.get("LastPlayed") == "2026-11-20 20:00:00", "...and the most recent last-played date of its items")
dt = tiles["AllDone"]
ok(dt.props.get("WatchedEpisodePercent") == "100" and "ResumePoint" not in dt.tag.d and dt.tag.d.get("Playcount") == 1,
   "a finished boxset: 100%, no resume point, marked watched")
store.save({"pq": box("Inside", [A, B]) })
d = store.load(); d["pq"]["shows"].append({"title": "Half Film", "year": 2019, "type": "movie"}); store.save(d)
inside = {t[0].getVideoInfoTag().d.get("Title"): t[0] for t in run("action=open&bid=pq")}
alpha = inside["Alpha"]
ok(alpha.props.get("WatchedEpisodePercent") == "40" and "ResumePoint" not in alpha.tag.d, "a show inside a boxset has its percentage (4 of 10) and no resume point")
ok(inside["Beta"].tag.d.get("Playcount") == 2 and inside["Beta"].props.get("WatchedEpisodePercent") == "100", "a finished show keeps its real play count")
film = [li for title, li in inside.items() if "Half Film" in (title or "")][0]
ok(film.tag.d.get("ResumePoint") == 1800.0 and film.tag.d.get("Playcount") == 3 and film.tag.d.get("LastPlayed") == "2026-11-25 21:00:00",
   "a movie inside a boxset has its real resume point, play count and last played")
xbmc.MOVIES[:] = saved_movies; xbmc.LIB[:] = saved_lib

print("== widgets folder for Skin Shortcuts")
store.save({"w1": box("Saga", [A])})
ok(not any(t[0].label == "Widgets" for t in run("")), "browsing the add-on normally shows no Widgets folder")
xbmc.COND["Window.IsActive(videos)"] = False
root = run("")
wf = [t for t in root if t[0].label == "Widgets"]
ok(len(wf) == 1 and wf[0][2] is True and wf[0][1].endswith("action=widgets"), "a skin's menu editor browsing the add-on sees a Widgets folder")
ok(not any(t[0].label == "Widgets" for t in run("action=widget")), "...but never inside the home row itself")
xbmc.COND["Window.IsActive(videos)"] = True
ws = run("action=widgets")
ok([t[1] for t in ws] == [skinpatch.WIDGET_PATH, skinpatch.WIDGET_CONTINUE_PATH, skinpatch.WIDGET_NEXT_PATH] and all(t[2] for t in ws),
   "it holds the TV Boxsets, Continue watching and Next up rows, with the same paths (and reload part) the Boxsets skin uses")
ok(all("$INFO[Window(Home).Property(" in t[1] for t in ws), "...so they refresh when you watch something, like the Boxsets skin's rows")
ok(run("action=widget&filter=in_progress&reload=$INFO[Window(Home).Property(x)]") is not None, "the reload part is ignored when a row is opened")

print("== new items go to the bottom of a manual order; removed items leave it")
import heal, healthcheck as _hc2  # noqa: E402
saved_lib_h = [dict(s) for s in xbmc.LIB]; saved_mov_h = [dict(m) for m in xbmc.MOVIES]
xbmc.LIB[:] = [{"tvshowid": 1, "title": "Alpha", "year": 2010, "art": {}, "episode": 10, "watchedepisodes": 4, "uniqueid": {"tvdb": "111"}},
               {"tvshowid": 2, "title": "Beta", "year": 2015, "art": {}, "episode": 8, "watchedepisodes": 8, "uniqueid": {"tvdb": "222"}},
               {"tvshowid": 3, "title": "Zeta", "year": 2020, "art": {}, "episode": 5, "watchedepisodes": 0, "uniqueid": {"tvdb": "333"}}]
xbmc.MOVIES[:] = [{"movieid": 7, "title": "Aardvark Film", "year": 2007, "art": {}, "playcount": 0, "uniqueid": {"imdb": "tt7"}},
                  {"movieid": 8, "title": "Middle Film", "year": 2008, "art": {}, "playcount": 0, "uniqueid": {"imdb": "tt8"}}]
mo = box("Manual", [{"title": "Beta", "year": 2015}, {"title": "Alpha", "year": 2010}])
mo["manual_order"] = True; mo["order"] = [{"title": "Beta", "year": 2015}, {"title": "Alpha", "year": 2010}]
store.save({"mo": mo})
d = store.load()
library.set_member(d["mo"], {"title": "Aardvark Film", "year": 2007, "type": "movie"}, xbmc.MOVIES[0], True)
library.set_member(d["mo"], {"title": "Zeta", "year": 2020}, xbmc.LIB[2], True)
library.set_member(d["mo"], {"title": "Middle Film", "year": 2008, "type": "movie"}, xbmc.MOVIES[1], True)
store.save(d)
ok([i["title"] for _, i in library.ordered_entries(store.load()["mo"], library.Library())] == ["Beta", "Alpha", "Aardvark Film", "Zeta", "Middle Film"],
   "items added to a hand-arranged boxset go to the bottom, in the order added (movies and shows alike)")
d = store.load(); library.set_member(d["mo"], {"title": "Zeta", "year": 2020}, xbmc.LIB[2], False); store.save(d)
ok(all(r["title"] != "Zeta" for r in store.load()["mo"]["order"]), "removing an item takes it out of the manual order too")

print("== Check my boxsets: leftovers in a manual order")
d = store.load(); d["mo"]["order"].insert(1, {"title": "Old Name", "year": 2021}); store.save(d)
rep_h = _hc2.scan(store.load(), library.Library())
ok(rep_h["order_stale"] == [("Manual", "Old Name (2021)")] and "Leftovers in a manual order" in _hc2.text(rep_h), "a leftover order entry is reported")
d = store.load(); n_ = _hc2.clean_order(d, library.Library())
ok(n_ == 1 and [r["title"] for r in d["mo"]["order"]] == ["Beta", "Alpha", "Aardvark Film", "Middle Film"], "...and cleaned, keeping the rest of the order")
store.save(d)

print("== follow renames in Kodi's library")
wo = box("Watch", [{"title": "Alpha", "year": 2010}, {"title": "Beta", "year": 2015}, {"title": "Middle Film", "year": 2008, "type": "movie"}])
wo["manual_order"] = True; wo["order"] = [{"title": "Middle Film", "year": 2008, "type": "movie"}, {"title": "Alpha", "year": 2010}, {"title": "Beta", "year": 2015}]
wo["watch"] = [{"title": "Alpha", "year": 2010, "season": 1}, {"title": "Middle Film", "year": 2008, "type": "movie"}, {"title": "Alpha", "year": 2010, "season": 2, "first": 3}]
d = store.load(); d["wo"] = wo; store.save(d)
if os.path.exists(heal.KNOWN_FILE):
    os.remove(heal.KNOWN_FILE)
ok(heal.run() == [] and os.path.exists(heal.KNOWN_FILE), "the service learns which library items the boxsets hold")
before = open(store.DATA_FILE).read()
xbmc.LIB[0]["title"] = "Alpha: Reborn"          # renamed in Kodi (same library item, same TVDb id)
xbmc.MOVIES[1].update({"title": "Middle Film: Director's Cut", "year": 2009})
done = heal.run()
d = store.load()
ok(sorted(done) == sorted([("Manual", "Alpha", "Alpha: Reborn"), ("Watch", "Alpha", "Alpha: Reborn"),
                           ("Manual", "Middle Film", "Middle Film: Director's Cut"), ("Watch", "Middle Film", "Middle Film: Director's Cut")]),
   "a renamed show and movie are followed in every boxset that holds them")
ok([r["title"] for r in d["wo"]["shows"]] == ["Alpha: Reborn", "Beta", "Middle Film: Director's Cut"] and d["wo"]["shows"][2]["year"] == 2009,
   "...the boxset's items get the new title (and year)")
ok([r["title"] for r in d["wo"]["order"]] == ["Middle Film: Director's Cut", "Alpha: Reborn", "Beta"], "...and the manual order keeps its place")
ok(d["wo"]["watch"] == [{"title": "Alpha: Reborn", "year": 2010, "season": 1}, {"title": "Middle Film: Director's Cut", "year": 2009, "type": "movie"},
                        {"title": "Alpha: Reborn", "year": 2010, "season": 2, "first": 3}], "...and the watch order keeps its seasons and ranges")
ok([i["title"] for _, i in library.ordered_entries(d["wo"], library.Library())] == ["Middle Film: Director's Cut", "Alpha: Reborn", "Beta"],
   "nothing goes missing from the boxset")
ok(heal.run() == [], "running again changes nothing")
xbmc.LIB[1].update({"title": "Not Beta At All", "uniqueid": {"tvdb": "999"}})  # the library row now holds a different show
ok(heal.run() == [] and any(r["title"] == "Beta" for r in store.load()["wo"]["shows"]), "a different show under the same library id is not mistaken for a rename")
xbmc.LIB[1].update({"title": "Beta", "uniqueid": {"tvdb": "222"}})
heal.run()
xbmc.LIB[1].update({"tvshowid": 42, "title": "Beta (US)"})  # removed and scanned again: new library id, same TVDb id
ok(("Watch", "Beta", "Beta (US)") in heal.run(), "a show scanned in again under a new name is found by its TVDb id")
xbmc.LIB[:] = []; xbmc.MOVIES[:] = []
ok(heal.run() == [] and any(r["title"] == "Beta (US)" for r in store.load()["wo"]["shows"]), "with the library empty (drive offline) nothing is touched")
xbmc.LIB[:] = saved_lib_h; xbmc.MOVIES[:] = saved_mov_h
ok(hasattr(service, "follow_renames") and "heal_debounce" in open(service.__file__).read(), "the service follows renames at start and after library changes")

print("== Kodi smart playlists as boxsets")
import playlists, xbmcvfs, healthcheck as _hc, libnodes as _ln  # noqa: E402
saved_lib_pl = [dict(s) for s in xbmc.LIB]; saved_movies_pl = [dict(m) for m in xbmc.MOVIES]
xbmc.LIB[:] = [{"tvshowid": 1, "title": "Alpha", "year": 2010, "art": {}, "episode": 10, "watchedepisodes": 4, "genre": [], "studio": [], "tag": []},
               {"tvshowid": 2, "title": "Beta", "year": 2015, "art": {}, "episode": 8, "watchedepisodes": 8, "genre": [], "studio": [], "tag": []},
               {"tvshowid": 3, "title": "Gamma", "year": 2020, "art": {}, "episode": 5, "watchedepisodes": 0, "genre": [], "studio": [], "tag": []}]
xbmc.MOVIES[:] = [{"movieid": 7, "title": "Film Seven", "year": 2007, "art": {}, "playcount": 0, "genre": [], "studio": [], "tag": []}]
pdir = xbmcvfs.translatePath(playlists.VIDEO_DIR); os.makedirs(pdir, exist_ok=True)
def xsp(fname, kind, name=None):
    body = '<?xml version="1.0" encoding="UTF-8"?>\n<smartplaylist type="{}">{}<match>all</match></smartplaylist>'.format(
        kind, "<name>{}</name>".format(name) if name else "")
    with open(os.path.join(pdir, fname), "w", encoding="utf-8") as f:
        f.write(body)
xsp("crime.xsp", "tvshows", "Crime Shows"); xsp("films.xsp", "movies", "Old Films"); xsp("eps.xsp", "episodes")
xsp("songs.xsp", "songs", "Songs"); xsp("mv.xsp", "musicvideos", "Clips")
with open(os.path.join(pdir, "broken.xsp"), "w") as f:
    f.write("<smartplaylist type=")
with open(os.path.join(pdir, "notes.txt"), "w") as f:
    f.write("x")
P = playlists.VIDEO_DIR
xbmc.PLAYLISTS.clear(); xbmc.PLAYLISTS.update({
    P + "crime.xsp": [{"type": "tvshow", "id": 1, "label": "Alpha", "title": "Alpha", "year": 2010},
                      {"type": "tvshow", "id": 3, "label": "Gamma", "title": "Gamma", "year": 2020},
                      {"type": "unknown", "label": "Drama", "file": "videodb://x/", "filetype": "directory"}],
    P + "films.xsp": [{"type": "movie", "id": 7, "label": "Film Seven", "title": "Film Seven", "year": 2007}],
    P + "eps.xsp": [{"type": "episode", "id": 101, "label": "1x01", "title": "Pilot", "tvshowid": 2},
                    {"type": "episode", "id": 102, "label": "1x02", "title": "Two", "tvshowid": 2},
                    {"type": "episode", "id": 103, "label": "1x01", "title": "Start", "tvshowid": 3}],
})
found = playlists.available()
ok([p["name"] for p in found] == ["Crime Shows", "eps", "Old Films"], "lists video smart playlists A to Z (name from the file, else the file name); songs, music videos and broken files are left out")
ok({p["name"]: p["type"] for p in found} == {"Crime Shows": "tvshows", "eps": "episodes", "Old Films": "movies"}, "...with their type")

store.save({})
runq("action=create_playlist", select=[0], input=["Crime"])
data = store.load(); cb = store.find_by_name(data, "Crime")
ok(cb and data[cb]["playlist"] == {"path": P + "crime.xsp", "name": "Crime Shows", "type": "tvshows"}, "create a boxset from a smart playlist (the name can be changed)")
lib = library.Library()
ok([i["title"] for _, i in library.ordered_entries(data[cb], lib)] == ["Alpha", "Gamma"], "its contents are what Kodi's playlist matches (folders in the result are ignored)")
ok(store.is_smart(data[cb]) and library.is_member(data[cb], {"title": "Alpha", "year": 2010}) and not library.is_member(data[cb], {"title": "Beta", "year": 2015}),
   "it counts as a smart boxset, and membership follows the playlist")
tiles = {t[0].label: t[0] for t in run("")}
ok("Kodi smart playlist: Crime Shows" in tiles["Crime"].tag.d["Plot"] and tiles["Crime"].props["TotalEpisodes"] == "15", "the tile says which playlist it uses, with the matched shows' progress")
xbmc.PLAYLISTS[P + "crime.xsp"].append({"type": "tvshow", "id": 2, "title": "Beta", "year": 2015})
ok([i["title"] for _, i in library.ordered_entries(store.load()[cb], library.Library())] == ["Alpha", "Gamma", "Beta"], "it is live: change the playlist in Kodi and the boxset follows (in the playlist's order)")
xbmc.PLAYLISTS[P + "crime.xsp"].pop()
xbmc.PLAYLISTS[P + "crime.xsp"].reverse()  # the playlist sorts newest first
ok([i["title"] for _, i in library.ordered_entries(store.load()[cb], library.Library())] == ["Gamma", "Alpha"], "items keep the playlist's own order, not A to Z")
D.Q.clear()
runq("action=reorder&bid=" + cb, select=[1])
ok(store.load()[cb].get("sort") == "az" and [i["title"] for _, i in library.ordered_entries(store.load()[cb], library.Library())] == ["Alpha", "Gamma"],
   "Change show order offers A to Z instead")
runq("action=reorder&bid=" + cb, select=[0])
ok("sort" not in store.load()[cb] and [i["title"] for _, i in library.ordered_entries(store.load()[cb], library.Library())] == ["Gamma", "Alpha"],
   "...and back to the playlist's order (listed first, for playlist boxsets only)")
runq("action=reorder&bid=" + cb, select=[2])
ok(store.load()[cb].get("sort") == "year", "the other orders shift down one place for playlist boxsets")
d = store.load(); d[cb].pop("sort"); store.save(d)
xbmc.PLAYLISTS[P + "crime.xsp"].reverse()
d = store.load(); library.set_member(d[cb], {"title": "Gamma", "year": 2020}, xbmc.LIB[2], False); store.save(d)
ok([i["title"] for _, i in library.ordered_entries(store.load()[cb], library.Library())] == ["Alpha"] and store.load()[cb]["excluded"] == [{"title": "Gamma", "year": 2020}],
   "removing a matched show leaves it out from then on, like a smart boxset")
d = store.load(); store.add_refs(d[cb], [{"title": "Beta", "year": 2015}]); store.save(d)
ok([i["title"] for _, i in library.ordered_entries(store.load()[cb], library.Library())] == ["Alpha", "Beta"], "shows added by hand come after the playlist's")

rpc_before = len(xbmc.RPC_LOG); lib2 = library.Library()
library.ordered_entries(store.load()[cb], lib2); library.ordered_entries(store.load()[cb], lib2)
ok(sum(1 for m, _ in xbmc.RPC_LOG[rpc_before:] if m == "Files.GetDirectory") == 1, "Kodi is asked once per library snapshot, not once per lookup")

runq("action=create_playlist", select=[2], input=["Films"])
fb = store.find_by_name(store.load(), "Films")
ok([(library.media_of(r), i["title"]) for r, i in library.ordered_entries(store.load()[fb], library.Library())] == [("movie", "Film Seven")], "a movie playlist gives a movie boxset")
ok(_ln.kinds(store.load()[fb]) == ["movies"] and _ln.kinds(store.load()[cb]) == ["tvshows"], "library menu nodes use the playlist's type")
runq("action=create_playlist", select=[1], input=["Episodes"])
eb = store.find_by_name(store.load(), "Episodes")
ok([i["title"] for _, i in library.ordered_entries(store.load()[eb], library.Library())] == ["Beta", "Gamma"], "an episode playlist adds the shows its episodes belong to, each once")
runq("action=create_playlist", select=[0], input=["crime"])
ok(sum(1 for b in store.load().values() if b["name"].lower() == "crime") == 1, "a name that is already used is refused")

runq("action=playlist&bid=" + cb, select=[2])
ok(store.load()[cb]["playlist"]["name"] == "Old Films", "a boxset's playlist can be changed from its right-click menu")
runq("action=playlist&bid=" + cb, select=[3])
ok("playlist" not in store.load()[cb] and "excluded" not in store.load()[cb] and store.load()[cb]["shows"] == [{"title": "Beta", "year": 2015}],
   "...or dropped (the boxset keeps the shows added by hand)")

store.save({"x": {"name": "Crime Shows", "shows": [], "poster": "", "fanart": ""}})
runq("action=import_playlists", yesno=[True])
names = sorted(b["name"] for b in store.load().values())
ok(names == ["Crime Shows", "Old Films", "eps"], "import all: one boxset per playlist, skipping a name that is already used")
ok(any(f.startswith("pre-import-") for f in os.listdir(store.BACKUP_DIR)), "...after saving a copy of the boxsets")
runq("action=import_playlists", yesno=[True])
ok(len(store.load()) == 3 and any("already has a boxset" in m for k, m in D.LOG if k == "ok"), "importing again adds nothing")

ob = store.find_by_name(store.load(), "Old Films")
del xbmc.PLAYLISTS[P + "films.xsp"]
rep_ = _hc.scan(store.load(), library.Library())
ok(rep_["playlist_missing"] == [("Old Films", "Old Films")] and "Old Films" in rep_["smart_empty"] and "can't be read" in _hc.text(rep_),
   "Check my boxsets reports a smart playlist Kodi can't read (deleted or renamed)")
ok(library.ordered_entries(store.load()[ob], library.Library()) == [], "...and the boxset is simply empty meanwhile")

print("== smart playlist order is asked for explicitly; sort by file name")
def xsp_order(fname, order_xml):
    with open(os.path.join(pdir, fname), "w", encoding="utf-8") as f:
        f.write('<smartplaylist type="movies"><name>O</name><match>all</match>{}</smartplaylist>'.format(order_xml))
def sent_sort(fname):
    xbmc.PLAYLISTS[P + fname] = []
    before = len(xbmc.RPC_LOG)
    library.playlist_refs(P + fname)
    calls = [prm for m, prm in xbmc.RPC_LOG[before:] if m == "Files.GetDirectory"]
    return calls[0].get("sort")
xsp_order("o1.xsp", '<order direction="descending">file</order>')
ok(playlists.read(os.path.join(pdir, "o1.xsp"))["order"] == "file", "a playlist's order is read from its file")
ok(sent_sort("o1.xsp") == {"method": "file", "order": "descending", "ignorearticle": False},
   "Kodi is asked to sort the playlist by its own order (here: file name, descending)")
xsp_order("o2.xsp", "")
ok(sent_sort("o2.xsp") is None, "a playlist without an order is left as Kodi returns it")
xsp_order("o3.xsp", "<order>sorttitle</order>")
ok(sent_sort("o3.xsp") == {"method": "sorttitle", "order": "ascending", "ignorearticle": False}, "ascending is the default direction")
xsp_order("o4.xsp", "<order>nonsense</order>")
ok(sent_sort("o4.xsp") is None, "an order Kodi's JSON-RPC doesn't know is not sent (it would make the request fail)")
for f in ("o1.xsp", "o2.xsp", "o3.xsp", "o4.xsp"):
    os.remove(os.path.join(pdir, f)); xbmc.PLAYLISTS.pop(P + f, None)

saved_mv = [dict(m) for m in xbmc.MOVIES]
xbmc.MOVIES[:] = [
    {"movieid": 21, "title": "Iron Man", "year": 2008, "art": {}, "playcount": 0, "file": "E:\\Sets e2\\Iron Man (2008)\\MCU150-Iron Man (2008).mkv"},
    {"movieid": 22, "title": "Captain America", "year": 2011, "art": {}, "playcount": 0, "file": "F:\\Sets\\Captain America (2011)\\MCU9-Captain America (2011).mkv"},
    {"movieid": 23, "title": "Agent Carter", "year": 2015, "art": {}, "playcount": 0, "file": "E:\\Sets e2\\Agent Carter (2015)\\MCU011-Marvel's Agent Carter (2015).mkv"},
    {"movieid": 24, "title": "Nofile", "year": 2001, "art": {}, "playcount": 0}]
store.save({"fs": {"name": "MCU", "shows": [{"title": t_, "year": y_, "type": "movie"} for t_, y_ in
                                            [("Iron Man", 2008), ("Captain America", 2011), ("Agent Carter", 2015), ("Nofile", 2001)]],
                   "poster": "", "fanart": ""}})
runq("action=reorder&bid=fs", select=[3])
ok(store.load()["fs"].get("sort") == "file", "Change show order offers Sort by file name")
ok([i["title"] for _, i in library.ordered_entries(store.load()["fs"], library.Library())] == ["Captain America", "Agent Carter", "Iron Man", "Nofile"],
   "sort by file name follows numbered prefixes (MCU9, MCU011, MCU150), ignores the folder, and puts items with no file last")
xbmc.MOVIES[:] = saved_mv

shutil.rmtree(pdir)
runq("action=create_playlist")
ok(any("No video smart playlists" in m for k, m in D.LOG if k == "ok"), "with no smart playlists it explains how to make one")
ok(any("Kodi smart playlist" in l for l, _ in main.menu_entries()), "the Boxsets menu offers it")
xbmc.PLAYLISTS.clear(); xbmc.LIB[:] = saved_lib_pl; xbmc.MOVIES[:] = saved_movies_pl

print("== check my boxsets")
import healthcheck  # noqa: E402
Z_ = {"title": "Zeta", "year": 1999}
store.save({"hc1": dict(box("Checked", [A, Z_, B, {"title": "Alpha", "year": 2011}]),
                        watch=[{"title": "Alpha", "year": 2010, "season": 1}, {"title": "Zeta", "year": 1999, "season": 1},
                               {"title": "Alpha", "year": 2010, "season": 9}]),
            "hc2": box("Empty one", []), "hc3": dict(box("Smart nothing", []), rules={"media": "tv", "genre": "NoSuchGenre"}),
            "hc4": box("Other", [A])})
hdata = store.load(); hlib = library.Library()
rep = healthcheck.scan(hdata, hlib)
ok([m[1] for m in rep["missing"]] == ["Zeta (1999)"], "reports entries that are not in the library")
ok(len(rep["duplicates"]) == 1 and "Alpha" in rep["duplicates"][0][1], "reports the same library item listed twice (fuzzy year)")
ok(rep["empty"] == ["Empty one"] and rep["smart_empty"] == ["Smart nothing"], "reports empty boxsets and smart rules that match nothing")
ok(rep["watch_no_season"] and "Season 9" in rep["watch_no_season"][0][1], "reports watch order seasons the library doesn't have")
ok(any(label.startswith("Alpha") and set(names) == {"Checked", "Other"} for label, names in rep["shared"]), "lists items that are in several boxsets (information only)")
txt = healthcheck.text(rep)
ok("Not in your library right now (1)" in txt and "Checked: Zeta (1999)" in txt and "In more than one boxset" in txt, "the text report names them")
ok(healthcheck.problems(rep) >= 5 and "No problems found" in healthcheck.text(healthcheck.scan({"x": box("Fine", [A])}, hlib)), "a clean set says so")
before_files = set(os.listdir(store.BACKUP_DIR))
D.Q.clear(); D.Q.update({"select": [1, -1], "yesno": [True]}); main.check_boxsets()
after = store.load()
ok([r["title"] for r in after["hc1"]["shows"]] == ["Alpha", "Beta", "Alpha"], "fix 1 removes the entries that aren't in the library")
ok(any(f.startswith("pre-check-") for f in set(os.listdir(store.BACKUP_DIR)) - before_files), "a pre-check copy of the boxsets is saved first")
ok([e["title"] for e in after["hc1"]["watch"]] == ["Alpha", "Alpha"], "...and the watch order entry for the removed item goes with it")
D.Q.clear(); D.Q.update({"select": [1, -1], "yesno": [True]}); main.check_boxsets()
ok([r["title"] for r in store.load()["hc1"]["shows"]] == ["Alpha", "Beta"], "fix 2 removes the duplicate")
snapshot = store.load()
D.Q.clear(); D.Q.update({"select": [1, -1], "yesno": [False]}); main.check_boxsets()
ok(store.load() == snapshot, "saying no changes nothing")
ok(healthcheck.remove_missing({"q": box("Q", [Z_])}, hlib) == 1, "remove_missing on its own")
class EmptyLib:
    shows, movies = [], []
ok(not healthcheck.library_ready(EmptyLib()), "an empty library (drive offline?) is never treated as 'everything is missing'")
xbmc.LIB_SAVED = list(xbmc.LIB); xbmc.LIB[:] = []; xbmc.MOVIES_SAVED = list(xbmc.MOVIES); xbmc.MOVIES[:] = []
store.save(snapshot); snapshot2 = store.load(); D.LOG.clear()
D.Q.clear(); D.Q.update({"select": [0, -1]}); main.check_boxsets()
ok(store.load() == snapshot2 and any(k == "textviewer" and "looks empty" in str(v) for k, v in D.LOG), "with an empty library no fix is offered and the report says why")
xbmc.LIB[:] = xbmc.LIB_SAVED[:1]; xbmc.MOVIES[:] = xbmc.MOVIES_SAVED; D.LOG.clear()
store.save({"o1": box("Offline", [A, B, G, Z_, {"title": "Eta", "year": 2001}])}); snapshot3 = store.load()
D.Q.clear(); D.Q.update({"select": [0, -1]}); main.check_boxsets()
ok(store.load() == snapshot3 and any(k == "textviewer" and "drive is offline" in str(v) for k, v in D.LOG), "over half missing (a drive offline?): removing is not offered")
xbmc.LIB[:] = xbmc.LIB_SAVED
ok("Check my boxsets (find and fix problems)..." in [l for l, _ in main.menu_entries()], "the Boxsets menu offers it")

print("== diagnostics: operating system label")
xbmc.INFO["System.OSVersionInfo"] = "Busy"
ok(main.os_description() not in ("", "Busy"), "'Busy' from Kodi is replaced by Python's description")
xbmc.INFO["System.OSVersionInfo"] = "Windows 11 (build 22631)"
ok(main.os_description() == "Windows 11 (build 22631)", "a real value from Kodi is kept")
xbmc.INFO.pop("System.OSVersionInfo")

print("== boxset name on its own tile")
store.save({"n1": box("Name Me", [A])})
tiles = run("")
ok(all(t[0].props.get("boxset_tile") == t[0].label for t in tiles if t[0].label == "Name Me"), "each boxset tile carries its name for the skin to draw")
store.save({"n1": dict(box("Name Me", [A]), watch=[{"title": "Alpha", "year": 2010, "season": 1}])})

print("== more smart rules: unwatched, recently added, rating")
import datetime as _dt  # noqa: E402
import rules as R  # noqa: E402
now = _dt.datetime(2026, 10, 28, 12, 0, 0)
show_w = {"title": "S", "year": 2020, "episode": 10, "watchedepisodes": 10, "rating": 8.2, "dateadded": "2026-10-20 08:00:00"}
show_u = dict(show_w, watchedepisodes=3)
mov_u = {"title": "M", "year": 2020, "playcount": 0, "rating": 6.1, "dateadded": "2025-01-01 08:00:00"}
mov_w = dict(mov_u, playcount=2)
ok(R.matches({"unwatched": True}, show_u) and not R.matches({"unwatched": True}, show_w), "unwatched: a show with episodes left")
ok(R.matches({"unwatched": True}, mov_u) and not R.matches({"unwatched": True}, mov_w), "unwatched: a movie not yet played")
ok(R.matches({"added_days": 14}, show_w, now) and not R.matches({"added_days": 7}, show_w, now) and not R.matches({"added_days": 30}, mov_u, now), "recently added: within N days")
ok(not R.matches({"added_days": 30}, {"title": "x"}, now), "...an item with no date added never matches")
ok(R.matches({"rating_min": 8}, show_w) and not R.matches({"rating_min": 8}, mov_u) and not R.matches({"rating_min": 5}, {"title": "x"}), "rating at least: unrated items don't match")
ok(R.matches({"genre": "Drama", "unwatched": True}, dict(show_u, genre=["Drama"])) and not R.matches({"genre": "Drama", "unwatched": True}, dict(show_w, genre=["Drama"])), "new rules combine (AND) with the old ones")
ok(R.has_filters({"unwatched": True}) and R.has_filters({"rating_min": 7}) and not R.has_filters({"media": "tv"}), "any one new rule counts as a rule")
ok(R.describe({"media": "both", "unwatched": True, "added_days": 30, "rating_min": 7.5}) == "TV shows and movies; unwatched only; added in the last 30 days; rating 7.5 or more", "described in words")
store.save({"r": box("Recent", [])})
D.Q.clear(); D.Q.update({"select": [6, 7, 9], "numeric": ["30"]}); main.edit_rules("r")
ok(store.load()["r"].get("rules", {}).get("unwatched") is True and store.load()["r"]["rules"].get("added_days") == 30, "the editor sets unwatched and days")
D.Q.clear(); D.Q.update({"select": [8, 2, 9]}); main.edit_rules("r")
ok(store.load()["r"]["rules"].get("rating_min") == 6, "the editor picks a rating from the list")
D.Q.clear(); D.Q.update({"select": [6, 7, 8, 1, 9], "numeric": [""]}); main.edit_rules("r")
ok(not store.load()["r"]["rules"].get("unwatched") and "added_days" not in store.load()["r"]["rules"] and store.load()["r"]["rules"]["rating_min"] == 5, "toggling off / blank clears them")

print("== boxset poster collage")
import collage  # noqa: E402
from PIL import Image  # noqa: E402
ok(collage.source_path("image://http%3a%2f%2fx.test%2fp.jpg/") == "http://x.test/p.jpg" and collage.source_path("C:/a/p.jpg") == "C:/a/p.jpg" and collage.source_path("image://video@C%3a%5cm.mkv/") == "" and collage.source_path("") == "", "Kodi's image:// wrapping is undone; grabbed video frames are skipped")
for n, cells in ((1, 1), (2, 2), (3, 3), (4, 4), (5, 4), (6, 6)):
    lay = collage.layout(n)
    inside = all(x >= 0 and y >= 0 and x + w <= 600 and y + h <= 900 and w > 0 and h > 0 for x, y, w, h in lay)
    overlap = any(a is not b and a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3] for a in lay for b in lay)
    ok(len(lay) == cells and inside and not overlap, "layout for {} posters: {} cells, inside the poster, no overlap".format(n, cells))
pic_dir = tempfile.mkdtemp()
def png(name, color, size=(200, 300)):
    p = os.path.join(pic_dir, name); Image.new("RGB", size, color).save(p); return p
cols = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0)]
raw = [open(png("p%d.png" % i, c, (200 + 40 * i, 300)), "rb").read() for i, c in enumerate(cols)]
out_png = collage.build(raw)
img = Image.open(__import__("io").BytesIO(out_png))
ok(img.size == (600, 900), "the collage is a 600x900 poster")
ok(img.getpixel((50, 50)) == (255, 0, 0) and img.getpixel((550, 50)) == (0, 255, 0) and img.getpixel((50, 850)) == (0, 0, 255) and img.getpixel((550, 850)) == (255, 255, 0), "four posters fill the four corners, in order")
ok(collage.build([b"junk"]) is None and collage.build([b"junk", raw[0]]) is not None, "undecodable posters are skipped")
saved_lib2 = [dict(x) for x in xbmc.LIB]
for i, item in enumerate(xbmc.LIB[:3]):
    item["art"] = dict(item["art"], poster=png("lib%d.png" % i, cols[i]))
store.save({"c1": box("Collage Me", [A, B, G])})
runq("action=art&bid=c1&kind=poster", select=[3])
poster = store.load()["c1"]["poster"]
ok(poster.endswith(".png") and os.path.exists(poster) and Image.open(poster).size == (600, 900), "the menu makes a collage and sets it as the boxset poster")
first = poster
__import__("time").sleep(1.1)
runq("action=art&bid=c1&kind=poster", select=[3])
second = store.load()["c1"]["poster"]
ok(second != first and not os.path.exists(first) and os.path.exists(second), "making it again replaces the old file (new name, so Kodi's image cache refreshes)")
runq("action=art&bid=c1&kind=poster", select=[2])
ok(store.load()["c1"]["poster"] == "", "Automatic puts things back")
store.save({"c2": box("Single", [A])})
runq("action=art&bid=c2&kind=poster", select=[3])
ok(store.load()["c2"]["poster"] == "", "fewer than two posters: no collage")
runq("action=art&bid=c2&kind=fanart", select=[3])
ok(store.load()["c2"].get("fanart", "") == "", "the collage option is only for posters")
import builtins  # noqa: E402
real_import = builtins.__import__
def no_pil(name, *a, **k):
    if name == "PIL" or name.startswith("PIL."):
        raise ImportError(name)
    return real_import(name, *a, **k)
store.save({"c3": box("No Pil", [A, B])})
builtins.__import__ = no_pil
try:
    runq("action=art&bid=c3&kind=poster", select=[3])
finally:
    builtins.__import__ = real_import
ok(store.load()["c3"]["poster"] == "" and any(k == "ok" and "Pillow" in str(v) for k, v in D.LOG), "without Pillow a clear message explains what to install")
xbmc.LIB[:] = saved_lib2

print("== boxsets in Kodi's own library menu (other skins)")
import libnodes  # noqa: E402
sysvid = os.path.join(ROOT, "xbmc", "system", "library", "video")
os.makedirs(sysvid, exist_ok=True); open(os.path.join(sysvid, "movies.xml"), "w").write("<node/>")
store.save({"t1": box("Tv Only", [A]), "m1": box("Mov & Co", [{"title": "Film One", "year": 2012, "type": "movie"}]),
            "mix": box("Mixed", [B, {"title": "Film Two", "year": 2015, "type": "movie"}]),
            "sm": dict(box("Smart <1>", []), rules={"media": "both", "genre": "Drama"})})
files = libnodes.build()
ok(sorted(files) == sorted(["index.xml", "boxset-t1-tvshows.xml", "boxset-m1-movies.xml", "boxset-mix-tvshows.xml",
                            "boxset-mix-movies.xml", "boxset-sm-tvshows.xml", "boxset-sm-movies.xml"]), "one node per boxset and media type")
ok('field="tag" operator="is"><value>Boxset: Tv Only</value>' in files["boxset-t1-tvshows.xml"] and "<content>tvshows</content>" in files["boxset-t1-tvshows.xml"], "a node filters on the boxset's tag")
ok("<label>Mixed (TV shows)</label>" in files["boxset-mix-tvshows.xml"] and "<label>Tv Only</label>" in files["boxset-t1-tvshows.xml"], "labels name the type only when a boxset has both")
ok("Mov &amp; Co" in files["boxset-m1-movies.xml"] and "Smart &lt;1&gt;" in files["boxset-sm-movies.xml"], "names are XML-escaped")
ET.fromstring(files["boxset-sm-movies.xml"]); [ET.fromstring(v) for v in files.values()]
ok(True, "every file is well-formed XML")
D.Q.clear(); D.Q.update({"yesno": [False]}); libnodes.enable()
ok(not os.path.exists(os.path.join(ROOT, "profile", "library")), "declining writes nothing")
D.Q.clear(); D.Q.update({"yesno": [True]}); libnodes.enable()
lib_dir = os.path.join(ROOT, "profile", "library", "video")
ok(os.path.exists(os.path.join(lib_dir, "movies.xml")), "Kodi's built-in nodes are copied first")
ok(os.path.exists(os.path.join(lib_dir, "tvboxsets", "index.xml")) and len(os.listdir(os.path.join(lib_dir, "tvboxsets"))) == 7, "the TV Boxsets folder is written")
ok(xbmcaddon.SETTINGS.get("library_nodes") is True, "the setting remembers it is on")
store.save({"t1": box("Tv Only", [A])})
libnodes.write()
ok(sorted(os.listdir(os.path.join(lib_dir, "tvboxsets"))) == ["boxset-t1-tvshows.xml", "index.xml"], "deleted boxsets lose their entries")
ok(os.path.exists(os.path.join(lib_dir, "movies.xml")), "...and the built-in nodes are untouched")
D.Q.clear(); D.Q.update({"yesno": [True]}); libnodes.disable()
ok(not os.path.exists(os.path.join(lib_dir, "tvboxsets")) and os.path.exists(os.path.join(lib_dir, "movies.xml")) and not xbmcaddon.SETTINGS["library_nodes"], "removing deletes only our folder")
xbmcaddon.SETTINGS["tag_prefix"] = ""
ok(libnodes.write() is None, "no tag prefix: nothing is written")
xbmcaddon.SETTINGS["tag_prefix"] = "Boxset:"
ok("Add boxsets to Kodi's library menu (other skins)..." in [l for l, _ in main.menu_entries()], "the Boxsets menu offers it")

print("== 'Boxsets...' on a library show or movie")
store.save({"a": box("Alpha Manual", [A]), "b": dict(box("Beta Smart", []), rules={"media": "tv", "genre": "Drama"}), "c": box("Gamma Only", [G])})
snap = lambda: nomod(store.load())  # noqa: E731
xbmc.INFO.clear(); xbmc.INFO.update({"ListItem.DBID": "1", "ListItem.DBType": "tvshow"})
before = snap()
runq("context", multiselect=[[0, 1]]); D.Q.clear(); D.Q.update({"multiselect": [[0, 1]]}); context.main()
ok(D.LAST_MULTI["preselect"] == [0, 1] and D.LAST_MULTI["options"] == ["Alpha Manual", "Beta Smart  (smart)", "Gamma Only", "[B]+ New boxset...[/B]"], "dialog lists every boxset, ticking the ones it is already in (manual and smart)")
ok(snap() == before, "leaving the ticks as they were changes nothing")
D.Q.clear(); D.Q.update({"multiselect": [None]}); context.main()
ok(snap() == before, "cancelling changes nothing")
D.Q.clear(); D.Q.update({"multiselect": [[0]]}); context.main()
b = store.load()
ok(b["b"]["excluded"][0]["title"] == "Alpha" and b["a"]["shows"] == [A], "unticking a smart boxset leaves the item out of it from now on")
D.Q.clear(); D.Q.update({"multiselect": [[0]]}); context.main()
ok(D.LAST_MULTI["preselect"] == [0], "it now shows as not in the smart boxset")
D.Q.clear(); D.Q.update({"multiselect": [[0, 1]]}); context.main()
ok("excluded" not in store.load()["b"], "ticking it again lifts the exclusion")
D.Q.clear(); D.Q.update({"multiselect": [[1]]}); context.main()
b = store.load()
ok(b["a"]["shows"] == [] and not b["b"].get("excluded") and b["b"]["rules"], "unticking a hand-picked boxset removes the entry; the smart one still matches")
D.Q.clear(); D.Q.update({"multiselect": [[1, 2]]}); context.main()
ok([r["title"] for r in store.load()["c"]["shows"]] == ["Gamma", "Alpha"], "ticking another boxset adds the item to it")
D.Q.clear(); D.Q.update({"multiselect": [[]]}); context.main()
b = store.load()
ok(b["a"]["shows"] == [] and b["c"]["shows"] == [G] and b["b"]["excluded"][0]["title"] == "Alpha", "confirming with nothing ticked takes it out of everything")
xbmc.INFO.clear(); xbmc.INFO.update({"ListItem.DBID": "10", "ListItem.DBType": "movie"})
D.Q.clear(); D.Q.update({"multiselect": [[0]]}); context.main()
ref = store.load()["a"]["shows"][0]
ok(ref["title"] == "Film One" and ref["type"] == "movie", "works for movies too (stored as a movie)")


print("== badge pictures (a fresh numbered folder for every change)")
on_src = os.path.join(ADDON, "resources", "badge.png")
ok(open(on_src, "rb").read(8) == b"\x89PNG\r\n\x1a\n", "the badge picture is a real PNG")
bd = os.path.join(ROOT, "badge-unit")
ok(badges.sync_files({("tvshow", 1), ("movie", 10)}, bd, on_src) == (1, True, 2), "the first sync builds folder r1 for 2 items")
ok(sorted(os.listdir(os.path.join(bd, "r1"))) == ["movie_10.png", "movie_10_name.png", "tvshow_1.png", "tvshow_1_name.png"]
   and open(os.path.join(bd, "r1", "tvshow_1.png"), "rb").read() == open(on_src, "rb").read()
   and open(os.path.join(bd, "r1", "tvshow_1_name.png"), "rb").read() == open(on_src, "rb").read(), "each item gets <type>_<id>.png and <type>_<id>_name.png (the plain icon when no names are given)")
ok(badges.sync_files({("tvshow", 1), ("movie", 10)}, bd, on_src) == (1, False, 2) and not os.path.exists(os.path.join(bd, "r2")), "nothing changed: same folder, no new revision")
ok(badges.sync_files({("tvshow", 1)}, bd, on_src) == (2, True, 1) and sorted(os.listdir(os.path.join(bd, "r2"))) == ["tvshow_1.png", "tvshow_1_name.png"], "a change builds r2 holding only the items that are still in a boxset (no file at all for the others)")
ok(os.path.isdir(os.path.join(bd, "r1")), "the previous folder is kept for a while")
open(os.path.join(bd, "tvshow_5.png"), "wb").write(b"old")       # a flat file left by an earlier version
ok(badges.sync_files({("tvshow", 1), ("tvshow", 2)}, bd, on_src)[0] == 3 and not os.path.exists(os.path.join(bd, "r1")) and os.path.isdir(os.path.join(bd, "r2")), "older folders are removed once newer ones exist")
ok(not os.path.exists(os.path.join(bd, "tvshow_5.png")), "flat pictures left by earlier versions (which could show stale badges) are cleaned up")
ok(badges.current_rev(bd) == 3, "the current revision is remembered")
with open(os.path.join(bd, "state.json"), "w") as f:
    f.write("{damaged")
os.makedirs(os.path.join(bd, "r7"))
ok(badges.sync_files({("tvshow", 1)}, bd, on_src)[0] == 8, "a damaged state file can never reuse an old folder number (that would show stale pictures): it continues after the highest folder")

print("== the label goes when you take the show out of the wrong boxset")
xbmc.MOVIES = [
    {"movieid": 10, "title": "Film One", "year": 2012, "art": {}, "plot": "", "genre": ["Drama"], "studio": [], "tag": [], "playcount": 0},
    {"movieid": 11, "title": "Film Two", "year": 2015, "art": {}, "plot": "", "genre": ["Action"], "studio": [], "tag": [], "playcount": 1},
]
xbmc.LIB[0]["tag"], xbmc.LIB[2]["tag"] = ["Franchise"], ["Franchise"]
atlas0 = labelimg.load_atlas(os.path.join(ADDON, "resources", "glyphs.json.z"))
rev_path = lambda: os.path.join(store.BADGE_DIR, "r%s" % xbmcgui.Window(10000).getProperty(skinpatch.BADGE_REV_PROPERTY))  # noqa: E731
skin_url = lambda name: (skinpatch.BADGE_DIR_SPECIAL + "/" + name).replace("$INFO[Window(Home).Property(%s)]" % skinpatch.BADGE_REV_PROPERTY, xbmcgui.Window(10000).getProperty(skinpatch.BADGE_REV_PROPERTY))  # noqa: E731
shutil.rmtree(store.BADGE_DIR, ignore_errors=True)
store.save({"w": box("Wrong", [A])})
r1 = badges.sync_badges()
label_wrong = open(os.path.join(rev_path(), "tvshow_1_name.png"), "rb").read()
url_wrong = skin_url("tvshow_1_name.png")
ok(r1[1] and label_wrong == labelimg.render_label(atlas0, "Wrong")[0], "put into the wrong boxset: the poster picture says 'Wrong'")
store.save({"w": box("Wrong", [])})
r2 = badges.sync_badges()
ok(r2[0] == r1[0] + 1 and not os.path.exists(os.path.join(rev_path(), "tvshow_1_name.png")) and not os.path.exists(os.path.join(rev_path(), "tvshow_1.png")), "taken out again: the new folder has no picture for it")
url_removed = skin_url("tvshow_1_name.png")
ok(url_removed != url_wrong and "/r%d/" % r2[0] in url_removed, "the address the skin reads CHANGES, so Kodi can't keep showing the old label: %s" % url_removed.split("badges/")[1])
store.save({"w": box("Wrong", []), "r": box("Right", [A])})
r3 = badges.sync_badges()
ok(open(os.path.join(rev_path(), "tvshow_1_name.png"), "rb").read() == labelimg.render_label(atlas0, "Right")[0] and skin_url("tvshow_1_name.png") not in (url_wrong, url_removed), "put into the right boxset: the new picture says 'Right' at yet another address")
store.save({"w": box("Wrong", [A]), "r": box("Right", [A])})
badges.sync_badges()
ok(open(os.path.join(rev_path(), "tvshow_1_name.png"), "rb").read() == labelimg.render_label(atlas0, "Right +1")[0], "in two boxsets it reads 'Right +1'")
store.save({"w": box("Wrong", []), "r": box("Right", [A])})
badges.sync_badges()
ok(open(os.path.join(rev_path(), "tvshow_1_name.png"), "rb").read() == labelimg.render_label(atlas0, "Right")[0], "...and back to 'Right' when the wrong one is removed")
ok(badges.sync_badges()[1] is False and skin_url("tvshow_1_name.png") == skin_url("tvshow_1_name.png"), "a sync with nothing to change keeps the same address (no needless reloads)")

store.save({"k1": box("Kept", [A, F1, {"title": "Ghost", "year": 1990}]),
            "k2": dict(box("Auto", []), rules={"media": "tv", "genre": "Comedy"})})
xbmc.RPC_LOG.clear()
res = badges.sync_badges()
icons = lambda: sorted(n for n in os.listdir(rev_path()) if not n.endswith("_name.png"))  # noqa: E731
ok(res[1] and icons() == ["movie_10.png", "tvshow_1.png", "tvshow_2.png"], "saved entries and smart matches get pictures (missing items skipped): %s" % icons())
gets = [p for m, p in xbmc.RPC_LOG if m in ("VideoLibrary.GetTVShows", "VideoLibrary.GetMovies")]
ok(all("art" not in p["properties"] and "plot" not in p["properties"] for p in gets), "the badge check asks Kodi for the light set of fields (no artwork or plots)")
store.save({"k1": box("Kept", [A])})
badges.sync_badges()
ok(icons() == ["tvshow_1.png"], "removing items from boxsets removes their pictures")
xbmcaddon.SETTINGS["show_badges"] = False
badges.sync_badges()
ok(icons() == [], "turning the setting off leaves no pictures, and the skin address changes straight away")
xbmcaddon.SETTINGS["show_badges"] = True
badges.sync_badges()
ok(icons() == ["tvshow_1.png"], "and back on again")
shutil.rmtree(store.BADGE_DIR, ignore_errors=True)
runq("action=menu", select=[[l for l, _ in main.menu_entries()].index("Refresh the boxset badges")])
ok(os.path.exists(os.path.join(rev_path(), "tvshow_1.png")), "choosing 'Refresh the boxset badges' in the menu rebuilds the pictures")
ok("Refresh the boxset badges" in [l for l, _ in main.menu_entries()], "'Refresh the boxset badges' is in the Boxsets menu")

print("== badge service")
w = service.Watcher()
w.onNotification("xbmc", "VideoLibrary.OnScanFinished", "{}")
ok(w.badge_debounce.pending and w.debounce.pending, "a library scan refreshes badges and home rows")
w = service.Watcher(); w.onNotification("xbmc", "Player.OnStop", "{}")
ok(w.debounce.pending and not w.badge_debounce.pending, "playback stopping refreshes the rows but not the badges")
w = service.Watcher(); w.onNotification("xbmc", "VideoLibrary.OnUpdate", "{}")
ok(not w.badge_debounce.pending, "a watched-state change does not rebuild badges")
w = service.Watcher(); w.onSettingsChanged()
ok(w.badge_debounce.pending, "changing a setting (e.g. show_badges) refreshes badges")
shutil.rmtree(store.BADGE_DIR, ignore_errors=True)
xbmcgui.Window(10000).setProperty(skinpatch.BADGE_REV_PROPERTY, "")
service.run()
ok(os.path.exists(os.path.join(rev_path(), "tvshow_1.png")) and xbmcgui.Window(10000).getProperty(skinpatch.BADGE_REV_PROPERTY) != "", "the service writes the pictures and tells the skin which folder to read when it starts")

print("== badges in the skin (synthetic skin files)")
xdir = os.path.join(ROOT, "badge-skin")
shutil.copytree(os.path.join(HERE, "fixtures", "xml"), xdir)
ok(not skinpatch.has_badges(xdir), "no badges before patching")
placed = skinpatch.patch_badges(xdir)
ok(placed == 9 and skinpatch.has_badges(xdir), "badges placed over every poster image and every roomy list row (%d)" % placed)
bn = open(os.path.join(xdir, "View_501_Banner.xml"), encoding="utf-8").read()
fa = open(os.path.join(xdir, "View_502_FanArt.xml"), encoding="utf-8").read()
ok(bn.count('content="TvBoxsetsNameBadge"') == 2 and bn.count('content="TvBoxsetsMovieTag"') == 2 and bn.count('content="TvBoxsetsTileName"') == 2, "Banner view: boxset names, MOVIE tags and boxset-tile names are placed on both the normal and focused banners")
ok(fa.count('content="TvBoxsetsNameBadge"') == 1 and 'name="width" value="1141"' in fa, "Fanart view: the label sits on the big picture (width worked out from the enclosing group)")
ET.fromstring(bn.encode("utf-8")); ET.fromstring(fa.encode("utf-8"))
wl = open(os.path.join(xdir, "View_55_WideList.xml"), encoding="utf-8").read()
ok(wl.count('content="TvBoxsetsNameBadge"') == wl.count('content="TvBoxsetsRowBadge"') >= 1 and 'name="left" value="736"' in wl, "WideList rows also get the boxset-name label, right of the title and left of the year / rating (position worked out from the list width)")
ok(open(os.path.join(xdir, "View_504_MediaList.xml"), encoding="utf-8").read().count('content="TvBoxsetsNameBadge"') == 0, "...but not the roomier media-info rows")
ET.fromstring(wl.encode("utf-8"))
ok(skinpatch.patch_badges(xdir) == 0, "patching twice places nothing more")
ok('<include file="Includes_TvBoxsets.xml" />' in open(os.path.join(xdir, "Includes.xml"), encoding="utf-8").read(), "include file registered in Includes.xml")
for f in os.listdir(xdir):
    ET.parse(os.path.join(xdir, f))
ok(True, "every patched file is still well-formed XML")
inc = ET.parse(os.path.join(xdir, "Includes_TvBoxsets.xml")).getroot()
tex = inc.find(".//texture").text
ok(tex == skinpatch.BADGE_DIR_SPECIAL + "/$INFO[ListItem.DBType]_$INFO[ListItem.DBID].png" and "Property(tvboxsets_badge_rev)" in tex, "badge picture is chosen by the item's type and library id, from the folder number the add-on publishes")
vis = inc.find(".//visible").text
ok("tvshow" in vis and "movie" in vis and "DBID" in vis, "badge only shows for library shows and movies")
def badge_params(fname):
    root = ET.parse(os.path.join(xdir, fname)).getroot()
    return [{p.get("name"): p.get("value") for p in i.findall("param")} for i in root.iter("include") if i.get("content") == "TvBoxsetsBadge"]
def pill_params(fname):
    root = ET.parse(os.path.join(xdir, fname)).getroot()
    return [{p.get("name"): p.get("value") for p in i.findall("param")} for i in root.iter("include") if i.get("content") == "TvBoxsetsNameBadge"]
ok(pill_params("View_51_Poster.xml") == [{"left": "14", "top": "14", "width": "456", "height": "44"}], "big poster: name pill 10 in from its corner, across the poster, height capped at 44")
ok(pill_params("View_54_InfoWall.xml") == [{"left": "25", "top": "0", "width": "270", "height": "32"}], "tile poster (negative offset handled): pill scales with the poster")
ok(pill_params("DialogVideoInfo.xml") == [{"left": "30", "top": "30", "width": "166", "height": "26"}] and len(pill_params("DialogVideoInfo.xml")) == 1, "small poster gets the minimum height; one with a percentage position is skipped")
ok(open(os.path.join(xdir, "View_51_Poster.xml"), "rb").read().count(b"\r\n") > 5 and b"TvBoxsetsNameBadge" in open(os.path.join(xdir, "View_51_Poster.xml"), "rb").read() and b"\n" not in open(os.path.join(xdir, "View_51_Poster.xml"), "rb").read().replace(b"\r\n", b""), "files that use Windows line endings keep them")
xml_clone = os.path.join(ROOT, "home/addons/skin.estuary.boxsets/xml")
ok(skinpatch.has_badges(xml_clone) and main.skin_current(), "a freshly built skin copy has the widget and the badges")
ok(not any("Update" in l for l, _ in main.menu_entries()), "so the menu has no update entry")
os.remove(os.path.join(xml_clone, "Includes_TvBoxsets.xml"))
ok(not main.skin_current() and any("home widget and library badges" in l for l, _ in main.menu_entries()), "an older skin copy (no badges) is offered the update")
xbmc.SKIN = "skin.estuary"; xbmc.BUILTINS.clear()
runq("action=install_skin", yesno=[False])
ok(main.skin_current() and os.path.exists(os.path.join(xml_clone, "Includes_TvBoxsets.xml")), "running the update adds the badges to the existing skin copy")
ok(os.path.exists(os.path.join(rev_path(), "tvshow_1.png")), "and writes the badge pictures")


print("== badges in list rows")
def rows(fname, include):
    root = ET.parse(os.path.join(xdir, fname)).getroot()
    return [{p.get("name"): p.get("value") for p in i.findall("param")} for i in root.iter("include") if i.get("content") == include]
ok(rows("View_55_WideList.xml", "TvBoxsetsRowBadge") == [{"left": "70", "size": "28"}] * 2, "wide list: a small badge between the watched icon and the title, in both row layouts")
ok(rows("View_504_MediaList.xml", "TvBoxsetsBadge") == [{"left": "70", "top": "19", "size": "28"}], "media list (icon positioned by 'top'): uses the plain badge, lined up with the icon")
ok(rows("View_50_List.xml", "TvBoxsetsRowBadge") == [] and b"TvBoxsets" not in open(os.path.join(xdir, "View_50_List.xml"), "rb").read(), "a row with no room before the title is left alone")
inc = ET.parse(os.path.join(xdir, "Includes_TvBoxsets.xml")).getroot()
rb = [i for i in inc.iter("include") if i.get("name") == "TvBoxsetsRowBadge"][0]
mt = [i for i in inc.iter("include") if i.get("name") == "TvBoxsetsMovieTag"][0]
ok("boxset_movie" in mt.find(".//visible").text and any(c.text == "MOVIE" for c in mt.iter("label")), "movie tag include is only visible on items the add-on marks as movies")
pv = open(os.path.join(xdir, "View_54_InfoWall.xml"), encoding="utf-8").read()
ok(pv.count('content="TvBoxsetsMovieTag"') >= 1 and pv.count('content="TvBoxsetsMovieTag"') == pv.count('content="TvBoxsetsNameBadge"'), "every poster gets a movie tag next to its name badge")
skinpatch.patch_badges(xdir)
ok(open(os.path.join(xdir, "View_54_InfoWall.xml"), encoding="utf-8").read() == pv, "patching again leaves the movie tags unchanged (no duplicates)")
ok(pv.count('content="TvBoxsetsTileName"') == pv.count('content="TvBoxsetsNameBadge"') >= 1, "every poster also gets the boxset's own name label (boxset list and widget tiles)")
inc = open(os.path.join(xdir, "Includes_TvBoxsets.xml"), encoding="utf-8").read()
ok('name="TvBoxsetsTileName"' in inc and "ListItem.Property(boxset_tile)" in inc, "the include shows the boxset_tile property")
ET.fromstring(inc.encode("utf-8"))
ok(rb.find(".//centertop").text == "50%" and "DBID" in rb.find(".//texture").text, "row badge is vertically centred and uses the same per-item picture")
text = open(os.path.join(xdir, "Includes_TvBoxsets.xml"), encoding="utf-8").read().replace("tvboxsets-badge v10", "tvboxsets-badge v1")
open(os.path.join(xdir, "Includes_TvBoxsets.xml"), "w", encoding="utf-8").write(text)
ok(not skinpatch.has_badges(xdir), "a skin copy made with badge version 1 is not counted as current")
open(os.path.join(xdir, "Includes_TvBoxsets.xml"), "w", encoding="utf-8").write(text.replace("tvboxsets-badge v1", "tvboxsets-badge v6"))
ok(not skinpatch.has_badges(xdir), "a copy from 0.21.0-0.21.2 (before the Banner / List / Fanart labels) is out of date, so the Boxsets menu offers the skin update")
skinpatch.patch_badges(xdir)
ok(skinpatch.has_badges(xdir) and "TvBoxsetsRowBadge" in open(os.path.join(xdir, "Includes_TvBoxsets.xml"), encoding="utf-8").read(), "patching upgrades it in place (no duplicate badges)")
ok(skinpatch.patch_badges(xdir) == 0 and rows("View_55_WideList.xml", "TvBoxsetsRowBadge") == [{"left": "70", "size": "28"}] * 2, "and a second run still places nothing more")

print("== tags in step with boxsets (info dialog 'Tags' row)")
xbmc.LIB[0]["tag"] = ["Franchise", "MyOwn"]; xbmc.LIB[1]["tag"] = []; xbmc.LIB[2]["tag"] = ["Boxset: Stale"]
xbmc.MOVIES[0]["tag"] = []; xbmc.MOVIES[1]["tag"] = []
store.save({"t1": box("Saga3", [A, B, {"title": "Film Two", "year": 2015, "type": "movie"}])})
xbmcaddon.SETTINGS["tag_prefix"] = "Boxset:"
xbmc.RPC_LOG.clear()
ok(tagsync.sync(quiet=True) == 4, "quiet sync writes the changes (3 items tagged + 1 stale tag removed)")
tags = {i["tvshowid"]: i["tag"] for i in xbmc.LIB}
ok(tags[1] == ["Franchise", "MyOwn", "Boxset: Saga3"] and tags[2] == ["Boxset: Saga3"] and tags[3] == [], "tags written; your own tags kept; stale boxset tag removed")
ok(xbmc.MOVIES[1]["tag"] == ["Boxset: Saga3"], "movies get the tag too")
gets = [p for m, p in xbmc.RPC_LOG if m in ("VideoLibrary.GetTVShows", "VideoLibrary.GetMovies")]
ok(all("art" not in p["properties"] for p in gets), "tag sync asks for the light set of fields")
xbmc.RPC_LOG.clear()
ok(tagsync.sync(quiet=True) == 0 and not [1 for m, p in xbmc.RPC_LOG if m.startswith("VideoLibrary.Set")], "nothing to change the second time")
xbmcaddon.SETTINGS["tag_prefix"] = ""
ok(tagsync.sync(quiet=True) is None, "an empty prefix is skipped silently in the background")
xbmcaddon.SETTINGS["tag_prefix"] = "Boxset:"
runq("action=menu", select=[[l for l, _ in main.menu_entries()].index("Remove boxset tags from Kodi...")], yesno=[False])
ok(xbmc.LIB[0]["tag"] == ["Franchise", "MyOwn", "Boxset: Saga3"], "'Remove boxset tags' does nothing if you say no")
runq("action=menu", select=[[l for l, _ in main.menu_entries()].index("Remove boxset tags from Kodi...")], yesno=[True])
ok(xbmc.LIB[0]["tag"] == ["Franchise", "MyOwn"] and xbmc.LIB[1]["tag"] == [] and xbmc.MOVIES[1]["tag"] == [], "...and removes only the boxset tags when you say yes")
ok(store.load()["t1"]["shows"], "boxsets themselves are untouched by removing tags")

print("== automatic tag sync (service)")
w = service.Watcher()
w.onNotification("xbmc", "VideoLibrary.OnScanFinished", "{}")
ok(w.tag_debounce.pending and w.tag_debounce.quiet == 2.5, "a library scan queues a tag sync (waits 2.5 quiet seconds, so quick edits are batched)")
w = service.Watcher(); w.onNotification("xbmc", "VideoLibrary.OnUpdate", "{}")
ok(not w.tag_debounce.pending, "our own tag writes (OnUpdate events) can't trigger another sync: no loop")
w = service.Watcher(); w.onSettingsChanged()
ok(w.tag_debounce.pending, "changing a setting queues a tag sync")
xbmcaddon.SETTINGS["auto_tags"] = False
xbmc.RPC_LOG.clear(); service.run()
ok(not [1 for m, p in xbmc.RPC_LOG if m.startswith("VideoLibrary.Set")], "service leaves your tags alone while the setting is off (default)")
xbmcaddon.SETTINGS["auto_tags"] = True
xbmc.RPC_LOG.clear(); service.run()
ok([1 for m, p in xbmc.RPC_LOG if m == "VideoLibrary.SetTVShowDetails"] and xbmc.LIB[0]["tag"][-1] == "Boxset: Saga3", "with the setting on, the service writes the tags at startup")
xbmcaddon.SETTINGS["auto_tags"] = False
ok(any(x.get("id") == "auto_tags" and x.findtext("default") == "true" for x in ET.parse(os.path.join(ADDON, "resources/settings.xml")).getroot().iter("setting")), "the setting exists and is on by default")

print("== diagnostics shows the badge status")
runq("action=diagnostics", select=[0])
text = [v for k, v in D.LOG if k == "textviewer"][0]
ok("Library badges in the skin copy: yes" in text and "Badge pictures: folder r" in text, "report says whether the skin copy has the badges and which picture folder is live")


print("== name label pictures (pure-Python renderer)")
import ast, struct, zlib as _zlib  # noqa: E402
atlas = labelimg.load_atlas(os.path.join(ADDON, "resources", "glyphs.json.z"))
STDLIB = {"base64", "json", "math", "struct", "unicodedata", "zlib"}
mods = {n.names[0].name.split(".")[0] for n in ast.walk(ast.parse(open(os.path.join(ADDON, "labelimg.py")).read())) if isinstance(n, ast.Import)}
ok(mods <= STDLIB, "labelimg uses only the standard library (Kodi's Python has no image library): %s" % sorted(mods))
ok(all(ord(c) in atlas.glyphs for c in "ABCxyz09 +&-:'.,!?()"), "plain ASCII is in the letter table")
ok(labelimg._glyph(atlas, "é") is atlas.glyphs[ord("é")] and labelimg._glyph(atlas, "\u2013") is atlas.glyphs[0x2013], "accents and dashes are in the table")
ok(labelimg._glyph(atlas, "\u65e5") is atlas.glyphs[ord("?")], "a letter that isn't in the table is drawn as '?'")
ok(labelimg.label_text(["Marvel"]) == "Marvel" and labelimg.label_text(["b", "A"]) == "A +1" and labelimg.label_text(["x", "y", "z", "x"]) == "x +2" and labelimg.label_text([]) == "", "label text: first name, then '+N' for the others")
wide = labelimg.text_width(atlas, "A very long boxset name that cannot possibly fit")
cut = labelimg.fit_text(atlas, "A very long boxset name that cannot possibly fit", 180)
ok(labelimg.text_width(atlas, cut) <= 180 and cut.endswith("\u2026") and labelimg.fit_text(atlas, "Short", 180) == "Short", "long names are shortened with an ellipsis; short ones are untouched")

def read_png(data):
    assert data[:8] == b"\x89PNG\r\n\x1a\n"
    pos, idat, size = 8, b"", None
    while pos < len(data):
        n, kind = struct.unpack(">I4s", data[pos:pos + 8])
        body = data[pos + 8:pos + 8 + n]
        assert struct.unpack(">I", data[pos + 8 + n:pos + 12 + n])[0] == _zlib.crc32(kind + body) & 0xFFFFFFFF, "bad CRC"
        if kind == b"IHDR":
            size = struct.unpack(">IIBBBBB", body)
        elif kind == b"IDAT":
            idat += body
        pos += 12 + n
    w, h = size[0], size[1]
    raw = _zlib.decompress(idat)
    rows = [raw[y * (1 + w * 4) + 1:(y + 1) * (1 + w * 4)] for y in range(h)]
    return w, h, size[2:5], rows
png, pw, ph = labelimg.render_label(atlas, "Marvel")
w, h, fmt, rows = read_png(png)
ok((w, h) == (pw, ph) and fmt == (8, 6, 0) and all(len(r) == w * 4 for r in rows), "label is a valid 8-bit RGBA PNG whose size matches (%dx%d)" % (w, h))
ok(rows[0][3] == 0 and rows[h // 2][(w // 2) * 4 + 3] > 200, "the pill's corners are transparent and its middle is solid")
light = sum(1 for r in rows for x in range(0, w * 4, 4) if r[x] > 200 and r[x + 1] > 200 and r[x + 3] > 200)
ok(light > 150, "the name is drawn in light pixels (%d)" % light)
ok(labelimg.render_label(atlas, "Marvel Cinematic Universe")[1] > pw and labelimg.render_label(atlas, "x" * 200, 380)[1] <= 380, "longer names make a wider label, up to the limit")
ok(png == labelimg.render_label(atlas, "Marvel")[0], "drawing the same text twice gives identical bytes")

print("== label pictures in the numbered folders")
lb = os.path.join(ROOT, "label-unit")
wanted = {("tvshow", 1): ["Marvel"], ("tvshow", 2): ["Marvel", "Avengers"], ("movie", 10): ["Marvel"]}
rev, changed, items = badges.sync_files(wanted, lb, on_src, atlas)
rd = lambda n, r=None: open(os.path.join(lb, "r%d" % (r or badges.current_rev(lb)), n), "rb").read()  # noqa: E731
ok(changed and items == 3, "three items get pictures")
ok(rd("tvshow_1.png") == open(on_src, "rb").read() and rd("tvshow_1_name.png") == labelimg.render_label(atlas, "Marvel")[0], "icon file is the badge; name file is the 'Marvel' label")
ok(rd("tvshow_1_name.png") == rd("movie_10_name.png") and rd("tvshow_2_name.png") == labelimg.render_label(atlas, "Avengers +1")[0], "items in the same boxsets share a label; one in two boxsets reads 'Avengers +1'")
cached = sorted(os.listdir(os.path.join(lb, "_labels")))
ok(len(cached) == 2, "each distinct label is drawn once and kept (2 labels for 3 items)")
rev2 = badges.sync_files(wanted, lb, on_src, atlas)
ok(rev2 == (rev, False, 3) and sorted(os.listdir(os.path.join(lb, "_labels"))) == cached, "a second sync changes nothing")
wanted2 = {("tvshow", 1): ["Marvel Studios"], ("tvshow", 2): ["Marvel", "Avengers"], ("movie", 10): ["Marvel"]}
rev3, changed3, _ = badges.sync_files(wanted2, lb, on_src, atlas)
ok(changed3 and rev3 == rev + 1 and rd("tvshow_1_name.png") == labelimg.render_label(atlas, "Marvel Studios")[0], "renaming a boxset gives a new folder with the new label")
ok(rd("movie_10_name.png", rev3) == labelimg.render_label(atlas, "Marvel")[0], "the other labels are carried over unchanged")
leftover = sorted(os.listdir(os.path.join(lb, "_labels")))
ok(len(leftover) == 3, "the cache holds exactly the labels in use now (Marvel Studios, Avengers +1, Marvel): %d" % len(leftover))
rev4, _, _ = badges.sync_files({("tvshow", 2): ["Avengers"]}, lb, on_src, atlas, show_names=False)
ok(rd("tvshow_2_name.png", rev4) == open(on_src, "rb").read() and sorted(os.listdir(os.path.join(lb, "_labels"))) == [], "with names switched off the poster picture is the plain round icon, and unused labels are cleared from the cache")
legacy = os.path.join(ROOT, "label-legacy")
os.makedirs(legacy)
for n in ("tvshow_1.png", "tvshow_9.png", "movie_3_name.png"):
    shutil.copy(on_src, os.path.join(legacy, n))      # flat files left by 0.9 - 0.11.0
badges.sync_files({("tvshow", 1): ["Marvel"]}, legacy, on_src, atlas)
ok(sorted(n for n in os.listdir(legacy) if n.endswith(".png")) == ["_icon.png"] and os.path.isdir(os.path.join(legacy, "r1")), "an older badge folder is upgraded: flat files that could show stale labels are removed")

store.save({"k1": box("Kept", [A]), "k2": box("Auto", [A, B])})
shutil.rmtree(store.BADGE_DIR, ignore_errors=True)
xbmcaddon.SETTINGS["show_names"] = True
badges.sync_badges()
ok(open(os.path.join(rev_path(), "tvshow_1_name.png"), "rb").read() == labelimg.render_label(atlas, "Auto +1")[0] and open(os.path.join(rev_path(), "tvshow_2_name.png"), "rb").read() == labelimg.render_label(atlas, "Auto")[0], "end to end: Alpha is in two boxsets ('Auto +1'), Beta in one ('Auto')")
xbmcaddon.SETTINGS["show_names"] = False
badges.sync_badges()
ok(open(os.path.join(rev_path(), "tvshow_1_name.png"), "rb").read() == open(on_src, "rb").read(), "the 'show names' setting off gives the plain icon")
xbmcaddon.SETTINGS["show_names"] = True
badges.sync_badges()

print("== the skin shows the name label on posters")
inc = ET.parse(os.path.join(xml_clone, "Includes_TvBoxsets.xml")).getroot()
pill = [i for i in inc.iter("include") if i.get("name") == "TvBoxsetsNameBadge"][0]
ok(pill.find(".//texture").text.endswith("$INFO[ListItem.DBType]_$INFO[ListItem.DBID]_name.png") and pill.find(".//aspectratio").get("align") == "left", "pill include reads <type>_<id>_name.png and stays anchored to the left")
ok({p.get("name") for p in pill.findall("param")} == {"left", "top", "width", "height"}, "pill include takes left/top/width/height")
text = open(os.path.join(xdir, "View_51_Poster.xml"), encoding="utf-8", newline="").read()
text = text.replace("TvBoxsetsNameBadge", "TvBoxsetsBadge")
with open(os.path.join(xdir, "View_51_Poster.xml"), "w", encoding="utf-8", newline="") as f:
    f.write(text)
inc_text = open(os.path.join(xdir, "Includes_TvBoxsets.xml"), encoding="utf-8").read().replace("tvboxsets-badge v10", "tvboxsets-badge v2")
open(os.path.join(xdir, "Includes_TvBoxsets.xml"), "w", encoding="utf-8").write(inc_text)
ok(not skinpatch.has_badges(xdir), "a skin copy from the previous version (round badges on posters) counts as out of date")
skinpatch.patch_badges(xdir)
ok(skinpatch.has_badges(xdir) and len(pill_params("View_51_Poster.xml")) == 1 and b"content=\"TvBoxsetsBadge\"" not in open(os.path.join(xdir, "View_51_Poster.xml"), "rb").read(), "upgrading swaps the round badge for the name pill (no duplicates left behind)")

print("== tag auto-write is on by default")
store.save({"d1": box("DefaultOn", [A])})
xbmc.LIB[0]["tag"] = ["MyOwn"]
saved_setting = xbmcaddon.SETTINGS.pop("auto_tags")      # no stored value: the add-on's built-in default applies
xbmc.RPC_LOG.clear(); service.run()
xbmcaddon.SETTINGS["auto_tags"] = saved_setting
ok(xbmc.LIB[0]["tag"] == ["MyOwn", "Boxset: DefaultOn"], "with no stored setting the service writes the boxset tag (default on)")
store.save({"d1": box("DefaultOn", [A, B])})
before_mtime = service._mtime()
w = service.Watcher()
w.tag_debounce.quiet = 0.0
w.tag_debounce.event()
ok(w.tag_debounce.due() and service.Debouncer(quiet=2.5).quiet == 2.5, "a boxset edit is picked up after 2.5 quiet seconds")

print("== packaging: icon, settings, strings, licence headers")
import re, subprocess, hashlib, zipfile  # noqa: E402
ok(open(os.path.join(ADDON, "icon.png"), "rb").read(8) == b"\x89PNG\r\n\x1a\n", "icon.png is a PNG")
ok(open(os.path.join(ADDON, "fanart.jpg"), "rb").read(2) == b"\xff\xd8", "fanart.jpg is a JPEG")
meta = ET.parse(os.path.join(ADDON, "addon.xml")).getroot().find("extension[@point='xbmc.addon.metadata']")
ok(meta.findtext("assets/icon") == "icon.png" and meta.findtext("assets/fanart") == "fanart.jpg", "addon.xml references icon + fanart")
ok(meta.findtext("news"), "addon.xml has a changelog (<news>)")
ok(ET.parse(os.path.join(ADDON, "addon.xml")).getroot().get("provider-name") == "Frecklesnoot", "add-on author is Frecklesnoot")
po = open(os.path.join(ADDON, "resources/language/resource.language.en_gb/strings.po"), encoding="utf-8").read()
defined = set(re.findall(r'msgctxt "#(\d+)"', po))
settings = ET.parse(os.path.join(ADDON, "resources/settings.xml")).getroot()
used = {e.get(a) for e in settings.iter() for a in ("label", "help") if e.get(a)}
ok(used and used <= defined, "every settings label/help id exists in strings.po (%d ids)" % len(used))
ok({s.get("id") for s in settings.iter("setting") if s.get("type") != "action"} == set(xbmcaddon.SETTINGS), "settings.xml ids match what the add-on reads")
btn = [x for x in settings.iter("setting") if x.get("type") == "action"]
ok(len(btn) == 1 and "action=menu" in btn[0].findtext("data"), "settings has a button that opens the Boxsets menu")
for f in sorted(glob.glob(os.path.join(ADDON, "*.py"))):
    ok("SPDX-License-Identifier: GPL-2.0-or-later" in open(f, encoding="utf-8").read(), "licence header: " + os.path.basename(f))

print("== GitHub files (tests, releases, release notes)")
REPO = os.path.abspath(os.path.join(HERE, ".."))
import re as _re, subprocess as _sp  # noqa: E402
sys.path.insert(0, os.path.join(REPO, "tools"))
import release_notes  # noqa: E402
changelog = open(os.path.join(REPO, "CHANGELOG.md"), encoding="utf-8").read()
version = ET.parse(os.path.join(ADDON, "addon.xml")).getroot().get("version")
body = release_notes.section(changelog, version)
ok(body and len(body.strip()) > 40, "CHANGELOG.md has an entry for the add-on's current version (%s)" % version)
news = ET.parse(os.path.join(ADDON, "addon.xml")).getroot().find(".//news").text
ok(("v%s" % version) in news, "the add-on's own changelog text (<news>) mentions this version too")
ok(release_notes.section(changelog, "0.0.0") is None and release_notes.section("## 1.0 (x)\nA\n## 0.9\nB\n", "1.0").strip() == "A", "release_notes finds a version's section and stops at the next one")
res = _sp.run([sys.executable, os.path.join(REPO, "tools", "release_notes.py"), version], capture_output=True, text=True)
ok(res.returncode == 0 and "SHA256SUMS" in res.stdout and res.stdout.strip().startswith("-"), "release_notes.py prints the notes plus a how-to-verify footer")
res = _sp.run([sys.executable, os.path.join(REPO, "tools", "release_notes.py"), "0.0.0"], capture_output=True, text=True)
ok(res.returncode != 0, "a release for a version with no changelog entry is refused")
try:
    import yaml
except ImportError:
    yaml = None
for name in ("ci.yml", "release.yml"):
    path = os.path.join(REPO, ".github", "workflows", name)
    ok(os.path.exists(path), ".github/workflows/%s exists" % name)
if yaml:
    ci = yaml.safe_load(open(os.path.join(REPO, ".github", "workflows", "ci.yml")))
    rel = yaml.safe_load(open(os.path.join(REPO, ".github", "workflows", "release.yml")))
    steps = lambda wf, job: [s.get("run", "") + s.get("uses", "") for s in wf["jobs"][job]["steps"]]  # noqa: E731
    ok(any("tests/run_tests.py" in s for s in steps(ci, "test")) and any("build_zip.py" in s for s in steps(ci, "test")), "CI runs the tests and builds the zip")
    ok(rel[True]["push"]["tags"] == ["v*"] and rel["permissions"] == {"contents": "write"}, "release runs only for v* tags and only asks to write releases")
    rsteps = steps(rel, "release")
    ok(next(i for i, s in enumerate(rsteps) if "run_tests" in s) < next(i for i, s in enumerate(rsteps) if "build_zip" in s) < next(i for i, s in enumerate(rsteps) if "gh release create" in s), "release order: tests, then build, then publish")
    ok(all(("actions/" in u) for u in [s["uses"] for s in rel["jobs"]["release"]["steps"] if "uses" in s]), "the release job only uses GitHub's own 'actions/' helpers (no third-party code)")
    check = [s["run"] for s in rel["jobs"]["release"]["steps"] if "does not match" in s.get("run", "")][0]
    publish = [s["run"] for s in rel["jobs"]["release"]["steps"] if "gh release" in s.get("run", "")][0]
    ok("workflow_dispatch" in rel[True] and rel[True]["workflow_dispatch"]["inputs"]["tag"]["required"], "the release can also be run by hand for an existing tag (Actions > Release > Run workflow)")
    ok(rel["env"]["TAG"] == "${{ github.event.inputs.tag || github.ref_name }}", "the tag comes from the pushed tag, or from the hand-run box")
    if shutil.which("sh"):
        env_ok = dict(os.environ, TAG="v" + version)
        env_bad = dict(os.environ, TAG="v0.0.1")
        ok(_sp.run(["sh", "-c", check], cwd=REPO, env=env_ok, capture_output=True).returncode == 0 and _sp.run(["sh", "-c", check], cwd=REPO, env=env_bad, capture_output=True).returncode != 0, "the tag-must-match-addon.xml check passes for v%s and fails for a wrong tag" % version)
        # run the publish step against a pretend `gh`, once for a new release and once for one that already exists
        shim = os.path.join(ROOT, "gh-shim"); work = os.path.join(ROOT, "gh-work")
        os.makedirs(shim); os.makedirs(os.path.join(work, "dist"))
        for n in ("a.zip", "SHA256SUMS"):
            open(os.path.join(work, "dist", n), "w").write("x")
        open(os.path.join(work, "release-notes.md"), "w").write("notes")
        open(os.path.join(shim, "gh"), "w").write('#!/bin/sh\necho "$@" >> "$GH_LOG"\nif [ "$1 $2" = "release view" ]; then [ "$GH_EXISTS" = "1" ]; exit $?; fi\nexit 0\n')
        os.chmod(os.path.join(shim, "gh"), 0o755)
        def publish_calls(exists):
            log = os.path.join(ROOT, "gh-%s.log" % exists)
            _sp.run(["sh", "-c", publish], cwd=work, capture_output=True, check=True,
                    env=dict(os.environ, TAG="v" + version, GH_LOG=log, GH_EXISTS=str(exists), PATH=shim + os.pathsep + os.environ["PATH"]))
            return open(log).read().splitlines()
        new_calls = publish_calls(0)
        ok(len(new_calls) == 2 and new_calls[1].startswith("release create v%s " % version) and "dist/a.zip" in new_calls[1] and "--notes-file release-notes.md" in new_calls[1], "a new tag: the release is created with the zip, the checksums and the notes")
        old_calls = publish_calls(1)
        ok(len(old_calls) == 3 and old_calls[1].startswith("release upload v%s " % version) and old_calls[1].endswith("--clobber") and old_calls[2].startswith("release edit v%s " % version), "a release that already exists (published on the web page): the files are added to it, not 'create' again, which would fail")
ok(os.path.exists(os.path.join(REPO, ".github", "ISSUE_TEMPLATE", "bug_report.md")) and "Diagnostics report" in open(os.path.join(REPO, ".github", "ISSUE_TEMPLATE", "bug_report.md")).read(), "bug reports ask for a diagnostics report")
ok("Don't trust a zip? Check it" in open(os.path.join(REPO, "README.md"), encoding="utf-8").read(), "README explains how to verify a download")
meta = ET.parse(os.path.join(ADDON, "addon.xml")).getroot().find("extension[@point='xbmc.addon.metadata']")
src_url = meta.findtext("source")
ok(_re.match(r"^https://github\.com/[\w-]+/kodi-tv-boxsets$", src_url or "") and meta.findtext("website") == src_url, "the add-on's information page links to the GitHub repository (%s)" % src_url)
readme_text = open(os.path.join(REPO, "README.md"), encoding="utf-8").read()
ok(src_url + "/actions/workflows/ci.yml/badge.svg" in readme_text and src_url + "/releases" in readme_text, "README shows the tests badge and links to the releases")
ok("`LICENSE` file" in readme_text and "add the full licence text" not in readme_text, "README points at the LICENSE file")

print("== packaging: reproducible zip + repository")

TOOLS = os.path.abspath(os.path.join(HERE, "..", "tools"))
sys.path.insert(0, TOOLS)
import build_zip  # noqa: E402
bad_src = os.path.join(ROOT, "bad-addon", "plugin.video.tvboxsets")
shutil.copytree(ADDON, bad_src)
with open(os.path.join(bad_src, "addon.xml"), "a") as f:
    f.write("<unclosed>")
try:
    build_zip.build_zip(bad_src, os.path.join(ROOT, "bad-out"))
    refused = False
except SystemExit as exc:
    refused = "addon.xml" in str(exc)
ok(refused and not os.path.exists(os.path.join(ROOT, "bad-out")), "the build refuses to package an add-on whose XML is broken")
out1, ver, _ = build_zip.build_zip(ADDON, os.path.join(ROOT, "z1"))
out2, _, _ = build_zip.build_zip(ADDON, os.path.join(ROOT, "z2"))
sha = lambda p: hashlib.sha1(open(p, "rb").read()).hexdigest()
ok(sha(out1) == sha(out2), "same source builds a byte-identical zip")
repo = os.path.join(ROOT, "repo")
res = subprocess.run([sys.executable, os.path.join(TOOLS, "make_repo.py"), "--base-url", "https://example.com/kodi", "--out", repo],
                     capture_output=True, text=True)
ok(res.returncode == 0, "make_repo.py runs: " + res.stderr[-200:])
index = open(os.path.join(repo, "addons.xml"), encoding="utf-8").read()
ok(open(os.path.join(repo, "addons.xml.md5")).read() == hashlib.md5(index.encode("utf-8")).hexdigest(), "addons.xml.md5 matches addons.xml")
ids = [a.get("id") for a in ET.fromstring(index).findall("addon")]
ok(ids == ["plugin.video.tvboxsets", "repository.tvboxsets"], "addons.xml lists the add-on and the repository add-on")
rz = zipfile.ZipFile(os.path.join(repo, "repository.tvboxsets-1.0.0.zip"))
rxml = rz.read("repository.tvboxsets/addon.xml").decode()
ok('provider-name="Frecklesnoot"' in rxml, "repository add-on author is Frecklesnoot")
ok("https://example.com/kodi/addons.xml" in rxml and "https://example.com/kodi/zips/" in rxml, "repository add-on points at the base URL")
ok(os.path.exists(os.path.join(repo, "zips/plugin.video.tvboxsets/plugin.video.tvboxsets-%s.zip" % ver)), "add-on zip is where Kodi expects it")
ok(set(zipfile.ZipFile(os.path.join(repo, "zips/plugin.video.tvboxsets/plugin.video.tvboxsets-%s.zip" % ver)).namelist())
   == set(zipfile.ZipFile(out1).namelist()), "repo copy has the same files as the plain build")
idx = open(os.path.join(repo, "index.html"), encoding="utf-8").read()
ok("repository.tvboxsets-1.0.0.zip" in idx, "repository folder has a landing page linking the install zip")
ok(src_url in idx, "the landing page links to the source code")
bad = subprocess.run([sys.executable, os.path.join(TOOLS, "make_repo.py"), "--base-url", "example.com", "--out", repo + "2"],
                     capture_output=True, text=True)
ok(bad.returncode != 0, "make_repo.py rejects a base URL without http(s)://")

# --- repository served from GitHub Pages: the release zip is published byte for byte ---
rel_zip = os.path.join(ROOT, "rel", "plugin.video.tvboxsets-%s.zip" % ver)
os.makedirs(os.path.dirname(rel_zip), exist_ok=True)
shutil.copy(out1, rel_zip)
pages = os.path.join(ROOT, "pages")
res = subprocess.run([sys.executable, os.path.join(TOOLS, "make_repo.py"), "--addon-zip", rel_zip, "--repo-version", "1.2.0",
                      "--base-url", "https://someone.github.io/kodi-tv-boxsets/", "--out", pages], capture_output=True, text=True)
ok(res.returncode == 0, "make_repo.py --addon-zip runs: " + res.stderr[-200:])
served = os.path.join(pages, "zips/plugin.video.tvboxsets/plugin.video.tvboxsets-%s.zip" % ver)
ok(open(served, "rb").read() == open(rel_zip, "rb").read(), "the repository serves the release zip byte for byte")
ok(os.path.exists(os.path.join(pages, ".nojekyll")), "the Pages site has .nojekyll")
ok(os.path.exists(os.path.join(pages, "repository.tvboxsets-1.2.0.zip")), "repository add-on zip carries the requested version")
ok("https://someone.github.io/kodi-tv-boxsets/addons.xml" in zipfile.ZipFile(os.path.join(pages, "repository.tvboxsets-1.2.0.zip")).read("repository.tvboxsets/addon.xml").decode(),
   "repository add-on points at GitHub Pages")
hand = os.path.join(ROOT, "hand")
res = subprocess.run([sys.executable, os.path.join(TOOLS, "make_repo.py"), "--repo-version", "1.2.0",
                      "--base-url", "https://old.example.com/", "--repo-url", "https://new.example.com/x/", "--out", hand], capture_output=True, text=True)
hx = zipfile.ZipFile(os.path.join(hand, "repository.tvboxsets-1.2.0.zip")).read("repository.tvboxsets/addon.xml").decode()
ok(res.returncode == 0 and "https://new.example.com/x/addons.xml" in hx and "old.example.com" not in hx,
   "--repo-url sends the repository add-on to another address (hand-over site)")
wrong = os.path.join(ROOT, "rel", "plugin.video.tvboxsets-9.9.9.zip")
with zipfile.ZipFile(wrong, "w") as z:
    z.writestr("plugin.video.tvboxsets/addon.xml", '<addon id="plugin.video.tvboxsets" version="9.9.9"/>')
bad2 = subprocess.run([sys.executable, os.path.join(TOOLS, "make_repo.py"), "--addon-zip", wrong, "--base-url", "https://a.example/", "--out", repo + "3"],
                      capture_output=True, text=True)
ok(bad2.returncode != 0 and not os.path.exists(os.path.join(repo + "3", "addons.xml")), "an --addon-zip of another version is refused")
rel = open(os.path.join(REPO, ".github", "workflows", "release.yml")).read()
ok("tools/make_repo.py" in rel and "gh-pages" in rel and "--addon-zip" in rel and "site/repository.tvboxsets-" in rel,
   "release workflow builds the repository and publishes it to gh-pages")
ok('REPO_VERSION: "1.2.0"' in rel, "release workflow sets the repository add-on version")

print("\nALL {} CHECKS PASSED".format(CHECKS[0]))
