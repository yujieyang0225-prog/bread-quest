"""Offline tests for the Infineon (Eightfold) and Rohde & Schwarz job-board feeds."""

import datetime as dt
import json
import tempfile
import unittest
import urllib.parse
from pathlib import Path

from breadquest import db, run, sources

CFG = {"radius_km": 40, "home": [48.137, 11.575], "munich_names": ["München", "Munich"], "sbahn_towns": ["Neubiberg", "Garching"],
       "fresh_days": 2, "recent_days": 7}
TODAY = dt.date(2026, 10, 24)

INFINEON = {"name": "Infineon", "kind": "eightfold", "host": "jobs.infineon.com", "domain": "infineon.com",
            "locations": ["Munich", "Mch CAMP"], "location_aliases": {"Mch CAMP": "Munich (Campeon, Neubiberg)"},
            "complete": True}
RS_URL = "https://www.rohde-schwarz.com/uk/career/jobs/career-jobboard_251573.html?filter%5BrsCity%5D%5B%5D=Munich"
RS = {"name": "Rohde & Schwarz", "kind": "rohde_schwarz", "url": RS_URL, "details": True, "complete": True}


def position(pid, req, name, locations=("Munich",), ts=1792761889):
    return {"id": pid, "displayJobId": req, "name": name, "locations": list(locations), "postedTs": ts,
            "department": "ATV", "workLocationOption": "hybrid"}


def eightfold_fetch(pages):
    """pages: {(location, start): (positions, count)}. Records every URL asked for."""
    calls = []

    def fetch(url, method="GET", headers=None, data=None):
        calls.append(url)
        q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        key = (q["location"][0], int(q["start"][0]))
        if key not in pages:
            return 200, json.dumps({"status": 200, "data": {"positions": [], "count": 0}})
        positions, count = pages[key]
        return 200, json.dumps({"status": 200, "data": {"positions": positions, "count": count}})
    fetch.calls = calls
    return fetch


def rs_row(n, ref, title, slug, city="Munich", level="Working students"):
    return f"""
    <div class="module-accordion accordion-disabled " data-view="accordion-item">
      <div class="title" tabindex="0" role="button" id="jobboard-search-table-heading-{n}">{title}</div>
      <div class="content" role="region" id="jobboard-search-table-content-{n}" hidden="hidden">
        <div class="accordion-table-list">
          <div class="accordion-table-list-item column-1"><div class="accordion-table-list-item-type">Favorite</div>
            <div class="accordion-table-list-item-info"><a href="#" class="favorite" data-job-id="{ref}"></a></div></div>
          <div class="accordion-table-list-item column-2"><div class="accordion-table-list-item-title">
            <a href="/uk/career/jobs/{slug}_251563-{1700000 + n}.html" class="accordion-table-list-item-title-link">{title}</a></div></div>
          <div class="accordion-table-list-item column-3"><div class="accordion-table-list-item-type">
            Functional area
        </div>
            <div class="accordion-table-list-item-info">
                    Software Development
            </div></div>
          <div class="accordion-table-list-item column-4"><div class="accordion-table-list-item-type">Entry level</div>
            <div class="accordion-table-list-item-info">{level}</div></div>
          <div class="accordion-table-list-item column-5"><div class="accordion-table-list-item-type">Location</div>
            <div class="accordion-table-list-item-info">Germany</div></div>
          <div class="accordion-table-list-item column-6"><div class="accordion-table-list-item-type">City/region</div>
            <div class="accordion-table-list-item-info">
                    {city}
            </div></div>
        </div>
      </div>
    </div>"""


def rs_board(rows):
    return ('<html><body><div class="module-tradeshow-results jobboard" data-view="jobboard-table"><div class="results">'
            + "".join(rows) + '<div id="loading" class="loading-spinner"></div></div></div></body></html>')


def rs_detail(ref, posted, employment="Part-time, limited"):
    ld = {"@context": "https://schema.org/", "@type": "JobPosting", "title": "x", "datePosted": posted,
          "identifier": {"@type": "PropertyValue", "name": "Rohde & Schwarz GmbH & Co. KG", "value": ref}}
    return (f'<html><script type="application/ld+json">{json.dumps(ld)}</script><div>City/region Munich (Germany)</div>'
            f"<dl><dt>Employment Type</dt><dd>{employment}</dd><dt>Ref. Number</dt><dd>{ref}</dd></dl></html>")


