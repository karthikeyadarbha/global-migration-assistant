"""The destination pages, which only a reviewer may open."""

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
def reviewer(client, issue, data):
    sign_in(client, issue(name="Ravi", role="reviewer"))
    return client


# 1
@pytest.mark.parametrize("path", ["/destinations", "/destinations/1"])
def test_signed_out_visitor_is_sent_to_sign_in(client, data, path):
    response = client.get(path, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/signin")


# 2
def test_list_is_alphabetical_without_the_baseline(reviewer):
    page = reviewer.get("/destinations")
    names = re.findall(r'<a href="/destinations/\d+">([^<]+)</a>', page.text)
    assert names == ["Alpha", "Zeta"]


# 3
def test_page_shows_labelled_facts_and_no_unverified_visa(reviewer, data):
    page = reviewer.get(f"/destinations/{data['Alpha']}").text
    assert "INR 13,400,000 to 18,400,000 a year" in page
    assert "12 to 15%" in page
    assert "For 1 earner, 2 adults, 1 child, flat, private" in page
    assert "India, for comparison" in page
    assert "INR 100,000 to 240,000 a month" in page
    assert "FinTech" in page
    assert "from PDF, not yet verified" in page
    assert "UNVERIFIEDROUTE" not in page


# 4
def test_rejected_record_and_comment_appear_nowhere(reviewer, data):
    page = reviewer.get(f"/destinations/{data['Alpha']}").text
    assert "REJECTEDTEXT" not in page and "SECRETCOMMENT" not in page


# 5
def test_empty_sections_say_not_covered(reviewer, data):
    page = reviewer.get(f"/destinations/{data['Zeta']}").text
    # Visa routes, citizenship, own money, domains and notes.
    assert page.count("Not covered yet") == 5
    content = page.split("<main>")[1].split("</main>")[0]
    assert "hidden" not in content.lower()


# 6
def test_script_is_shown_as_text(reviewer, data):
    page = reviewer.get(f"/destinations/{data['Alpha']}").text
    assert "<script>alert" not in page and "&lt;script&gt;alert" in page


@pytest.mark.parametrize("number", ["999", "abc", "99999999999999999999"])
def test_unknown_destination_is_404(reviewer, number):
    assert reviewer.get(f"/destinations/{number}").status_code == 404


def test_the_baseline_has_no_page(reviewer, data):
    assert reviewer.get(f"/destinations/{data['India']}").status_code == 404


# Task 4: currency, safety scores and role tracks
def test_chosen_currency_shows_amounts_rate_and_date(reviewer, data):
    url = f"/destinations/{data['Alpha']}"
    page = reviewer.get(f"{url}?currency=EUR").text
    assert "about EUR 136,000 to 187,000 a year" in page
    assert "about EUR 1,010 to 2,440 a month" in page  # the baseline too
    assert "1 EUR = ₹98.53 on 2026-12-20" in page
    assert "12 to 15%" in page
    # Not remembered: the next visit is in rupees again.
    assert "INR 13,400,000" in reviewer.get(url).text


@pytest.mark.parametrize("currency", ["XXX", "", "INR"])
def test_unknown_currency_shows_rupees(reviewer, data, currency):
    page = reviewer.get(f"/destinations/{data['Alpha']}?currency={currency}").text
    assert "INR 13,400,000 to 18,400,000 a year" in page
    assert " = ₹" not in page


def test_safety_page_lists_scores_first(reviewer):
    page = reviewer.get("/safety").text
    assert page.index(">Alpha<") < page.index(">Zeta<")
    assert "9.7" in page and "method not stated" in page
    assert "from PDF, not yet verified" in page


def test_roles_page_shows_status(reviewer):
    page = reviewer.get("/roles").text
    assert "Data Analyst" in page and "from PDF, not yet verified" in page


@pytest.mark.parametrize("path", ["/safety", "/roles"])
def test_new_pages_need_sign_in(client, data, path):
    assert client.get(path, follow_redirects=False).status_code == 303


def test_money_says_which_roles_it_is_for(reviewer, data):
    line = "No seniority level is stated."
    assert line in reviewer.get(f"/destinations/{data['Alpha']}").text
    # Zeta has no figure of its own, but shows India's beside it.
    assert line in reviewer.get(f"/destinations/{data['Zeta']}").text


@pytest.mark.parametrize("path", ["/destinations", "/destinations/1", "/safety", "/roles"])
def test_a_tester_is_refused_the_reading_pages(client, issue, data, path):
    sign_in(client, issue(name="Tara", role="tester"))
    response = client.get(path)
    assert response.status_code == 403
    assert "for reviewers only" in response.text
