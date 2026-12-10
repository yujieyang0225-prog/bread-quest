"""Offline tests for title screening, feed parsing and the daily register step."""

import datetime as dt
import json
import tempfile
import unittest
from pathlib import Path

from breadquest import db, rules, run, sources

CFG = {"radius_km": 40, "home": [48.137, 11.575], "munich_names": ["München", "Munich"], "sbahn_towns": ["Gilching", "Oberpfaffenhofen", "Taufkirchen"],
       "fresh_days": 2, "recent_days": 7}
TODAY = dt.date(2026, 10, 20)


def screen(title, city="München", lat=None, lon=None):
    return rules.screen(title, city, lat, lon, CFG)


class ScreenTest(unittest.TestCase):
    def test_categories(self):
        self.assertEqual(rules.category("Werkstudent (m/w/d) Embedded Software"), "working_student")
        self.assertEqual(rules.category("studentische Aushilfe (w/m/d) - Entwurf eines Roboterwerkzeugs"), "research_assistant")
        self.assertEqual(rules.category("Student (f/m/x) for Measurement and automation"), "research_assistant")
        self.assertEqual(rules.category("Application Engineering Intern, Sensor Systems"), "internship")
        self.assertEqual(rules.category("Master Thesis - Advanced Sensor Processing"), "thesis")
        self.assertIsNone(rules.category("Senior Embedded Engineer"))
        self.assertIsNone(rules.category("Ausbildung Elektronik (w/m/d)"))

    def test_engineering_lane_kept(self):
        s = screen("Werkstudent Software development (d/f/m)")
        self.assertIsNone(s["excluded"])
        self.assertEqual(s["lane"], "engineering")

    def test_ai_data_lane_kept(self):
        s = screen("Working Student - Generative AI & Data Analytics (m/f/d)", city="Unterföhring", lat=48.19, lon=11.64)
        self.assertIsNone(s["excluded"])
        self.assertEqual(s["lane"], "ai_data")
        self.assertEqual(s["area"], "check")

    def test_business_roles_excluded(self):
        for title in ("Werkstudent Verkauf (m/w/d) Karlsfeld", "Werkstudent (m/w/d) Telefonzentrale",
                      "Working Student HR Business Partner (m/f/d)", "Werkstudent:in Projektmanagement Infrastrukturprojekte",
                      "Werkstudent Media Marketing & Analytics (m/w/d)", "Working Student - Legal, Data Protection & Compliance (m/f/d)",
                      "Werkstudent – Auftragsabwicklung, Export & Stammdatenmanagement (m/w/d)",
                      "Praktikum TV-Produktion Magazine & News - Studio & Technik (m/w/d)"):
            self.assertIsNotNone(screen(title)["excluded"], title)

    def test_ai_in_business_area_is_kept(self):
        self.assertIsNone(screen("Working Student - AI Automation, Procurement (m/f/d)", city="Gilching")["excluded"])

    def test_hardware_design_and_mandatory_and_location(self):
        pcb = screen("Werkstudent PCB Layout")
        self.assertIsNone(pcb["excluded"])          # kept for discovery since 2026-10-22, but flagged
        self.assertIn("hardware-design focus (lower preference)", pcb["flags"])
        self.assertLess(pcb["prescore"], screen("Werkstudent Embedded Software")["prescore"])
        self.assertTrue(screen("Master Thesis - Advanced Sensor Processing")["excluded"].startswith("thesis only"))
        self.assertIsNone(screen("Working Student Semiconductor Test Engineering")["excluded"])
        self.assertIsNone(screen("Internship Computer Vision & Perception")["excluded"])
        # a tech employer's own feed keeps keyword-less student titles as leads; a job board does not
        self.assertIsNotNone(screen("Working Student - Microfactory (f/m/d)")["excluded"])
        own = rules.screen("Working Student - Microfactory (f/m/d)", "Munich", None, None, CFG, employer_feed=True)
        self.assertIsNone(own["excluded"])
        self.assertIn("field unclear from title (tech employer feed): check the JD", own["flags"])
        self.assertIsNotNone(rules.screen("Werkstudent Marketing", "Munich", None, None, CFG, employer_feed=True)["excluded"])
        self.assertIsNone(screen("Werkstudent HW & Embedded SW")["excluded"])
        self.assertEqual(screen("Pflichtpraktikum Embedded Software")["excluded"], "mandatory internship only")
        self.assertTrue(screen("Werkstudent Embedded", city="Landshut", lat=48.54, lon=12.15)["excluded"].startswith("outside"))
        self.assertEqual(screen("Werkstudent Embedded", city="Gilching")["area"], "commute")

    def test_same_job_across_boards(self):
        self.assertTrue(rules.same_job("Werkstudent (m/w/d) Embedded Software", "Werkstudent Embedded Software"))
        self.assertTrue(rules.same_job("Working Student Ground Robotics (m/f/d)", "Working Student Ground Robotics"))
        self.assertFalse(rules.same_job("Werkstudent Software development", "Werkstudent Satellite Navigation Engineering"))
        self.assertEqual(rules.employer_token("Airbus Defence and Space GmbH"), "airbus")
        self.assertEqual(rules.employer_token("Hoffmann SE"), rules.employer_token("Hoffmann Group"))
        self.assertEqual(rules.employer_token("M. Braun Inertgas-Systeme GmbH"), "braun")