def rs_fetch(pages, details=None):
    """pages: {offset: html}; details: {path fragment: html}. Answers like the real site: empty body without
    an HTML Accept header."""
    details = details or {}
    calls = []

    def fetch(url, method="GET", headers=None, data=None):
        calls.append(url)
        if (headers or {}).get("Accept") != "text/html":
            return 200, ""
        if "career-jobboard" in url:
            q = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
            return 200, pages.get(int(q.get("offset", ["0"])[0]), rs_board([]))
        for frag, body in details.items():
            if frag in url:
                return 200, body
        return 404, "not found"
    fetch.calls = calls
    return fetch


class EightfoldTest(unittest.TestCase):
    def test_pages_aliases_and_titles(self):
        page0 = [position(100 + i, f"HRC10{i:02d}", f"Senior Engineer {i}") for i in range(9)]
        page0.append(position(200, "HRC1807752", "Working Student - ASIC Marketing (f/m/div) - HRC1807752 ",
                              locations=("Munich", "Villach")))
        fetch = eightfold_fetch({
            ("Munich", 0): (page0, 11),
            ("Munich", 10): ([position(201, "HRC1000001", "Working Student – Embedded Software (f/m/div)")], 11),
            ("Mch CAMP", 0): ([position(300, "HRC1844239", "Working Student - Digital Marketing", locations=("Mch CAMP",)),
                               position(201, "HRC1000001", "Working Student – Embedded Software (f/m/div)")], 2),
        })
        got = sources.eightfold(INFINEON, fetch)
        self.assertEqual(len(got), 12)                               # 201 listed under both labels counts once
        self.assertEqual(len(fetch.calls), 3)
        by_ref = {p.req_id: p for p in got}
        asic = by_ref["HRC1807752"]
        self.assertEqual((asic.title, asic.city), ("Working Student - ASIC Marketing (f/m/div)", "Munich; Villach"))
        self.assertEqual(by_ref["HRC1844239"].city, "Munich (Campeon, Neubiberg)")
        emb = by_ref["HRC1000001"]
        self.assertEqual((emb.source, emb.feed_ref, emb.posted, emb.employer_feed),
                         ("eightfold:infineon.com", "201", "2026-10-23", True))
        self.assertEqual(emb.url, "https://jobs.infineon.com/careers?pid=201")
        self.assertIn("sort_by=timestamp", fetch.calls[0])

    def test_refusal_and_missing_list_raise(self):
        with self.assertRaises(sources.SourceError):            # what the old /api/apply/v2 search answers
            sources.eightfold(INFINEON, lambda url, **kw: (403, '{"message": "Not authorized for PCSX"}'))
        with self.assertRaises(sources.SourceError):            # 200 but no job list: never read as "no jobs"
            sources.eightfold(INFINEON, lambda url, **kw: (200, '{"status": 200, "data": {}}'))

    def test_cut_off_listing_raises(self):
        many = [position(i, f"HRC{i}", f"Job {i}") for i in range(10)]
        fetch = eightfold_fetch({("Munich", 0): (many, 500), ("Munich", 10): (many, 500)})
        with self.assertRaises(sources.SourceError):
            sources.eightfold({**INFINEON, "locations": ["Munich"], "max_jobs": 20}, fetch)

    def test_source_id(self):
        self.assertEqual(sources.source_id(INFINEON), "eightfold:infineon.com")
        self.assertEqual(sources.source_id(RS), "rohde_schwarz")


