"""The record list, record page, review actions and editing."""

import re
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal
from html import unescape

import pytest
from conftest import sign_in, token
from sqlalchemy import select

from app.data.audit import acting_as
from app.data.models_facts import (
    Citizenship,
    ItDomain,
    MoneyFigure,
    Note,
    RouteRequirement,
    VisaRoute,
)

TODAY = datetime.now(timezone.utc).date()
WEB = "https://example.org/rules"


@pytest.fixture
def data(session_factory, audit):
    """Two destinations, a web source, two notes, a domain and a money figure."""
    from app.data.models_reference import (
        Country, Destination, HouseholdProfile, Source)

    with session_factory() as session, acting_as("test"):
        session.add(Country(country_code="IN", name="India"))
        session.flush()
        places = [
            Destination(country_code="IN", name=name, kind="city",
                        coverage_status="verified")
            for name in ("Alpha", "Beta")
        ]
        web = Source(type="government", link=WEB, owner="Gov",
                     check_frequency="monthly")
        pdf = Source(type="other", link="book.pdf", owner="KD",
                     check_frequency="daily")
        home = HouseholdProfile(
            earners=1, adults=2, children=1, housing="flat", schooling="private")
        session.add_all([*places, web, pdf, home])
        session.flush()
        common = dict(origin_country_code="IN", source_id=web.source_id,
                      source_locator="p1", as_of=TODAY)
        first = Note(record_key="n1", topic="safety", text="Quiet streets",
                     states_visa_rule=False,
                     destination_id=places[0].destination_id, **common)
        second = Note(record_key="n2", topic="safety",
                      text="<script>alert(1)</script>",
                      destination_id=places[1].destination_id,
                      **{**common, "source_id": pdf.source_id})
        domain = ItDomain(record_key="d1", name="FinTech", list_order=1,
                          destination_id=places[0].destination_id,
                          status="verified", checked_on=TODAY, checked_by="x",
                          review_due=TODAY - timedelta(days=1), **common)
        money = MoneyFigure(
            record_key="m1", measure="savings", low=Decimal("10"),
            high=Decimal("20"), unit="per_month", currency="INR",
            destination_id=places[0].destination_id,
            household_profile_id=home.household_profile_id, **common)
        session.add_all([first, second, domain, money])
        session.commit()
        return dict(
            alpha=places[0].destination_id, beta=places[1].destination_id,
            first=first.note_id, second=second.note_id,
            domain=domain.it_domain_id, money=money.money_figure_id,
        )


@pytest.fixture
def signed(client, issue, data):
    sign_in(client, issue())
    return client


def fetch(session_factory, model, number):
    with session_factory() as session:
        return session.get(model, number)


def hidden(page, name):
    return re.search(rf'name="{name}" value="([^"]*)"', page.text).group(1)


def post(client, url, page=None, **values):
    page = page or client.get(url.rsplit("/", 1)[0])
    form = dict(csrf_token=hidden(page, "csrf_token"),
                seen=unescape(hidden(page, "seen")))
    return client.post(url, data={**form, **values}, follow_redirects=False)


def listed(client, query=""):
    page = client.get(f"/records{query}")
    assert page.status_code == 200
    return set(re.findall(r'<a href="/records/(\w+/\d+)', page.text))


# 1
@pytest.mark.parametrize("method, path", [
    ("get", "/records"), ("get", "/records/note/1"),
    ("get", "/records/note/1/edit"), ("post", "/records/note/1/approve"),
    ("post", "/records/note/1/needs-work"), ("post", "/records/note/1/reject"),
    ("post", "/records/note/1/edit"),
])
def test_signed_out_visitor_is_sent_to_sign_in(client, data, method, path):
    response = getattr(client, method)(path, follow_redirects=False)
    assert (response.status_code, response.headers["location"]) == (303, "/signin")


