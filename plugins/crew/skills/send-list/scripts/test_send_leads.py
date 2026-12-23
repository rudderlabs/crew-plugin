"""Tests for send_leads.py's row preparation and payloads. Standard library only:

  python3 -I <this folder>/test_send_leads.py -v

Python -I keeps the current folder off the import path, so the test loads
send_leads.py by its own absolute path. The failure plan these come from: an account row keyed by
a domain written three ways, a person row sent in account mode, a free-mail
domain, a missing or duplicate domain, an id column, and the person mode these
changes must not move. For sending: a 429 that is never waited out, a wait
that never ends, a Retry-After that is missing or out of range, a refusal
waited on although sending again cannot help, and the 5xx retry lost."""

import importlib.util
import io
import os
import unittest
import urllib.error
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("send_leads", os.path.join(HERE, "send_leads.py"))
m = importlib.util.module_from_spec(spec)
spec.loader.exec_module(m)


class AccountMode(unittest.TestCase):
    def test_account_row_keys_by_domain(self):
        leads, problems = m.prepare([{"company_domain": "Acme.com", "company": "Acme", "segment": "consulting"}], 2, entity="account")
        self.assertEqual(problems, [])
        self.assertEqual(leads[0]["kind"], "account")
        self.assertEqual(leads[0]["user_id"], "account:acme.com")
        self.assertEqual(leads[0]["traits"], {"company": {"name": "Acme", "domain": "acme.com"}})
        self.assertEqual(leads[0]["props"]["segment"], "consulting")

    def test_account_domain_is_normalised(self):
        leads, problems = m.prepare([{"company_domain": "https://www.Acme.com/about"}], 2, entity="account")
        self.assertEqual(problems, [])
        self.assertEqual(leads[0]["user_id"], "account:acme.com")
        self.assertEqual(leads[0]["props"]["company_domain"], "acme.com")

    def test_account_row_with_a_person_is_refused(self):
        _, problems = m.prepare([{"company_domain": "acme.com", "linkedin_url": "https://www.linkedin.com/in/x"}], 2, entity="account")
        self.assertEqual(len(problems), 1)
        self.assertIn("person mode", problems[0][1])

    def test_account_free_mail_is_refused(self):
        _, problems = m.prepare([{"company_domain": "gmail.com"}], 2, entity="account")
        self.assertEqual(len(problems), 1)

    def test_account_without_domain_is_refused(self):
        _, problems = m.prepare([{"company": "Acme"}], 2, entity="account")
        self.assertIn("company_domain", problems[0][1])

    def test_account_duplicate_domain_is_refused(self):
        _, problems = m.prepare([{"company_domain": "acme.com"}, {"company_domain": "ACME.com"}], 2, entity="account")
        self.assertEqual(len(problems), 1)
        self.assertIn("row 2", problems[0][1])

    def test_account_id_column_never_changes_the_key(self):
        # account-agents.md: the key must never equal a person's user id, so an id column
        # from a CRM rides along as a property and the key stays account:<domain>.
        leads, _ = m.prepare([{"company_domain": "acme.com", "id": "crm-42"}], 2, entity="account")
        self.assertEqual(leads[0]["user_id"], "account:acme.com")
        self.assertEqual(leads[0]["props"]["id"], "crm-42")

    def test_account_payloads_have_no_external_id(self):
        leads, _ = m.prepare([{"company_domain": "acme.com"}], 2, entity="account")
        identify, track = m.payloads(leads[0], "Partner Account Seeded", "linkedin_url", "shadow")
        self.assertNotIn("context", identify)
        self.assertEqual(track["event"], "Partner Account Seeded")
        self.assertEqual(track["userId"], "account:acme.com")
        self.assertTrue(identify["messageId"].endswith("-identify") and track["messageId"].endswith("-track"))
        self.assertEqual(identify["messageId"][:-9], track["messageId"][:-6])


