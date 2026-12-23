"""Finds the startup that a scraped item is about."""

import re
import unicodedata
from urllib.parse import urlsplit

from pydantic import HttpUrl, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from db.models import Startup
from sources.base import Company

# Sites where a page says nothing about the company's domain, whatever the subdomain.
PLATFORMS = {
    "alleywatch.com",
    "antler.co",
    "bsky.app",
    "crunchbase.com",
    "discord.com",
    "discord.gg",
    "eu-startups.com",
    "facebook.com",
    "instagram.com",
    "linkedin.com",
    "linktr.ee",
    "producthunt.com",
    "speedrun.a16z.com",
    "t.me",
    "tiktok.com",
    "twitter.com",
    "x.com",
    "ycombinator.com",
    "youtu.be",
    "youtube.com",
}
# Sites shared by many companies, but where a subdomain can belong to a single one.
SHARED_HOSTS = {
    "apps.apple.com",
    "calendly.com",
    "chromewebstore.google.com",
    "docs.google.com",
    "drive.google.com",
    "forms.gle",
    "github.com",
    "github.io",
    "gitlab.com",
    "huggingface.co",
    "medium.com",
    "notion.site",
    "notion.so",
    "play.google.com",
    "sites.google.com",
}
LEGAL_FORMS = re.compile(r"[\s,]+(inc|llc|ltd|limited|corp|gmbh|sas|sa|bv|ab|oy)\.?$")


def domain_of(website: str | None) -> str | None:
    """The domain that identifies a company, or nothing if it is missing or shared."""
    website = (website or "").strip()
    if not website:
        return None
    try:
        host = urlsplit(website if "://" in website else f"https://{website}").hostname
    except ValueError:
        return None
    host = (host or "").rstrip(".").removeprefix("www.")
    try:
        # Accented domains can be written in two ways, such as müller.de and xn--mller-kva.de.
        host = HttpUrl(f"https://{host}").host or ""
    except ValidationError:
        return None
    if "." not in host or host in SHARED_HOSTS:
        return None
    if any(host == platform or host.endswith(f".{platform}") for platform in PLATFORMS):
        return None
    return host


def normalize_name(name: str) -> str:
    """A form of the name that ignores case, accents, punctuation and legal form."""
    decomposed = unicodedata.normalize("NFKD", name.casefold())
    name = "".join(char for char in decomposed if not unicodedata.combining(char)).strip()
    return re.sub(r"[\W_]+", "", LEGAL_FORMS.sub("", name))


class Matcher:
    """Matches companies to startups, creating the ones that don't exist yet.

    The domain decides. Names are compared only when a domain is missing on one side, since two
    companies can share a name.
    """

    def __init__(self, session: Session) -> None:
        self.session = session
        self.by_domain: dict[str, Startup] = {}
        self.by_name: dict[str, list[Startup]] = {}
        for startup in session.scalars(select(Startup).order_by(Startup.id)):
            self._index(startup)

    def match(self, company: Company) -> Startup:
        domain = domain_of(company.website)
        startup = self.by_domain.get(domain) if domain else None
        startup = startup or self._find_by_name(company, domain)
        if startup is None:
            startup = Startup(name=company.name, aliases=[], domain=domain)
            self.session.add(startup)
        elif startup.domain is None:
            self._set_domain(startup, domain)
        self._add_names(startup, company)
        return startup

    def update(self, startup: Startup, company: Company) -> None:
        """Apply the name and website of an item that has changed to the startup it describes.

        A website that already belongs to another startup is ignored.
        """
        if startup.name != company.name:
            startup.aliases = [*startup.aliases, startup.name]
            startup.name = company.name
        self._set_domain(startup, domain_of(company.website))
        self._add_names(startup, company)

    def _find_by_name(self, company: Company, domain: str | None) -> Startup | None:
        for name in (company.name, *company.aliases):
            for startup in self.by_name.get(normalize_name(name), []):
                if domain is None or startup.domain is None:
                    return startup
        return None

    def _set_domain(self, startup: Startup, domain: str | None) -> None:
        if domain is None or domain in self.by_domain:
            return
        if startup.domain and self.by_domain.get(startup.domain) is startup:
            del self.by_domain[startup.domain]
        startup.domain = domain

    def _add_names(self, startup: Startup, company: Company) -> None:
        names = dict.fromkeys([*startup.aliases, company.name, *company.aliases])
        startup.aliases = [name for name in names if name and name != startup.name]
        self._index(startup)

    def _index(self, startup: Startup) -> None:
        if startup.domain:
            self.by_domain.setdefault(startup.domain, startup)
        for name in (startup.name, *startup.aliases):
            startups = self.by_name.setdefault(normalize_name(name), [])
            if normalize_name(name) and startup not in startups:
                startups.append(startup)
