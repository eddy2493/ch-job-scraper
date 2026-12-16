from lib.base_joblisting import JobListing
from lib.base_scraper import JobScraper
from typing import List, Dict, Any
import requests
import logging
import html
import re


class BKBJobListing(JobListing):
    def __init__(self, listing_id: str, title: str, link: str, activity: str, division: str, workload: str):
        self.id = listing_id
        self.title = title
        self.link = link
        self.company = "BKB"
        self.activity = activity
        self.division = division
        self.workload = workload

    def get_id(self) -> str:
        return self.id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "link": self.link,
            "activity": self.activity,
            "division": self.division,
            "workload": self.workload,
        }


class BKBJobScraper(JobScraper):
    """BKB runs Abacus-Umantis but mirrors every posting onto bkb.ch, where the
    "Offene Stellen" page is fed by a Sitecore JSON endpoint. That endpoint is far
    easier to read than the Umantis frontend, so we use it. The `jobs` GUID identifies
    the job-listing item the page is bound to.

    All postings are in Basel, so we only narrow by Tätigkeit (fieldofactivity), plus
    quant/trading/portfolio matches by title.
    """

    API_URL = "https://www.bkb.ch/de/api/jobssearch/search"
    JOBS_ITEM_ID = "{1904BE23-BDBF-49D0-8769-4601E0206885}"
    MAX_PAGES = 20  # the endpoint is 0-indexed and returns an empty list past the end

    KEEP_ACTIVITY_KEYWORDS = (
        "informatik",                    # Informatik Services
        "projektmanagement",             # Prozess- und Projektmanagement, Sourcing
        "kanalmanagement",               # Produkt-, Segments- und Kanalmanagement
        "asset management",
        "risiko",
        "treasury",
        "handel",
    )
    TITLE_KEYWORDS = ("quant", "trading", "portfolio", "data", "architect", "engineer", "developer")

    def __init__(self):
        super().__init__(company_name="BKB")
        self.logo_path = "lib/bkb.png"
        self.headers = {
            'accept': 'application/json, text/plain, */*',
            'referer': 'https://www.bkb.ch/de/die-basler-kantonalbank/jobs-und-karriere/offene-stellen',
            'user-agent': 'Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36',
        }

    def _keep(self, title: str, activity: str) -> bool:
        if any(kw in activity.lower() for kw in self.KEEP_ACTIVITY_KEYWORDS):
            return True
        return any(kw in title.lower() for kw in self.TITLE_KEYWORDS)

    def scrape(self) -> List[BKBJobListing]:
        listings = []

        try:
            seen = 0
            for page in range(self.MAX_PAGES):
                params = {
                    "sc_site": "bkb.website",
                    "jobs": self.JOBS_ITEM_ID,
                    "predefinedFilter": "",
                    "page": page,
                }
                resp = requests.get(self.API_URL, headers=self.headers, params=params, timeout=20)
                if resp.status_code != 200:
                    logging.error(f"BKB jobs API returned {resp.status_code}")
                    break

                data = resp.json()
                results = data.get("results", [])
                if not results:
                    break
                seen += len(results)

                for job in results:
                    title = html.unescape(job.get("title", ""))
                    activity = html.unescape(job.get("fieldofactivity", ""))
                    if not self._keep(title, activity):
                        continue

                    url = job.get("link", {}).get("url", "")
                    link = f"https://www.bkb.ch{url}" if url.startswith("/") else url

                    # The detail slug ends in the Umantis vacancy number, which is the
                    # only stable id the listing exposes.
                    match = re.search(r"-(\d+)$", url)
                    listing_id = match.group(1) if match else url

                    listings.append(BKBJobListing(
                        listing_id=listing_id,
                        title=title,
                        link=link,
                        activity=activity,
                        division=html.unescape(job.get("division", "")),
                        workload=job.get("workload", ""),
                    ))

                if seen >= data.get("resultsTotalCount", 0):
                    break

            self.current_listings = listings
            return listings

        except Exception as e:
            logging.error(f"Error scraping BKB jobs: {e}")
            return []

    def _create_listing_from_dict(self, data: Dict[str, Any]) -> BKBJobListing:
        return BKBJobListing(
            listing_id=data["id"],
            title=data["title"],
            link=data["link"],
            activity=data["activity"],
            division=data["division"],
            workload=data["workload"],
        )
