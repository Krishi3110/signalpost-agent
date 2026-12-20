"""Offline tests (no network): run with `python -m unittest test_offline`."""
import asyncio, unittest
from unittest import mock
import httpx
import api_gov, scraper
from models import CompanyProfile, Fact
from datetime import datetime, timezone

def fact(v): return Fact(value=v, source_url="https://data.brreg.no/x", fetched_at=datetime.now(timezone.utc))

class FakeClient:
    def __init__(self, status, payload=None): self.status, self.payload, self.calls = status, payload, 0
    async def __aenter__(self): return self
    async def __aexit__(self, *a): pass
    async def get(self, url, headers=None):
        self.calls += 1
        return httpx.Response(self.status, json=self.payload, request=httpx.Request("GET", url))

class Tests(unittest.TestCase):
    def test_same_site(self):
        self.assertTrue(scraper.same_site("www.firma.no", "firma.no"))
        self.assertFalse(scraper.same_site("firma.no", "evil.no"))

    def test_basic_info_404_is_not_retried(self):
        fc = FakeClient(404)
        with mock.patch.object(api_gov.httpx, "AsyncClient", lambda **k: fc):
            self.assertIsNone(asyncio.run(api_gov.fetch_brreg_basic_info("123456789")))
        self.assertEqual(fc.calls, 1)

    def test_financials_pick_latest_period(self):
        data = [
            {"regnskapsperiode": {"tilDato": "2022-12-31"}, "valuta": "NOK", "resultatregnskapResultat": {"driftsresultat": {"driftsinntekter": {"sumDriftsinntekter": 1}}}},
            {"regnskapsperiode": {"tilDato": "2024-12-31"}, "valuta": "NOK", "resultatregnskapResultat": {"driftsresultat": {"driftsinntekter": {"sumDriftsinntekter": 3}}}},
        ]
        fc = FakeClient(200, data)
        p = CompanyProfile(orgnr="123456789", company_name=fact("X"))
        with mock.patch.object(api_gov.httpx, "AsyncClient", lambda **k: fc):
            p = asyncio.run(api_gov.fetch_brreg_financials(p))
        self.assertEqual(p.facts["revenue"].value, 3)
        self.assertEqual(p.facts["financial_year_end"].value, "2024-12-31")

    def test_financials_404_fast(self):
        fc = FakeClient(404)
        p = CompanyProfile(orgnr="123456789", company_name=fact("X"))
        with mock.patch.object(api_gov.httpx, "AsyncClient", lambda **k: fc):
            asyncio.run(api_gov.fetch_brreg_financials(p))
        self.assertEqual(fc.calls, 1)

if __name__ == "__main__":
    unittest.main()
