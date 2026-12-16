from lib.base_joblisting import JobListing
from lib.base_scraper import JobScraper
from typing import List, Dict, Any
from html import unescape
import requests
import logging
import re


class ZKBJobListing(JobListing):
    def __init__(self, listing_id: str, title: str, link: str, locations: List[str], division: str, position: str, workload: str):
        self.id = listing_id
        self.title = title
        self.link = link
        self.company = "ZKB"
        self.locations = locations
        self.division = division
        self.position = position
        self.workload = workload

    def get_id(self) -> str:
        return self.id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "link": self.link,
            "company": self.company,
            "locations": self.locations,
            "division": self.division,
            "position": self.position,
            "workload": self.workload,
        }


class ZKBJobScraper(JobScraper):
    """ZKB moved from refline to SAP SuccessFactors (jobs.zkb.ch). The job list comes from a
    JSON endpoint that needs a CSRF token, which is embedded in the careers page HTML."""

    FILTER_AREAS = {
        "Asset Management / Portfolio Management",
        "IT / Business Engineering",
        "Investment Solutions",
        "Risk",
        "Trading / Sales / Kapitalmarkt",
        "Unternehmensentwicklung / Strategie / Nachhaltigkeit",
        "Sonstige Funktionen / Spezialaufgaben",
        "Produkt- / und Kanalmanagement",
    }
    BASE = "https://jobs.zkb.ch"
    PAGE_URL = BASE + "/go/Offene-Stellen-bei-der-Z%C3%BCrcher-Kantonalbank/511074/"
    API_URL = BASE + "/services/recruiting/v1/jobs"
    CATEGORY_ID = 511074
    LOCALE = "de_DE"
    MAX_PAGES = 50

    def __init__(self):
        super().__init__(company_name="ZKB")
        self.logo_path = "lib/zkb.png"

    def scrape(self) -> List[ZKBJobListing]:
        listings = []
        try:
            session = requests.Session()
            session.headers.update({
                "User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36",
            })
            page = session.get(self.PAGE_URL, timeout=20)
            token = re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}", page.text)
            if page.status_code != 200 or not token:
                logging.error(f"Could not scrape ZKB (status={page.status_code}, csrf={'found' if token else 'missing'})")
                return []
            headers = {"X-CSRF-Token": token.group(0), "Origin": self.BASE, "Referer": self.PAGE_URL}

            seen = set()
            total = None
            for page_number in range(self.MAX_PAGES):
                body = {"locale": self.LOCALE, "pageNumber": page_number, "sortBy": "", "keywords": "",
                        "location": "", "facetFilters": {}, "brand": "", "skills": [],
                        "categoryId": self.CATEGORY_ID, "alertId": "", "rcmCandidateId": ""}
                resp = session.post(self.API_URL, json=body, headers=headers, timeout=20)
                if resp.status_code != 200:
                    logging.error(f"ZKB API returned {resp.status_code} on page {page_number}")
                    break
                data = resp.json()
                total = data.get("totalJobs", total)
                results = data.get("jobSearchResult", [])
                if not results:
                    break
                for item in results:
                    job = self.extract_description(item.get("response", {}))
                    if job and job.id not in seen:
                        seen.add(job.id)
                        if job.division in self.FILTER_AREAS:
                            listings.append(job)
                if total is not None and len(seen) >= total:
                    break

            self.current_listings = listings
        except Exception as e:
            logging.error(f"Error scraping ZKB jobs: {e}")
        return listings

    def extract_description(self, job: Dict[str, Any]) -> ZKBJobListing:
        job_id = str(job.get("id", ""))
        if not job_id:
            return None
        title = unescape(job.get("unifiedStandardTitle") or job.get("urlTitle", ""))
        link = f"{self.BASE}/job/{unescape(job.get('urlTitle', ''))}/{job_id}-{self.LOCALE}/"
        division = (job.get("cust_postingDep") or [""])[0]
        locations = [re.sub(r"<br\s*/?>", "", l).strip() for l in job.get("jobLocationShort", [])]
        workload = (job.get("cust_postingCatFTE") or [""])[0]
        return ZKBJobListing(job_id, title, link, locations, division, title, workload)

    def _create_listing_from_dict(self, data: Dict[str, Any]) -> ZKBJobListing:
        return ZKBJobListing(
            data["id"],
            data["title"],
            data["link"],
            data["locations"],
            data["division"],
            data["position"],
            data["workload"],
        )