class RohdeSchwarzTest(unittest.TestCase):
    def test_rows_details_and_paging(self):
        first = [rs_row(i, str(1000 + i), f"Werkstudent Thema {i} (m/w/d)", f"werkstudent-thema-{i}") for i in range(29)]
        first.append(rs_row(29, "2613", "Working Student Simulation Tools (m/f/d)", "working-student-simulation-tools-m-f-d"))
        second = [rs_row(1, "391", "Intern DevOps Automation (m/f/d)", "intern-devops-automation-m-f-d", level="Interns")]
        fetch = rs_fetch({0: rs_board(first), 30: rs_board(second)},
                         {"working-student-simulation-tools": rs_detail("2613", "2026-10-07T09:12:00.000+02:00"),
                          "intern-devops-automation": rs_detail("391", "2026-06-26T10:00:00+02:00", "Full-time, limited")})
        got = sources.rohde_schwarz(RS, fetch)
        self.assertEqual(len(got), 31)
        by_ref = {p.feed_ref: p for p in got}
        sim = by_ref["2613"]
        self.assertEqual((sim.title, sim.city, sim.req_id, sim.posted, sim.hint),
                         ("Working Student Simulation Tools (m/f/d)", "Munich", "2613", "2026-10-07",
                          "Working students; Part-time, limited"))
        self.assertEqual(sim.url, "https://www.rohde-schwarz.com/uk/career/jobs/working-student-simulation-tools-m-f-d_251563-1700029.html")
        self.assertEqual(sim.extra["functional_area"], "Software Development")
        self.assertEqual((by_ref["391"].posted, by_ref["391"].hint), ("2026-06-26", "Interns; Full-time, limited"))
        # A job page that fails only leaves the date empty.
        self.assertEqual((by_ref["1000"].posted, by_ref["1000"].hint), (None, "Working students"))
        self.assertTrue(any("offset=30" in u for u in fetch.calls))

    def test_details_off_reads_only_the_board(self):
        fetch = rs_fetch({0: rs_board([rs_row(1, "3018", "Working Student for Software Support (m/f/d)", "ws-support")])})
        got = sources.rohde_schwarz({**RS, "details": False}, fetch)
        self.assertEqual(([p.feed_ref for p in got], len(fetch.calls)), (["3018"], 1))

    def test_empty_or_failed_board_raises(self):
        with self.assertRaises(sources.SourceError):           # wrong Accept header → empty 200 body
            sources.rohde_schwarz(RS, lambda url, **kw: (200, ""))
        with self.assertRaises(sources.SourceError):
            sources.rohde_schwarz(RS, lambda url, **kw: (503, "busy"))


