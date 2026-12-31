"""The privacy notice and credits page."""

from sqlalchemy import select

from app.core import credits
from app.data.models_facts import VisaRoute
from app.data.models_reference import Destination, Source


def test_the_privacy_notice_needs_no_sign_in(client, monkeypatch):
    monkeypatch.delenv("CONTACT_EMAIL", raising=False)
    page = client.get("/privacy")
    assert page.status_code == 200
    assert "30 days" in page.text and "person who shared the link" in page.text


def test_the_notice_names_who_runs_it(client, monkeypatch):
    monkeypatch.setenv("OPERATOR_NAME", "Example Operator")
    monkeypatch.setenv("CONTACT_EMAIL", "help@example.com")
    page = client.get("/privacy").text
    assert "Example Operator" in page and "mailto:help@example.com" in page


def test_every_page_links_to_both(client):
    page = client.get("/signin").text
    assert 'href="/privacy"' in page and 'href="/sources"' in page


def test_only_sources_of_facts_on_show_are_credited(session, reference, client):
    place = session.scalars(
        select(Destination).where(Destination.is_baseline.is_(False))).first()
    rows = {}
    for owner, link, status in (
            ("Shown Office", "https://www.gov.uk/x", "verified"),
            ("Hidden Office", "https://example.org/y", "unverified")):
        source = Source(type="government", link=link, owner=owner,
                        check_frequency="monthly")
        session.add(source)
        session.flush()
        rows[status] = VisaRoute(
            record_key=owner, destination_id=place.destination_id,
            route_type="work", name=owner, status=status,
            checked_on=None if status == "unverified" else source.created_at.date(),
            checked_by=None if status == "unverified" else "t",
            origin_country_code="IN", source_id=source.source_id)
    held = Source(type="other web page", link="book.pdf", owner="A Person",
                  check_frequency="monthly")
    session.add(held)
    session.flush()
    rows["pdf"] = VisaRoute(
        record_key="pdf", destination_id=place.destination_id,
        route_type="work", name="From a file", status="verified",
        checked_on=held.created_at.date(), checked_by="t",
        origin_country_code="IN", source_id=held.source_id)
    session.add_all(rows.values())
    session.commit()

    assert [c.owner for c in credits.credits(session)] == [
        credits.UNPUBLISHED, "Shown Office"]
    page = client.get("/sources").text
    assert "Open Government Licence" in page and "Hidden Office" not in page
    assert "A Person" not in page