# 2
def test_filters(signed, data):
    note1, note2 = f"note/{data['first']}", f"note/{data['second']}"
    domain, money = f"it_domain/{data['domain']}", f"money_figure/{data['money']}"
    assert listed(signed) == {note1, note2, domain, money}
    assert listed(signed, "?type=note") == {note1, note2}
    assert listed(signed, f"?destination={data['beta']}") == {note2}
    assert listed(signed, "?status=verified") == {domain}
    assert listed(signed, "?overdue=1") == {domain}
    assert listed(signed, "?nonsense=1&status=bogus&type=x") == listed(signed)
    assert "unverified: 3" in signed.get("/records?status=verified").text


def test_list_is_paged_across_tables(signed, data, monkeypatch):
    from app.web import queries

    monkeypatch.setattr(queries, "PAGE_SIZE", 3)
    pages = [listed(signed), listed(signed, "?page=2")]
    assert [len(p) for p in pages] == [3, 1]
    assert not pages[0] & pages[1]


def test_next_record_keeps_the_filters(signed, data):
    page = signed.get(f"/records/note/{data['first']}?type=note")
    assert f"/records/note/{data['second']}?type=note\">Next record" in page.text
    page = signed.get(f"/records/note/{data['first']}?destination={data['alpha']}")
    assert "Next record" not in page.text


# 3
def test_approve_needs_work_and_reject(signed, data, session_factory):
    url = f"/records/note/{data['first']}"
    assert post(signed, f"{url}/approve").status_code == 303
    note = fetch(session_factory, Note, data["first"])
    assert (note.status, note.checked_by) == ("verified", "Asha")

    assert post(signed, f"{url}/needs-work", reason="check it").status_code == 303
    assert fetch(session_factory, Note, data["first"]).status == "under_review"

    assert post(signed, f"{url}/reject", reason="wrong").status_code == 303
    note = fetch(session_factory, Note, data["first"])
    assert (note.status, note.review_comment) == ("rejected", "wrong")


def test_refused_approve_shows_the_reason(signed, data, session_factory):
    response = post(signed, f"/records/note/{data['second']}/approve")
    assert response.status_code == 422
    assert "not a web address" in response.text
    assert fetch(session_factory, Note, data["second"]).status == "unverified"


# 4
def test_stale_form_gets_409_and_changes_nothing(signed, data, session_factory):
    url = f"/records/note/{data['first']}"
    old_page = signed.get(url)
    post(signed, f"{url}/needs-work", reason="first")
    response = post(signed, f"{url}/reject", old_page, reason="second")
    assert response.status_code == 409
    assert "Reload the record" in response.text
    note = fetch(session_factory, Note, data["first"])
    assert (note.status, note.review_comment) == ("under_review", "first")


def edit_form(client, url, **values):
    return post(client, url, client.get(url), **values)


# 5
def test_edit_redirects_to_the_new_version_with_history(
    signed, data, session_factory
):
    url = f"/records/money_figure/{data['money']}/edit"
    response = edit_form(
        signed, url, low="10.00", high="1,500", unit="per_month",
        currency="INR", source_locator="table 2",
    )
    assert response.status_code == 303
    location = response.headers["location"]
    assert location != url.removesuffix("/edit")

    page = signed.get(location)
    assert "version 2" in page.text
    assert "<td>High</td><td class=\"value\">20.00</td><td class=\"value\">1500.00</td>" in page.text
    old = fetch(session_factory, MoneyFigure, data["money"])
    assert (old.high, old.superseded_at is not None) == (Decimal("20"), True)
    # The old version offers no actions, and a second save of it is stale.
    assert "<h3>Actions</h3>" not in signed.get(url.removesuffix("/edit")).text
    assert signed.get(url).status_code == 409


def test_edit_adds_a_web_source_and_note_countries(signed, data, session_factory):
    url = f"/records/note/{data['second']}/edit"
    values = dict(
        text="Calm", states_visa_rule="no", source_link="https://example.org/new",
        source_locator="s3", source_owner="Gov", source_type="government",
        destinations=[str(data["alpha"]), str(data["beta"])],
    )
    refused = edit_form(signed, url, **values)  # no date for the new address
    assert refused.status_code == 422
    assert "date it states" in refused.text and "Calm" in refused.text

    response = edit_form(signed, url, **values, as_of=str(TODAY))
    assert response.status_code == 303
    new_url = response.headers["location"].split("?")[0]
    assert post(signed, f"{new_url}/approve").status_code == 303
    page = signed.get(new_url)
    assert "Alpha, Beta" in page.text
    assert 'href="https://example.org/new"' in page.text