class ProfileKey(unittest.TestCase):
    def test_key_profile_uses_the_canonical_profile_url(self):
        # The loopback mapping keys a found person by the URL Crew normalises to, so a known
        # contact sent this way is the same person, however the export wrote the URL.
        leads, _ = m.prepare([{"name": "Jane Doe", "linkedin_url": "http://linkedin.com/in/Jane/"}], 2, keyed="profile")
        self.assertEqual(leads[0]["user_id"], "https://www.linkedin.com/in/Jane")
        self.assertEqual(m.lead_ref(leads[0]), "linkedin:jane")

    def test_key_profile_keeps_an_id_column(self):
        leads, _ = m.prepare([{"name": "Jane Doe", "linkedin_url": "https://www.linkedin.com/in/jane", "id": "crm-7"}], 2, keyed="profile")
        self.assertEqual(leads[0]["user_id"], "crm-7")

    def test_key_profile_leaves_email_leads_alone(self):
        leads, _ = m.prepare([{"name": "Jane Doe", "email": "jane@acme.com"}], 2, keyed="profile")
        self.assertEqual(leads[0]["user_id"], "jane@acme.com")


class Window(unittest.TestCase):
    def test_skip_then_limit(self):
        leads = list("abcdefg")
        self.assertEqual(m.window(leads, skip=2, limit=3), ["c", "d", "e"])
        self.assertEqual(m.window(leads, skip=0, limit=None), leads)
        self.assertEqual(m.window(leads, skip=20, limit=None), [])


class PersonModeUnchanged(unittest.TestCase):
    def test_person_mode_unchanged(self):
        leads, _ = m.prepare([{"name": "A B", "linkedin_url": "https://www.linkedin.com/in/ab"}], 2)
        self.assertEqual(leads[0]["kind"], "linkedin")
        identify, _ = m.payloads(leads[0], "E", "linkedin_url", "shadow")
        self.assertEqual(identify["context"]["externalId"][0]["id"], "https://www.linkedin.com/in/ab")


URL = "https://crew.example.com/webhook/w/events"


class Answer:
    def __init__(self, status=202):
        self.status = status
        self.headers = mock.Mock(get_content_type=lambda: "application/json")

    def read(self):
        return b'{"status":"accepted"}'

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def refusal(code, retry_after=None):
    headers = {} if retry_after is None else {"Retry-After": retry_after}
    return urllib.error.HTTPError(URL, code, "refused", headers, io.BytesIO(b""))


def send(answers):
    """Posts one event against answers given in order; returns the result, the waits and the calls."""
    calls = []

    def opener(request, timeout):
        calls.append(request)
        answer = answers[min(len(calls), len(answers)) - 1]
        if isinstance(answer, Exception):
            raise answer
        return answer

    with mock.patch.object(m, "OPEN", opener), mock.patch.object(m.time, "sleep") as sleep, \
            mock.patch("builtins.print"):
        result = m.post(URL, "token", {"event": "E"})
    return result, [c.args[0] for c in sleep.call_args_list], len(calls)


class Sending(unittest.TestCase):
    def test_a_429_waits_its_retry_after_then_sends_again(self):
        result, waits, calls = send([refusal(429, "17"), Answer()])
        self.assertEqual(result, (True, "202"))
        self.assertEqual(waits, [17])
        self.assertEqual(calls, 2)

    def test_a_429_that_never_ends_gives_up(self):
        result, waits, calls = send([refusal(429, "1")])
        self.assertEqual(result, (False, "HTTP 429"))
        self.assertEqual(len(waits), m.RATE_LIMIT_RETRIES)
        self.assertEqual(calls, m.RATE_LIMIT_RETRIES + 1)

    def test_retry_after_is_kept_between_a_second_and_a_minute(self):
        for given, waited in (("0", 1), ("3600", 60), (None, 60), ("soon", 60)):
            with self.subTest(retry_after=given):
                _, waits, _ = send([refusal(429, given), Answer()])
                self.assertEqual(waits, [waited])

    def test_other_refusals_are_not_sent_again(self):
        for code in (400, 401, 403, 422):
            with self.subTest(code=code):
                result, waits, calls = send([refusal(code), Answer()])
                self.assertEqual(result, (False, f"HTTP {code}"))
                self.assertEqual((waits, calls), ([], 1))

    def test_a_server_error_is_still_tried_twice(self):
        result, waits, calls = send([refusal(500), refusal(503)])
        self.assertEqual(result, (False, "HTTP 503"))
        self.assertEqual((waits, calls), ([2], 2))

    def test_waiting_on_a_429_does_not_spend_the_server_error_retry(self):
        result, _, calls = send([refusal(429, "1"), refusal(500), Answer()])
        self.assertEqual(result, (True, "202"))
        self.assertEqual(calls, 3)


if __name__ == "__main__":
    unittest.main()
