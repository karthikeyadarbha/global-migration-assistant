"""The destination pages a tester reads."""

import re
from datetime import date
from decimal import Decimal

import pytest
from conftest import sign_in

from app.data.audit import acting_as
from app.data.models_facts import (
    ItDomain,
    MoneyFigure,
    Note,
    RoleTrack,
    VisaRoute,
)
from app.data.models_reference import (
    Country,
    Destination,
    ExchangeRate,
    HouseholdProfile,
    Source,
)


@pytest.fixture
def data(session_factory):
    """India, two places with a few facts, and rates for two currencies."""
    with session_factory() as session, acting_as("test"):
        session.add(Country(country_code="IN", name="India"))
        session.flush()
        places = {
            name: Destination(
                country_code="IN", name=name, kind="city",
                coverage_status="unverified", is_baseline=name == "India")
            for name in ("Zeta", "Alpha", "India")
        }
        pdf = Source(type="other", link="book.pdf", owner="KD",
                     check_frequency="daily")
        home = HouseholdProfile(
            earners=1, adults=2, children=1, housing="flat", schooling="private")
        session.add_all([*places.values(), pdf, home])
        session.flush()
        common = dict(origin_country_code="IN", source_id=pdf.source_id,
                      as_of=date(2026, 12, 20), source_locator="p. 3")

        def money(key, place, measure, low, high, unit, currency):
            return MoneyFigure(
                record_key=key, destination_id=places[place].destination_id,
                household_profile_id=home.household_profile_id, measure=measure,
                low=Decimal(low), high=Decimal(high), unit=unit,
                currency=currency, **common)

        alpha = places["Alpha"].destination_id
        session.add_all([
            money("m1", "Alpha", "gross_pay", "13400000", "18400000",
                  "per_year", "INR"),
            money("m2", "Alpha", "tax_rate", "12", "15", "percent", None),
            money("m3", "India", "savings", "100000", "240000", "per_month",
                  "INR"),
            ItDomain(record_key="d1", destination_id=alpha, name="FinTech",
                     list_order=1, **common),
            Note(record_key="n1", destination_id=alpha, topic="safety",
                 text="<script>alert(1)</script>", states_visa_rule=False,
                 safety_score=Decimal("9.7"), **common),
            Note(record_key="n2", destination_id=alpha, topic="housing",
                 text="REJECTEDTEXT", states_visa_rule=False,
                 status="rejected", review_comment="SECRETCOMMENT", **common),
            VisaRoute(record_key="v1", destination_id=alpha, route_type="work",
                      name="UNVERIFIEDROUTE", **common),
            RoleTrack(record_key="r1", name="Data Analyst", role_group="IT",
                      **common),
            *[
                ExchangeRate(currency=code, rate_date=date(2026, 12, 20),
                             inr_per_unit=Decimal(rate), provider="p",
                             source_id=pdf.source_id)
                for code, rate in (("EUR", "98.53"), ("JPY", "0.57"))
            ],
        ])
        session.commit()
        return {name: p.destination_id for name, p in places.items()}


@pytest.fixture
def tester(client, issue, data):
    sign_in(client, issue(name="Tara", role="tester"))
    return client


# 1
@pytest.mark.parametrize("path", ["/destinations", "/destinations/1"])
def test_signed_out_visitor_is_sent_to_sign_in(client, data, path):
    response = client.get(path, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/signin")


# 2
def test_list_is_alphabetical_without_the_baseline(tester):
    page = tester.get("/destinations")
    names = re.findall(r'<a href="/destinations/\d+">([^<]+)</a>', page.text)
    assert names == ["Alpha", "Zeta"]


# 3
def test_page_shows_labelled_facts_and_no_unverified_visa(tester, data):
    page = tester.get(f"/destinations/{data['Alpha']}").text
    assert "INR 13,400,000 to 18,400,000 a year" in page
    assert "12 to 15%" in page
    assert "For 1 earner, 2 adults, 1 child, flat, private" in page
    assert "India, for comparison" in page
    assert "INR 100,000 to 240,000 a month" in page
    assert "FinTech" in page
    assert "from PDF, not yet verified" in page
    assert "UNVERIFIEDROUTE" not in page


# 4
def test_rejected_record_and_comment_appear_nowhere(tester, data):
    page = tester.get(f"/destinations/{data['Alpha']}").text
    assert "REJECTEDTEXT" not in page and "SECRETCOMMENT" not in page


# 5
def test_empty_sections_say_not_covered(tester, data):
    page = tester.get(f"/destinations/{data['Zeta']}").text
    # Visa routes, citizenship, own money, domains and notes.
    assert page.count("Not covered yet") == 5
    content = page.split("<main>")[1].split("</main>")[0]
    assert "hidden" not in content.lower()


# 6
def test_script_is_shown_as_text(tester, data):
    page = tester.get(f"/destinations/{data['Alpha']}").text
    assert "<script>alert" not in page and "&lt;script&gt;alert" in page


@pytest.mark.parametrize("number", ["999", "abc", "99999999999999999999"])
def test_unknown_destination_is_404(tester, number):
    assert tester.get(f"/destinations/{number}").status_code == 404


def test_the_baseline_has_no_page(tester, data):
    assert tester.get(f"/destinations/{data['India']}").status_code == 404
