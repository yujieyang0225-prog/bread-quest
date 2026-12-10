"""Offline tests for the mail sync."""

import shutil
import tempfile
import unittest
from pathlib import Path

from breadquest import apps, db, mail


def make(root, company, position, status, submitted="2026-11-20"):
    f = root / company.replace(" ", "_") / position.replace(" ", "_")
    f.mkdir(parents=True)
    meta = {"company": company, "position": position, "status": status, "submitted": submitted if status != "drafted" else ""}
    apps.write_record(f, meta, apps.add_history("# Record\n", status, "", "2026-11-20"))
    return f


def msg(i, cls, company, title="", **kw):
    return {"msg_id": f"m{i}", "thread_id": f"t{i}", "date": "2026-12-01", "sender": kw.pop("sender", "jobs@example.com"),
            "subject": f"subject {i}", "cls": cls, "company": company, "title": title, **kw}


class MailSyncTest(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.root = self.tmp / "Job_Applications"
        self.con = db.connect(self.tmp / "jobs.db")
        self.acme = make(self.root, "Acme GmbH", "Working Student Embedded Software", "applied")
        self.b1 = make(self.root, "Beta SE", "Werkstudent Robotics Software", "applied")
        self.b2 = make(self.root, "Beta SE", "Werkstudent Data Analytics", "applied")
        self.draft = make(self.root, "Gamma AG", "Intern Sensor Systems", "drafted")
        self.gone = make(self.root, "Delta", "Working Student Test", "rejected")

    def run_sync(self, mails, apply=False, accept=()):
        rows = mail.plan(self.con, mails, self.root)
        if apply:
            mail.apply(self.con, rows, set(accept))
        return rows

    def status(self, f):
        return apps.read_record(f)[0]["status"]

    def test_company_key_strips_legal_forms(self):
        self.assertEqual(mail.company_key("Acme GmbH & Co. KG"), "acme")
        self.assertEqual(mail.company_key("BMW Group"), "bmw")

    def test_single_application_rejection_is_strong_and_applied(self):
        rows = self.run_sync([msg(1, "rejection", "ACME")], apply=True)
        self.assertEqual(rows[0]["match"]["strength"], "strong")
        self.assertEqual(self.status(self.acme), "rejected")

    def test_interview_invite_sets_date(self):
        self.run_sync([msg(1, "interview_invite", "Acme", "Embedded Software", interview_at="2026-12-15 10:00")],
                      apply=True)
        meta, _ = apps.read_record(self.acme)
        self.assertEqual((meta["status"], meta["interview_at"]), ("interview", "2026-12-15 10:00"))

    def test_two_applications_same_company_needs_title(self):
        rows = self.run_sync([msg(1, "rejection", "Beta", "Werkstudent Robotics Software (m/w/d)")])
        self.assertEqual((rows[0]["match"]["strength"], rows[0]["match"]["folder"]), ("strong", self.b1))
        rows = self.run_sync([msg(2, "rejection", "Beta", "")], apply=True)
        self.assertEqual(rows[0]["match"]["strength"], "weak")
        self.assertEqual((self.status(self.b1), self.status(self.b2)), ("applied", "applied"))   # weak: not applied
        self.assertEqual(len(mail.pending(self.con, [msg(2, "rejection", "Beta")])), 1)        # comes back next time

    def test_weak_match_applied_when_accepted(self):
        rows = self.run_sync([msg(3, "rejection", "Beta", "Werkstudent")], apply=True, accept={"m3"})
        self.assertEqual(rows[0]["match"]["strength"], "weak")
        self.assertIn("rejected", (self.status(self.b1), self.status(self.b2)))

    def test_drafted_folder_never_becomes_applied(self):
        rows = self.run_sync([msg(1, "confirmation", "Gamma AG")], apply=True)
        self.assertEqual(rows[0]["action"], "confirm")
        self.assertEqual(self.status(self.draft), "drafted")

    def test_unknown_company_asks(self):
        rows = self.run_sync([msg(1, "confirmation", "Omega Robotics", "Intern")])
        self.assertEqual(rows[0]["action"], "confirm")

    def test_status_never_moves_backwards(self):
        rows = self.run_sync([msg(1, "interview_invite", "Delta")], apply=True)
        self.assertEqual(rows[0]["action"], "history")
        self.assertEqual(self.status(self.gone), "rejected")
        self.assertIn("event: interview-invite", apps.read_record(self.gone)[1])

    def test_processed_mail_is_not_pending_again(self):
        self.run_sync([msg(1, "confirmation", "Acme"), msg(2, "other", "")], apply=True)
        self.assertEqual(mail.pending(self.con, [msg(1, "x", ""), msg(2, "x", ""), msg(9, "x", "")]),
                         [msg(9, "x", "")])
        self.assertEqual(len(mail.mails_for(self.con, self.acme)), 1)

    def test_sender_domain_matches_company(self):
        rows = self.run_sync([msg(1, "confirmation", "", sender="noreply@acme.de")])
        self.assertEqual(rows[0]["match"]["folder"], self.acme)

    def test_other_role_at_same_company_asks(self):
        rows = self.run_sync([msg(1, "rejection", "Acme", "Werkstudent Inbetriebsetzung Automatisierung")])
        self.assertEqual(rows[0]["action"], "confirm")

    def test_event_logged_by_hand_is_not_doubled(self):
        from breadquest import interviews
        interviews.log_event(self.con, self.acme, "rejection", "by hand", "2026-12-01")
        self.run_sync([msg(1, "rejection", "Acme")], apply=True)
        body = apps.read_record(self.acme)[1]
        self.assertEqual(body.count("| rejected |"), 1)

    def test_bad_class_is_rejected(self):
        with self.assertRaises(ValueError):
            self.run_sync([msg(1, "maybe", "Acme")])

    def test_report_sections(self):
        text = mail.report(self.run_sync([msg(1, "rejection", "Acme"), msg(2, "confirmation", "Gamma"),
                                          msg(3, "other", "")]))
        for part in ("Status updates", "Please confirm", "Not about an application", "dry run"):
            self.assertIn(part, text)


if __name__ == "__main__":
    unittest.main()


class MailImportTest(unittest.TestCase):
    def test_mbox_keeps_job_mails_since_date(self):
        import mailbox
        from email.message import EmailMessage
        d = Path(tempfile.mkdtemp())
        box = mailbox.mbox(str(d / "inbox.mbox"))
        for i, (subj, date) in enumerate([("Ihre Bewerbung als Werkstudent", "Tue, 10 Nov 2026 09:00:00 +0100"),
                                          ("Newsletter: shoes on sale", "Wed, 11 Nov 2026 09:00:00 +0100"),
                                          ("Interview invitation", "Mon, 05 Oct 2026 09:00:00 +0200")]):
            m = EmailMessage()
            m["From"], m["Subject"], m["Date"], m["Message-ID"] = "hr@example.com", subj, date, f"<id{i}@x>"
            m.set_content("Hello")
            box.add(m)
        box.flush()
        got = mail.import_export(d / "inbox.mbox", since="2026-11-01")
        self.assertEqual([g["subject"] for g in got], ["Ihre Bewerbung als Werkstudent"])
        self.assertEqual(got[0]["msg_id"], "id0@x")
        shutil.rmtree(d)