def test_edit_that_changes_nothing_is_refused(signed, data, session_factory):
    url = f"/records/it_domain/{data['domain']}/edit"
    response = edit_form(
        signed, url, name="FinTech", list_order="1", source_locator="p1")
    assert response.status_code == 422
    assert "Nothing was changed" in response.text
    assert fetch(session_factory, ItDomain, data["domain"]).superseded_at is None
    with session_factory() as session:
        assert len(session.scalars(select(ItDomain)).all()) == 1


# 6
def test_script_is_shown_as_text_and_other_links_are_not_clickable(
    signed, data, session_factory
):
    for path in ("/records", f"/records/note/{data['second']}"):
        page = signed.get(path)
        assert "<script>alert" not in page.text
        assert "&lt;script&gt;alert" in page.text

    from app.data.models_reference import Source

    with session_factory() as session, acting_as("test"):
        source = session.scalars(select(Source).where(Source.link == "book.pdf")).one()
        source.link = "javascript:alert(1)"
        session.commit()
    page = signed.get(f"/records/note/{data['second']}")
    assert 'href="javascript:' not in page.text
    assert "not a web address" in page.text


# 7
@pytest.mark.parametrize("path", [
    "/records/nothing/1", "/records/note/999", "/records/note/abc",
    "/records/note/99999999999999999999", "/records/nothing/1/edit",
])
def test_unknown_type_or_id_is_404(signed, path):
    assert signed.get(path).status_code == 404


# Task 5: adding visa records
def submit(client, url, **values):
    csrf = hidden(client.get(url), "csrf_token")
    source = dict(
        source_link="https://gov.example/visa", source_owner="Gov",
        source_type="government", source_locator="s1", as_of=str(TODAY),
    )
    return client.post(
        url, data={"csrf_token": csrf, **source, **values},
        follow_redirects=False,
    )


def test_add_a_route_a_requirement_and_citizenship(signed, data, session_factory):
    alpha = str(data["alpha"])
    response = submit(
        signed, "/records/visa_route/new",
        destination_id=alpha, route_type="work", name="Work Pass",
    )
    assert response.status_code == 303
    route_url = response.headers["location"]
    page = signed.get(route_url)
    link = re.search(r'href="(/records/route_requirement/new\?route=\d+)"', page.text)

    response = submit(signed, link.group(1), kind="salary", value="5000")
    assert response.status_code == 303
    assert "salary: 5000.00" in signed.get(route_url).text

    response = submit(signed, "/records/citizenship/new", destination_id=alpha)
    assert response.status_code == 303

    with session_factory() as session:
        keys = [
            session.scalars(select(model.record_key)).one()
            for model in (VisaRoute, RouteRequirement, Citizenship)
        ]
    assert keys == [
        "visa-in-alpha-work-pass",
        "visa-in-alpha-work-pass-req-salary-1",
        "citizenship-in-alpha",
    ]


def test_refused_add_shows_the_reason_and_saves_nothing(
    signed, data, session_factory
):
    response = submit(
        signed, "/records/visa_route/new", destination_id=str(data["alpha"]),
        route_type="work", name="Kept name", source_link="book.pdf",
    )
    assert response.status_code == 422
    assert "http://" in response.text and 'value="Kept name"' in response.text
    with session_factory() as session:
        assert session.scalars(select(VisaRoute)).all() == []


@pytest.mark.parametrize("kind", ["note", "money_figure", "it_domain",
                                  "role_track", "nothing"])
def test_only_visa_records_have_an_add_page(signed, kind):
    assert signed.get(f"/records/{kind}/new").status_code == 404


def test_requirement_needs_a_route(signed):
    assert signed.get("/records/route_requirement/new").status_code == 404
