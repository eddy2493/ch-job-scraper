from lib.base_joblisting import JobListing
from lib.base_scraper import JobScraper
from typing import List, Dict, Any
import requests
import logging


class GetYourGuideJobListing(JobListing):
    def __init__(self, listing_id: str, title: str, team: str, location: str, link: str):
        self.id = listing_id
        self.title = title
        self.team = team
        self.location = location
        self.link = link
        self.company = "GetYourGuide"

    def get_id(self) -> str:
        return self.id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "team": self.team,
            "location": self.location,
            "link": self.link
        }


class GetYourGuideJobScraper(JobScraper):
    def __init__(self):
        super().__init__(company_name="GetYourGuide")
        # GetYourGuide moved from Greenhouse to Ashby
        self.api_url = "https://api.ashbyhq.com/posting-api/job-board/getyourguide"
        self.location = "zurich"
        self.logo_path = "lib/getyourguide.png"

    def scrape(self) -> List[GetYourGuideJobListing]:
        """Scrape job listings from GetYourGuide's Ashby job board API."""
        listings = []

        try:
            response = requests.get(self.api_url, timeout=20)
            if response.status_code != 200:
                logging.error(f"Error fetching jobs: {response.status_code}")
                return listings

            for job in response.json().get("jobs", []):
                if not job.get("isListed", True):
                    continue
                locations = [job.get("location") or ""] + [
                    l.get("location", "") if isinstance(l, dict) else str(l)
                    for l in job.get("secondaryLocations") or []
                ]
                if not any(self.location in loc.lower() or "zürich" in loc.lower() for loc in locations):
                    continue

                listings.append(GetYourGuideJobListing(
                    listing_id=job["id"],
                    title=job.get("title", ""),
                    team=job.get("team") or job.get("department") or "",
                    location=job.get("location", ""),
                    link=job.get("jobUrl", ""),
                ))

            self.current_listings = listings

        except Exception as e:
            logging.error(f"Error scraping GetYourGuide jobs: {e}")

        return listings

    def _create_listing_from_dict(self, data: Dict[str, Any]) -> GetYourGuideJobListing:
        """Convert a dictionary back into a GetYourGuideJobListing object."""
        return GetYourGuideJobListing(
            listing_id=data["id"],
            title=data["title"],
            team=data["team"],
            location=data["location"],
            link=data["link"]
        )