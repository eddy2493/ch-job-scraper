from lib.base_joblisting import JobListing
from lib.base_scraper import JobScraper
from typing import List, Dict, Any
from bs4 import BeautifulSoup
import requests
import logging
import re


class LUKBJobListing(JobListing):
    def __init__(self, listing_id: str, title: str, link: str, location: str, workload: str):
        self.id = listing_id
        self.title = title
        self.link = link
        self.company = "LUKB"
        self.location = location
        self.workload = workload

    def get_id(self) -> str:
        return self.id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "link": self.link,
            "location": self.location,
            "workload": self.workload,
        }


class LUKBJobScraper(JobScraper):
    """LUKB embeds the prospective.ch career center (id 660) as an iframe on
    lukb.ch/ueber-uns/jobs/offene-stellen. The career center renders server-side, so we
    hit it directly.

    filter_20 picks the job category - 1242439,1242440 is what the "Alle Stellen" tab
    sends and leaves out Schnuppertage, Lehrstellen, Praktika and Trainee postings.
    filter_40 is the Fachbereich. Its option ids are customer-specific numbers, so we
    read them off the page and match on the visible label instead of hardcoding ids.
    The job rows themselves carry no Fachbereich, hence the two requests: one to resolve
    the labels, one to fetch the filtered list.
    """

    BASE_URL = "https://ohws.prospective.ch/public/v1/careercenter/660/"
    ALL_JOBS_FILTER = "1242439,1242440"
    PAGE_SIZE = 100  # the career center pages at 6 without an explicit limit

    KEEP_AREAS = {
        "Asset Management",
        "Data / Analytics / KI",
        "Informatik",
        "Projektleitung / Businessanalyse",
        "Risikomanagement",
        "Strukturierte Produkte",
        "System- / Prozessmanagement",
        "Unternehmensentwicklung",
    }

    def __init__(self):
        super().__init__(company_name="LUKB")
        self.logo_path = "lib/lukb.png"
        self.headers = {
            'accept': 'text/html,application/xhtml+xml',
            'referer': 'https://www.lukb.ch/',
            'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36',
        }

    def _fetch(self, params: Dict[str, Any]) -> BeautifulSoup:
        resp = requests.get(self.BASE_URL, headers=self.headers, params=params, timeout=20)
        if resp.status_code != 200:
            logging.error(f"LUKB career center returned {resp.status_code}")
            return None
        return BeautifulSoup(resp.content, "html.parser")

    def _area_ids(self, soup: BeautifulSoup) -> List[str]:
        """Map the Fachbereich labels we care about back to their filter option ids."""
        select = soup.find("select", attrs={"name": "filter_40"})
        if not select:
            logging.warning("LUKB - no Fachbereich filter found")
            return []

        ids, seen = [], set()
        for option in select.find_all("option"):
            label = option.get_text(strip=True)
            value = option.get("value", "")
            if value and label in self.KEEP_AREAS:
                ids.append(value)
                seen.add(label)

        missing = self.KEEP_AREAS - seen
        if missing:
            logging.warning(f"LUKB - Fachbereich labels not on the page: {sorted(missing)}")
        return ids

    def scrape(self) -> List[LUKBJobListing]:
        try:
            base_params = {"filter_20": self.ALL_JOBS_FILTER, "limit": self.PAGE_SIZE}

            soup = self._fetch(base_params)
            if soup is None:
                return []

            area_ids = self._area_ids(soup)
            if not area_ids:
                logging.error("LUKB - could not resolve any Fachbereich ids")
                return []

            soup = self._fetch({**base_params, "filter_40": ",".join(area_ids)})
            if soup is None:
                return []

            listings = []
            for block in soup.find_all("div", class_="jobWrapper"):
                job = self._extract_job(block)
                if job:
                    listings.append(job)

            self.current_listings = listings
            return listings

        except Exception as e:
            logging.error(f"Error scraping LUKB jobs: {e}")
            return []

    def _extract_job(self, block: Any) -> LUKBJobListing:
        link_tag = block.find("a", class_="arrowLinkJob")
        title_tag = block.find("h2")
        if not link_tag or not title_tag:
            return None

        link = link_tag.get("href", "")
        # The link ends in the posting's uuid: .../public/v1/jobs/<uuid>
        match = re.search(r"/jobs/([0-9a-f-]+)", link)
        listing_id = match.group(1) if match else link

        location, workload = "", ""
        meta = block.find("span", class_="locationPensum")
        if meta:
            workload_tag = meta.find("span", class_="workload")
            if workload_tag:
                workload = workload_tag.get_text(strip=True)
                workload_tag.extract()
            location = meta.get_text(strip=True).strip("—").strip()

        return LUKBJobListing(
            listing_id=listing_id,
            title=title_tag.get_text(strip=True),
            link=link,
            location=location,
            workload=workload,
        )

    def _create_listing_from_dict(self, data: Dict[str, Any]) -> LUKBJobListing:
        return LUKBJobListing(
            listing_id=data["id"],
            title=data["title"],
            link=data["link"],
            location=data["location"],
            workload=data["workload"],
        )
