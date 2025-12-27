"""Web scraper for Prameya e-paper."""

import logging
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from config import (
    BASE_URL,
    HEADERS,
    TIMEOUT,
    MAX_RETRIES,
    RETRY_DELAY,
    PAGE_IMG_SELECTOR,
    OVERLAY_LINK_SELECTOR,
    IMAGES_DIR,
)
from utils import (
    fetch_url,
    get_image_url_from_img_element,
    parse_coordinates,
    parse_overlay_coordinates_from_style,
    clean_filename,
    ensure_dir,
    get_page_number_from_slno,
    parse_edition_date,
)

logger = logging.getLogger(__name__)


class PrameyaScraper:
    """Scraper for Prameya e-paper website."""

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    def fetch_editions_from_main_site(self) -> List[Dict]:
        """
        Fetch all available editions from the main Prameya website.

        Returns:
            List[Dict]: List of edition dictionaries with name, date, and URL
        """
        logger.info("Fetching editions from main site...")

        try:
            response = fetch_url(BASE_URL, HEADERS, TIMEOUT, MAX_RETRIES, RETRY_DELAY)
            soup = BeautifulSoup(response.text, "html.parser")

            editions = []

            # Look for edition links in the page
            for link in soup.find_all("a", href=True):
                href = str(link["href"]) if link["href"] else ""
                text = link.get_text(strip=True)

                # Look for patterns that suggest edition links
                if self._is_edition_link(href, text):
                    full_url = urljoin(BASE_URL, href)
                    edition_name = self._extract_edition_name(href, text)
                    edition_date = parse_edition_date(full_url)

                    if edition_name and full_url not in [
                        e["edition_url"] for e in editions
                    ]:
                        editions.append(
                            {
                                "edition_name": edition_name,
                                "edition_date": edition_date or "2024-01-01",
                                "edition_url": full_url,
                            }
                        )

            logger.info(f"Found {len(editions)} editions")
            return editions

        except Exception as e:
            logger.error(f"Failed to fetch editions: {e}")
            return []

    def _is_edition_link(self, href: str, text: str) -> bool:
        """Check if a link appears to be an edition link."""
        edition_keywords = [
            "epaper",
            "edition",
            "bhubaneswar",
            "cuttack",
            "sambalpur",
            "berhampur",
            "rourkela",
            "puri",
            "kendrapara",
            "angul",
            "jharsuguda",
            "balasore",
            "baripada",
            "koraput",
            "jeypore",
        ]

        href_lower = href.lower()
        text_lower = text.lower()

        # Check URL pattern or text content
        if any(keyword in href_lower for keyword in edition_keywords):
            return True

        if any(keyword in text_lower for keyword in edition_keywords):
            return True

        # Check for date patterns in URL
        import re

        if re.search(r"/\d{4}-\d{2}-\d{2}/", href):
            return True

        return False

    def _extract_edition_name(self, href: str, text: str) -> Optional[str]:
        """Extract edition name from href or text."""
        href_lower = href.lower()

        # Try to get name from URL path
        parts = [p for p in href.split("/") if p]
        if parts:
            # Last path component often contains the edition name
            name = clean_filename(parts[-1])
            if len(name) > 3:
                return name

        # Fallback to text content
        if text:
            return clean_filename(text)

        return None

    def fetch_page_data_from_edition(self, edition_url: str) -> Dict:
        """
        Fetch page data from edition page.
        Finds all page images with class 'page-img' and extracts data-slno.

        Returns:
            Dict: Edition information with pages data
        """
        logger.info(f"Fetching page data from edition: {edition_url}")

        try:
            response = fetch_url(
                edition_url, HEADERS, TIMEOUT, MAX_RETRIES, RETRY_DELAY
            )
            soup = BeautifulSoup(response.text, "html.parser")

            # Find all page images
            page_imgs = soup.select(PAGE_IMG_SELECTOR)

            pages = []
            for img in page_imgs:
                data_slno = img.get("data-slno")
                if data_slno:
                    data_slno_str = str(data_slno)
                    page_number = get_page_number_from_slno(data_slno_str)
                    img_url = get_image_url_from_img_element(img, edition_url)

                    if img_url:
                        pages.append(
                            {
                                "page_number": page_number,
                                "data_slno": data_slno_str,
                                "img_url": img_url,
                                "page_url": edition_url,
                            }
                        )

            # Sort by page number
            pages.sort(key=lambda x: x["page_number"])

            logger.info(f"Found {len(pages)} pages")

            return {"edition_url": edition_url, "pages": pages}

        except Exception as e:
            logger.error(f"Failed to fetch page data: {e}")
            return {"edition_url": edition_url, "pages": []}

    def fetch_overlay_links(self, edition_url: str, data_slno: str) -> List[Dict]:
        """
        Fetch overlay links for a specific page (by data-slno).
        Finds all <a> tags with matching data-slno attribute.

        Returns:
            List[Dict]: List of overlay dictionaries with coordinates
        """
        logger.debug(f"Fetching overlay links for data-slno: {data_slno}")

        try:
            response = fetch_url(
                edition_url, HEADERS, TIMEOUT, MAX_RETRIES, RETRY_DELAY
            )
            soup = BeautifulSoup(response.text, "html.parser")

            # Find all overlay links with matching data-slno
            overlay_links = soup.find_all("a", attrs={"data-slno": data_slno})

            overlays = []
            for link in overlay_links:
                coords = self._extract_coordinates_from_link(link)
                if coords:
                    overlays.append(
                        {
                            "data_slno": data_slno,
                            "coordinates": coords,
                            "href": link.get("href", ""),
                            "text": link.get_text(strip=True),
                        }
                    )

            logger.debug(f"Found {len(overlays)} overlays for page {data_slno}")
            return overlays

        except Exception as e:
            logger.error(f"Failed to fetch overlay links: {e}")
            return []

    def _extract_coordinates_from_link(self, link) -> Optional[Dict]:
        """Extract coordinates from an overlay link."""
        # Try attributes first
        coords = parse_coordinates(link)
        if coords:
            return coords

        # Try style attribute
        style = link.get("style", "")
        coords = parse_overlay_coordinates_from_style(style)
        if coords:
            return coords

        # Try data attributes with different naming
        for attr in ["data-coords", "data-rect", "data-overlay"]:
            value = link.get(attr)
            if value:
                import json

                try:
                    coords = json.loads(value)
                    if isinstance(coords, dict):
                        return coords
                except (json.JSONDecodeError, ValueError):
                    pass

        return None

    def download_page_image(
        self, img_url: str, edition_name: str, page_number: int
    ) -> Optional[str]:
        """
        Download a page image and save to disk.

        Returns:
            Optional[str]: Path to downloaded image, or None if failed
        """
        try:
            response = fetch_url(img_url, HEADERS, TIMEOUT, MAX_RETRIES, RETRY_DELAY)

            # Create edition directory
            edition_dir = IMAGES_DIR / clean_filename(edition_name)
            edition_dir.mkdir(parents=True, exist_ok=True)

            # Generate filename
            filename = f"{clean_filename(edition_name)}_page{page_number}.jpg"
            filepath = edition_dir / filename

            # Save image
            with open(filepath, "wb") as f:
                f.write(response.content)

            logger.info(f"Downloaded page image: {filepath}")
            return str(filepath)

        except Exception as e:
            logger.error(f"Failed to download page image: {e}")
            return None