def fake_fetch(responses):
    def fetch(url, method="GET", headers=None, data=None):
        for prefix, (code, body) in responses.items():
            if url.startswith(prefix):
                return code, body if isinstance(body, str) else json.dumps(body)
        return 404, ""
    return fetch


class AdapterTest(unittest.TestCase):
    def test_workday_dates(self):
        self.assertEqual(sources._workday_date("Posted Yesterday", TODAY), "2026-10-19")
        self.assertEqual(sources._workday_date("Posted 6 Days Ago", TODAY), "2026-10-14")
        self.assertIsNone(sources._workday_date("Posted 30+ Days Ago", TODAY))

    def test_personio_and_dlr_parsing(self):
        xml = ("<workzag-jobs><position><id>42</id><name><![CDATA[Werkstudent Embedded (m/w/d)]]></name>"
               "<office>München</office><createdAt>2026-10-19T08:00:00+00:00</createdAt></position></workzag-jobs>")
        got = sources.personio({"name": "Acme", "slug": "acme"}, fake_fetch({"https://acme.jobs.personio.de": (200, xml)}))
        self.assertEqual((got[0].feed_ref, got[0].posted, got[0].city), ("42", "2026-10-19", "München"))
        rss = ("<rss><item><title>Student/in (w/m/d) - On-Board Computer (Oberpfaffenhofen)</title>"
               "<link>https://jobs.dlr.de/job/x/1447500833/?feedId=null</link><pubDate>Wed, 14 Oct 2026 0:00:00 GMT</pubDate></item></rss>")
        got = sources.dlr_rss({"name": "DLR", "url": "https://jobs.dlr.de/rss?k=", "search": ["a"]},
                              fake_fetch({"https://jobs.dlr.de/rss": (200, rss)}))
        self.assertEqual((got[0].title, got[0].city, got[0].posted), ("Student/in (w/m/d) - On-Board Computer", "Oberpfaffenhofen", "2026-10-14"))

    def test_failed_source_raises(self):
        with self.assertRaises(sources.SourceError):
            sources.greenhouse({"name": "X", "board": "x"}, fake_fetch({}))


class RegisterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.con = db.connect(Path(self.tmp.name) / "jobs.db")
        db.upsert_job(self.con, "hoffmann-group:2182", employer="Hoffmann Group", title="Werkstudent Embedded Software",
                      category="working_student", first_seen_at="2026-10-20", first_seen_src="handoff")
        self.cfg = {"search": CFG, "employers": [{"name": "Acme", "kind": "greenhouse", "board": "acme", "complete": True}]}

    def tearDown(self):
        self.con.close()
        self.tmp.cleanup()

    def P(self, **kw):
        base = dict(source="ba", feed_ref="r1", employer="Hoffmann SE", title="Werkstudent (m/w/d) Embedded Software",
                    url="https://ba/r1", employer_feed=False, city="München", posted="2026-10-07")
        return sources.Posting(**{**base, **kw})

    def test_board_copy_matches_tracked_role_and_upgrades_unknown(self):
        new, changes, _, _, _ = run.register(self.con, [self.P()], self.cfg, TODAY)
        self.assertEqual(new, [])
        row = self.con.execute("SELECT * FROM jobs WHERE key='hoffmann-group:2182'").fetchone()
        self.assertEqual((row["status"], row["board_posted_at"]), ("third_party_only", "2026-10-07"))
        self.assertEqual(changes[0]["to"], "third_party_only")

    def test_new_fresh_role_and_removal(self):
        p = self.P(source="greenhouse:acme", feed_ref="9", employer="Acme", title="Working Student Robotics Software",
                   url="https://acme/9", employer_feed=True, posted="2026-10-19")
        new, _, _, seen, _ = run.register(self.con, [p, self.P(title="Werkstudent Verkauf")], self.cfg, TODAY)
        self.assertEqual(len(new), 1)
        self.assertEqual(new[0]["freshness"], "fresh")
        key = new[0]["key"]
        # Next day the complete feed no longer lists it -> removed.
        cov = [{"source": "greenhouse:acme", "ok": True}]
        removed = run.detect_removals(self.con, self.cfg, cov, {"greenhouse:acme": set()})
        self.assertEqual(removed[0]["key"], key)
        self.assertEqual(self.con.execute("SELECT status FROM jobs WHERE key=?", (key,)).fetchone()[0], "removed")

    def test_merged_duplicate_is_not_recreated(self):
        p = self.P(feed_ref="ba-77", title="Werkstudent Digitalisierung Antriebsentwicklung", req_id="44507399")
        new, _, _, _, _ = run.register(self.con, [p], self.cfg, TODAY)
        db.merge(self.con, new[0]["key"], "hoffmann-group:2182")
        again, _, _, _, _ = run.register(self.con, [p], self.cfg, TODAY)
        self.assertEqual(again, [])
        self.assertEqual(self.con.execute("SELECT status FROM jobs WHERE key='hoffmann-group:2182'").fetchone()[0], "third_party_only")

    def _acme(self, ref, title="Working Student Robotics Software"):
        return self.P(source="greenhouse:acme", feed_ref=ref, employer="Acme", title=title, url=f"https://acme/{ref}",
                      employer_feed=True, posted="2026-10-19")

    def test_role_back_after_removal_is_a_repost(self):
        new, *_ = run.register(self.con, [self._acme("9")], self.cfg, TODAY)
        key = new[0]["key"]
        run.detect_removals(self.con, self.cfg, [{"source": "greenhouse:acme", "ok": True}], {"greenhouse:acme": set()})
        _, _, _, _, reposts = run.register(self.con, [self._acme("12")], self.cfg, TODAY)
        self.assertEqual([r["key"] for r in reposts], [key])
        self.assertIn("re-listed after it was removed", reposts[0]["what"])
        row = self.con.execute("SELECT status, feed_ref FROM jobs WHERE key=?", (key,)).fetchone()
        self.assertEqual((row["status"], row["feed_ref"]), ("employer_live", "12"))

    def test_new_id_while_old_id_gone_is_a_repost(self):
        run.register(self.con, [self._acme("9")], self.cfg, TODAY)
        *_, reposts = run.register(self.con, [self._acme("12")], self.cfg, TODAY)
        self.assertIn("new id (9 → 12)", reposts[0]["what"])

    def test_two_ids_listed_together_are_parallel_openings(self):
        run.register(self.con, [self._acme("9")], self.cfg, TODAY)
        *_, reposts = run.register(self.con, [self._acme("9"), self._acme("12")], self.cfg, TODAY)
        self.assertEqual(reposts, [])
        *_, reposts = run.register(self.con, [self._acme("9")], self.cfg, TODAY)
        self.assertEqual(reposts, [])

    def test_similar_titles_listed_together_are_two_jobs(self):
        a = self._acme("40", title="Working Student - LLM Inference Performance")
        b = self._acme("41", title="Working Student - LLM Quantization & Inference Performance")
        new, *_ = run.register(self.con, [a, b], self.cfg, TODAY)
        self.assertEqual(len(new), 2)
        new, _, _, _, reposts = run.register(self.con, [a, b], self.cfg, TODAY)
        self.assertEqual((new, reposts), ([], []))

    def test_strict_titles_screens_employer_feed_like_a_board(self):
        loose = self._acme("30", title="Werkstudent Budget und Absicherung")
        strict = self._acme("31", title="Werkstudent Fuhrparkmanagement")
        strict.extra["strict_titles"] = True
        new, *_ = run.register(self.con, [loose, strict], self.cfg, TODAY)
        self.assertEqual([n["title"] for n in new], ["Werkstudent Budget und Absicherung"])

    def test_pupil_internship_is_not_a_student_role(self):
        self.assertIsNone(rules.category("Schülerpraktikant IT und Wirtschaft (w/m/x)"))

    def test_board_sighting_does_not_undo_employer_removal(self):
        db.observe(self.con, "hoffmann-group:2182", "removed", "employer", observed_at="2026-10-19T09:00:00+02:00")
        run.register(self.con, [self.P()], self.cfg, TODAY)
        self.assertEqual(self.con.execute("SELECT status FROM jobs WHERE key='hoffmann-group:2182'").fetchone()[0], "removed")


if __name__ == "__main__":
    unittest.main()
