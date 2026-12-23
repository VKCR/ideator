import pytest
from sqlalchemy.orm import Session

from actions.matching import Matcher, domain_of, normalize_name
from sources.base import Company


@pytest.mark.parametrize(
    ("website", "domain"),
    [
        ("https://www.Acme.com/about?x=1", "acme.com"),
        ("acme.com", "acme.com"),
        ("https://www.Müller.de", "xn--mller-kva.de"),
        ("straße.de", "xn--strae-oqa.de"),
        ("https://xn--mller-kva.de", "xn--mller-kva.de"),
        ("https://xn--99999999999.de", None),
        ("https://acme.github.io", "acme.github.io"),
        ("https://github.com/acme", None),
        ("https://www.linkedin.com/company/acme", None),
        ("https://fr.linkedin.com/company/acme", None),
        ("https://netflix.com", "netflix.com"),
        ("http://[broken", None),
        ("soon", None),
        ("", None),
        (None, None),
    ],
)
def test_domain_of(website: str | None, domain: str | None) -> None:
    assert domain_of(website) == domain


@pytest.mark.parametrize(
    ("one", "other"),
    [("Acme, Inc.", "acme"), ("Café-Tech SAS", "cafe tech"), ("Open AI", "OpenAI")],
)
def test_names_that_are_the_same(one: str, other: str) -> None:
    assert normalize_name(one) == normalize_name(other)


def test_legal_form_is_only_removed_as_a_separate_word() -> None:
    assert normalize_name("Visa") == "visa"


def test_same_domain_is_the_same_startup(session: Session) -> None:
    matcher = Matcher(session)
    acme = matcher.match(Company("Acme", "https://acme.com"))
    assert matcher.match(Company("Acme Robotics", "http://www.acme.com/en")) is acme
    assert acme.aliases == ["Acme Robotics"]


def test_same_name_matches_when_a_domain_is_missing(session: Session) -> None:
    matcher = Matcher(session)
    acme = matcher.match(Company("Acme"))
    assert matcher.match(Company("ACME", "https://acme.com")) is acme
    assert acme.domain == "acme.com"
    assert matcher.match(Company("Former", aliases=("Acme",))) is acme


def test_same_name_with_another_domain_is_another_startup(session: Session) -> None:
    matcher = Matcher(session)
    acme = matcher.match(Company("Acme", "https://acme.com"))
    assert matcher.match(Company("Acme", "https://acme.io")) is not acme


def test_names_without_letters_never_match(session: Session) -> None:
    matcher = Matcher(session)
    assert matcher.match(Company("!!!")) is not matcher.match(Company("???"))


def test_startups_are_found_again_later(session: Session) -> None:
    acme = Matcher(session).match(Company("Acme", "https://acme.com", ("Old Acme",)))
    session.commit()
    assert Matcher(session).match(Company("Old Acme")) is acme


def test_a_domain_is_never_given_to_two_startups(session: Session) -> None:
    matcher = Matcher(session)
    foo = matcher.match(Company("Foo"))
    labs = matcher.match(Company("Foo Labs", "https://foo.io"))
    matcher.update(foo, Company("Foo", "https://foo.io"))
    assert (foo.domain, labs.domain) == (None, "foo.io")


def test_a_domain_that_a_startup_leaves_is_free(session: Session) -> None:
    matcher = Matcher(session)
    old = matcher.match(Company("Old", "https://old.com"))
    matcher.update(old, Company("Old", "https://new.com"))
    assert matcher.match(Company("Other", "https://old.com")) is not old
    assert matcher.match(Company("New", "https://new.com")) is old