class RegistryMatchTest(unittest.TestCase):
    """The new feeds must reuse the keys already in the registry: no duplicates, no false removals."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.con = db.connect(Path(self.tmp.name) / "jobs.db")
        for key, employer, title, req in (
                ("infineon:HRC1000001", "Infineon", "Working Student – Embedded Test Bench", "HRC1000001"),
                ("infineon:hrc1000002", "Infineon", "Working Student - Simulation Tooling (f/m/div)", "HRC1000002"),
                ("rohde-schwarz:3018", "Rohde & Schwarz", "Werkstudent Software Support", "3018")):
            db.upsert_job(self.con, key, employer=employer, title=title, req_id=req, category="working_student",
                          first_seen_at="2026-10-20", first_seen_src="handoff", triage="candidate")
            db.observe(self.con, key, "employer_live", "handoff", observed_at="2026-10-20T09:00:00+02:00")
        self.cfg = {"search": CFG, "employers": [INFINEON, RS]}

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def postings(self, with_thermal=True):
        inf = [sources.Posting("eightfold:infineon.com", "100000000000001", "Infineon",
                               "Working Student – Embedded Test Bench (f/m/div)",
                               "https://jobs.infineon.com/careers?pid=100000000000001", True, city="Munich (Germany)",
                               req_id="HRC1000001", posted="2026-10-16")]
        if with_thermal:
            inf.append(sources.Posting("eightfold:infineon.com", "100000000000002", "Infineon",
                                       "Working Student - Simulation Tooling (f/m/div)",
                                       "https://jobs.infineon.com/careers?pid=100000000000002", True, city="Munich",
                                       req_id="HRC1000002", posted="2026-10-23"))
        rs = [sources.Posting("rohde_schwarz", "3018", "Rohde & Schwarz", "Working Student for Software Support (m/f/d)",
                              "https://www.rohde-schwarz.com/uk/career/jobs/ws_251563-1701057.html", True, city="Munich",
                              req_id="3018", posted="2026-10-14", hint="Working students; Part-time, limited"),
              sources.Posting("rohde_schwarz", "2730", "Rohde & Schwarz",
                              "Werkstudent Systems Engineering Framework Development (m/f/d)",
                              "https://www.rohde-schwarz.com/uk/career/jobs/se_251563-1690112.html", True, city="Munich",
                              req_id="2730", posted="2026-09-25")]
        return inf + rs

    def test_existing_keys_reused_whatever_their_case(self):
        new, changes, _, seen, _ = run.register(self.con, self.postings(), self.cfg, TODAY)
        self.assertEqual([j["key"] for j in new], ["rohde-schwarz:2730"])
        self.assertEqual(changes, [])
        self.assertEqual(seen["eightfold:infineon.com"], {"infineon:HRC1000001", "infineon:hrc1000002"})
        self.assertEqual(seen["rohde_schwarz"], {"rohde-schwarz:3018", "rohde-schwarz:2730"})
        row = self.con.execute("SELECT * FROM jobs WHERE key='infineon:HRC1000001'").fetchone()
        self.assertEqual((row["feed_id"], row["feed_ref"], row["employer_posted_at"], row["status"]),
                         ("eightfold:infineon.com", "100000000000001", "2026-10-16", "employer_live"))
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM jobs").fetchone()[0], 4)
        # Running again the same day creates nothing new.
        again, _, _, _, _ = run.register(self.con, self.postings(), self.cfg, TODAY)
        self.assertEqual(again, [])

    def test_only_a_role_gone_from_the_complete_feed_is_removed(self):
        run.register(self.con, self.postings(), self.cfg, TODAY)
        _, _, _, seen, _ = run.register(self.con, self.postings(with_thermal=False), self.cfg, TODAY)
        cov = [{"source": "eightfold:infineon.com", "ok": True}, {"source": "rohde_schwarz", "ok": True}]
        removed = run.detect_removals(self.con, self.cfg, cov, seen)
        self.assertEqual([r["key"] for r in removed], ["infineon:hrc1000002"])
        # A failed feed run never removes anything.
        self.assertEqual(run.detect_removals(self.con, self.cfg, [{"source": "rohde_schwarz", "ok": False}], {}), [])

    def test_config_entries(self):
        cfg = run.load_config()
        mine = {e["name"]: e for e in cfg["employers"] if e["kind"] in ("eightfold", "rohde_schwarz")}
        self.assertEqual(set(mine), {"Infineon", "Rohde & Schwarz"})
        self.assertTrue(all(e["complete"] for e in mine.values()))
        self.assertIn("Mch CAMP", mine["Infineon"]["locations"])
        self.assertTrue(all(e["kind"] in sources.ADAPTERS for e in cfg["employers"]))


MTU = {"name": "MTU Aero Engines", "kind": "successfactors", "origin": "https://jobs.mtu.de",
       "locales": ["de_DE", "en_US"], "locations": ["München"], "complete": True}


def sf_job(jid, title, start="02.11.26", places=("München ",)):
    return {"response": {"id": jid, "unifiedStandardTitle": title, "unifiedUrlTitle": title.replace(" ", "-"),
                         "jobLocationShort": list(places), "unifiedStandardStart": start}}


def sf_fetch(pages):
    """pages: {(locale, page): (rows, total)}."""
    def fetch(url, method="GET", headers=None, data=None):
        body = json.loads(data)
        rows, total = pages.get((body["locale"], body["pageNumber"]), ([], 0))
        return 200, json.dumps({"jobSearchResult": rows, "totalJobs": total} if rows or total else {"totalJobs": 0})
    return fetch


class SuccessFactorsTest(unittest.TestCase):
    def test_pages_locales_and_dates(self):
        page0 = [sf_job(str(i), f"Werkstudent Thema {i} (all genders)") for i in range(10)]
        page1 = [sf_job("10", "Werkstudent Thema 10 (all genders)", places=("München, DE, 80995<br/>",))]
        en = [sf_job("20", "Working Student Data (all genders)", start="6/18/26"), sf_job("3", "Werkstudent Thema 3")]
        got = sources.successfactors(MTU, sf_fetch({("de_DE", 0): (page0, 11), ("de_DE", 1): (page1, 11),
                                                    ("en_US", 0): (en, 2)}))
        self.assertEqual(len(got), 12)  # id 3 appears in both locales once
        by_id = {p.feed_ref: p for p in got}
        self.assertEqual(by_id["10"].city, "München, DE, 80995")
        self.assertEqual(by_id["20"].posted, "2026-06-18")
        self.assertEqual(by_id["0"].posted, "2026-11-02")
        self.assertEqual(by_id["20"].url, "https://jobs.mtu.de/job/Working-Student-Data-(all-genders)/20-en_US")
        self.assertEqual(sources.source_id(MTU), "successfactors:jobs.mtu.de")

    def test_short_listing_is_an_error_not_a_removal(self):
        rows = [sf_job("1", "Werkstudent A")]
        with self.assertRaises(sources.SourceError):
            sources.successfactors(MTU, sf_fetch({("de_DE", 0): (rows, 5)}))

    def test_bad_answer_is_an_error(self):
        with self.assertRaises(sources.SourceError):
            sources.successfactors(MTU, lambda url, **kw: (200, '{"message": "nope"}'))


if __name__ == "__main__":
    unittest.main()
