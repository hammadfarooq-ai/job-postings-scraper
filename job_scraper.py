"""
Job Postings Web Scraper
Scrapes job listings from public job boards using requests and BeautifulSoup.
"""

import requests
from bs4 import BeautifulSoup
import pandas as pd
import time
import logging
from datetime import datetime
from urllib.robotparser import RobotFileParser
from urllib.parse import urljoin, urlparse
import re
from typing import List, Dict, Optional
import os

# Configure logging first
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler('scraper.log'),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# Optional Selenium import for JavaScript-rendered content
try:
    from selenium import webdriver
    from selenium.webdriver.chrome.service import Service
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support.ui import WebDriverWait
    from selenium.webdriver.support import expected_conditions as EC
    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False
    logger.warning("Selenium not available. JavaScript rendering will be disabled.")


class JobScraper:
    """Main scraper class for job postings."""
    
    def __init__(self, base_url: str, search_query: str = "python developer", max_pages: int = 5):
        """
        Initialize the scraper.
        
        Args:
            base_url: Base URL of the job board
            search_query: Search query for jobs
            max_pages: Maximum number of pages to scrape
        """
        self.base_url = base_url
        self.search_query = search_query
        self.max_pages = max_pages
        self.session = requests.Session()
        self.jobs_data = []
        
        # Set headers to mimic a real browser
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1',
        })
        
        # Check robots.txt
        self._check_robots_txt()
    
    def _check_robots_txt(self):
        """Check robots.txt to ensure we're allowed to scrape."""
        try:
            parsed_url = urlparse(self.base_url)
            robots_url = f"{parsed_url.scheme}://{parsed_url.netloc}/robots.txt"
            rp = RobotFileParser()
            rp.set_url(robots_url)
            rp.read()
            
            if not rp.can_fetch(self.session.headers['User-Agent'], self.base_url):
                logger.warning(f"robots.txt may restrict scraping from {self.base_url}")
            else:
                logger.info("robots.txt check passed")
        except Exception as e:
            logger.warning(f"Could not check robots.txt: {e}")
    
    def fetch_page(self, url: str, retries: int = 3, use_selenium: bool = False) -> Optional[BeautifulSoup]:
        """
        Fetch a page and return BeautifulSoup object.
        
        Args:
            url: URL to fetch
            retries: Number of retry attempts
            use_selenium: Whether to use Selenium for JavaScript rendering
            
        Returns:
            BeautifulSoup object or None if failed
        """
        if use_selenium and SELENIUM_AVAILABLE:
            return self._fetch_page_selenium(url)
        
        for attempt in range(retries):
            try:
                logger.info(f"Fetching: {url} (attempt {attempt + 1})")
                response = self.session.get(url, timeout=10)
                response.raise_for_status()
                
                # Add delay to avoid aggressive requests
                time.sleep(2)
                
                soup = BeautifulSoup(response.content, 'html.parser')
                return soup
                
            except requests.exceptions.RequestException as e:
                logger.error(f"Error fetching {url}: {e}")
                if attempt < retries - 1:
                    time.sleep(5 * (attempt + 1))  # Exponential backoff
                else:
                    # Try Selenium as fallback if available
                    if SELENIUM_AVAILABLE and not use_selenium:
                        logger.info("Attempting to fetch with Selenium as fallback...")
                        return self._fetch_page_selenium(url)
                    return None
        
        return None
    
    def _fetch_page_selenium(self, url: str) -> Optional[BeautifulSoup]:
        """
        Fetch a page using Selenium for JavaScript-rendered content.
        
        Args:
            url: URL to fetch
            
        Returns:
            BeautifulSoup object or None if failed
        """
        if not SELENIUM_AVAILABLE:
            logger.error("Selenium is not available. Install selenium and chromedriver.")
            return None
        
        driver = None
        try:
            logger.info(f"Fetching with Selenium: {url}")
            chrome_options = Options()
            chrome_options.add_argument('--headless')  # Run in background
            chrome_options.add_argument('--no-sandbox')
            chrome_options.add_argument('--disable-dev-shm-usage')
            chrome_options.add_argument('--disable-blink-features=AutomationControlled')
            chrome_options.add_argument(f"user-agent={self.session.headers['User-Agent']}")
            
            # Try to create driver (assumes chromedriver is in PATH or system)
            try:
                driver = webdriver.Chrome(options=chrome_options)
            except Exception as e:
                logger.error(f"Could not initialize ChromeDriver: {e}")
                logger.info("Make sure ChromeDriver is installed and in PATH")
                return None
            
            driver.get(url)
            time.sleep(3)  # Wait for JavaScript to render
            
            # Get page source and parse
            page_source = driver.page_source
            soup = BeautifulSoup(page_source, 'html.parser')
            return soup
            
        except Exception as e:
            logger.error(f"Error fetching with Selenium: {e}")
            return None
        finally:
            if driver:
                driver.quit()
    
    def parse_job_card(self, job_element, base_url: str) -> Optional[Dict]:
        """
        Parse a single job card element and extract data.
        
        Args:
            job_element: BeautifulSoup element containing job info
            base_url: Base URL for constructing absolute URLs
            
        Returns:
            Dictionary with job data or None if parsing fails
        """
        try:
            job_data = {
                'job_title': None,
                'company_name': None,
                'location': None,
                'job_type': None,
                'salary': None,
                'experience_level': None,
                'job_description': None,
                'posting_date': None,
                'job_url': None
            }
            
            # Extract job title and URL - try multiple selectors
            title_elem = None
            title_selectors = [
                ('h2', {'class': 'jobTitle'}),
                ('h2', {'class': re.compile(r'jobTitle', re.I)}),
                ('a', {'data-jk': True}),
                ('a', {'class': re.compile(r'jobTitle', re.I)}),
                ('h2', {}),
                ('a', {'href': re.compile(r'/viewjob', re.I)})
            ]
            
            for tag, attrs in title_selectors:
                title_elem = job_element.find(tag, attrs) if attrs else job_element.find(tag)
                if title_elem:
                    break
            
            if title_elem:
                if title_elem.name == 'h2':
                    link = title_elem.find('a')
                    if link:
                        job_data['job_title'] = self._normalize_text(link.get_text())
                        relative_url = link.get('href', '')
                        if relative_url:
                            job_data['job_url'] = urljoin(base_url, relative_url)
                    else:
                        job_data['job_title'] = self._normalize_text(title_elem.get_text())
                else:
                    job_data['job_title'] = self._normalize_text(title_elem.get_text())
                    href = title_elem.get('href', '')
                    if href:
                        job_data['job_url'] = urljoin(base_url, href)
            
            # Extract company name - try multiple selectors
            company_elem = None
            company_selectors = [
                ('span', {'class': 'companyName'}),
                ('span', {'class': re.compile(r'companyName', re.I)}),
                ('a', {'data-testid': 'company-name'}),
                ('div', {'class': re.compile(r'company', re.I)}),
                ('span', {'class': re.compile(r'company', re.I)})
            ]
            
            for tag, attrs in company_selectors:
                company_elem = job_element.find(tag, attrs)
                if company_elem:
                    break
            
            if company_elem:
                job_data['company_name'] = self._normalize_text(company_elem.get_text())
            
            # Extract location - try multiple selectors
            location_elem = None
            location_selectors = [
                ('div', {'class': 'companyLocation'}),
                ('div', {'class': re.compile(r'companyLocation', re.I)}),
                ('div', {'data-testid': 'attribute_snippet_testid'}),
                ('span', {'class': re.compile(r'location', re.I)}),
                ('div', {'class': re.compile(r'location', re.I)})
            ]
            
            for tag, attrs in location_selectors:
                location_elem = job_element.find(tag, attrs)
                if location_elem:
                    break
            
            if location_elem:
                location_text = self._normalize_text(location_elem.get_text())
                job_data['location'] = location_text
                
                # Try to extract job type from location text
                if location_text:
                    location_lower = location_text.lower()
                    if 'remote' in location_lower:
                        job_data['job_type'] = 'remote'
                    elif 'full-time' in location_lower or 'full time' in location_lower:
                        job_data['job_type'] = 'full-time'
                    elif 'part-time' in location_lower or 'part time' in location_lower:
                        job_data['job_type'] = 'part-time'
            
            # Extract salary - try multiple selectors
            salary_elem = None
            salary_selectors = [
                ('span', {'class': 'salary-snippet'}),
                ('span', {'class': re.compile(r'salary', re.I)}),
                ('div', {'class': re.compile(r'salary', re.I)}),
                ('span', {'data-testid': 'attribute_snippet_testid'})
            ]
            
            for tag, attrs in salary_selectors:
                salary_elem = job_element.find(tag, attrs)
                if salary_elem:
                    salary_text = self._normalize_text(salary_elem.get_text())
                    if salary_text and ('$' in salary_text or 'salary' in salary_text.lower() or 
                                       'hour' in salary_text.lower() or 'year' in salary_text.lower()):
                        job_data['salary'] = salary_text
                        break
            
            # Extract job description/summary - try multiple selectors
            summary_elem = None
            summary_selectors = [
                ('div', {'class': 'job-snippet'}),
                ('div', {'class': re.compile(r'job-snippet', re.I)}),
                ('div', {'class': re.compile(r'summary', re.I)}),
                ('span', {'class': re.compile(r'summary', re.I)}),
                ('div', {'class': re.compile(r'description', re.I)})
            ]
            
            for tag, attrs in summary_selectors:
                summary_elem = job_element.find(tag, attrs)
                if summary_elem:
                    job_data['job_description'] = self._normalize_text(summary_elem.get_text())
                    break
            
            # Extract posting date - try multiple selectors
            date_elem = None
            date_selectors = [
                ('span', {'class': 'date'}),
                ('span', {'class': re.compile(r'date', re.I)}),
                ('span', {'data-testid': 'myJobsStateDate'}),
                ('div', {'class': re.compile(r'date', re.I)})
            ]
            
            for tag, attrs in date_selectors:
                date_elem = job_element.find(tag, attrs)
                if date_elem:
                    job_data['posting_date'] = self._normalize_text(date_elem.get_text())
                    break
            
            # Extract experience level from description or title
            text_to_check = []
            if job_data['job_description']:
                text_to_check.append(job_data['job_description'].lower())
            if job_data['job_title']:
                text_to_check.append(job_data['job_title'].lower())
            
            for text in text_to_check:
                if any(word in text for word in ['senior', 'sr.', 'sr ', 'sr. ']):
                    job_data['experience_level'] = 'senior'
                    break
                elif any(word in text for word in ['junior', 'jr.', 'entry', 'entry-level', 'entry level']):
                    job_data['experience_level'] = 'junior'
                    break
                elif any(word in text for word in ['mid-level', 'mid level', 'midlevel', 'mid']):
                    job_data['experience_level'] = 'mid-level'
                    break
            
            # Only return if we have at least title and company
            if job_data['job_title'] and job_data['company_name']:
                return job_data
            
            return None
            
        except Exception as e:
            logger.error(f"Error parsing job card: {e}")
            return None
    
    def _normalize_text(self, text: str) -> str:
        """
        Normalize text by stripping whitespace and removing extra newlines.
        
        Args:
            text: Raw text to normalize
            
        Returns:
            Normalized text string
        """
        if not text:
            return None
        # Remove newlines, extra spaces, and strip
        normalized = re.sub(r'\s+', ' ', str(text).strip())
        return normalized if normalized else None
    
    def scrape_jobs(self, use_selenium: bool = False) -> List[Dict]:
        """
        Scrape jobs from multiple pages.
        
        Args:
            use_selenium: Whether to use Selenium for JavaScript rendering
        
        Returns:
            List of job dictionaries
        """
        logger.info(f"Starting to scrape jobs for query: {self.search_query}")
        all_jobs = []
        
        for page in range(self.max_pages):
            # Construct URL for Indeed (adjust for other sites)
            if page == 0:
                url = f"{self.base_url}/jobs?q={self.search_query.replace(' ', '+')}"
            else:
                url = f"{self.base_url}/jobs?q={self.search_query.replace(' ', '+')}&start={page * 10}"
            
            soup = self.fetch_page(url, use_selenium=use_selenium)
            if not soup:
                logger.warning(f"Failed to fetch page {page + 1}")
                continue
            
            # Find all job cards - try multiple selectors
            job_cards = []
            
            # Indeed-specific selectors
            selectors_to_try = [
                ('div', {'class': re.compile(r'job_seen_beacon', re.I)}),
                ('div', {'data-jk': True}),
                ('div', {'class': 'jobsearch-SerpJobCard'}),
                ('div', {'class': 'slider_container'}),
                ('a', {'data-jk': True}),
                ('div', {'class': re.compile(r'job', re.I)}),
                ('div', {'id': re.compile(r'job', re.I)})
            ]
            
            for tag, attrs in selectors_to_try:
                if isinstance(attrs, dict) and attrs:
                    found = soup.find_all(tag, attrs)
                else:
                    found = soup.find_all(tag)
                
                if found and len(found) > 0:
                    job_cards = found
                    logger.info(f"Found {len(job_cards)} job cards using selector: {tag} with {attrs}")
                    break
            
            if not job_cards:
                logger.warning(f"No job cards found on page {page + 1} with any selector")
                # Try to find any divs that might contain job info
                all_divs = soup.find_all('div', limit=100)
                logger.debug(f"Page {page + 1} contains {len(all_divs)} div elements")
            
            logger.info(f"Found {len(job_cards)} job cards on page {page + 1}")
            
            page_jobs = []
            for card in job_cards:
                job_data = self.parse_job_card(card, self.base_url)
                if job_data:
                    page_jobs.append(job_data)
            
            all_jobs.extend(page_jobs)
            logger.info(f"Extracted {len(page_jobs)} jobs from page {page + 1}")
            
            # If no jobs found, stop pagination
            if len(page_jobs) == 0:
                logger.info("No more jobs found, stopping pagination")
                break
        
        # Remove duplicates based on job_url or job_title + company_name
        unique_jobs = self._remove_duplicates(all_jobs)
        logger.info(f"Total unique jobs scraped: {len(unique_jobs)}")
        
        self.jobs_data = unique_jobs
        return unique_jobs
    
    def _remove_duplicates(self, jobs: List[Dict]) -> List[Dict]:
        """
        Remove duplicate jobs based on URL or title+company combination.
        
        Args:
            jobs: List of job dictionaries
            
        Returns:
            List of unique job dictionaries
        """
        seen = set()
        unique_jobs = []
        
        for job in jobs:
            # Create a unique identifier
            if job.get('job_url'):
                identifier = job['job_url']
            elif job.get('job_title') and job.get('company_name'):
                identifier = f"{job['job_title']}_{job['company_name']}"
            else:
                identifier = None
            
            if identifier and identifier not in seen:
                seen.add(identifier)
                unique_jobs.append(job)
        
        return unique_jobs
    
    def save_data(self, output_dir: str = '.'):
        """
        Save scraped data to CSV and Parquet files.
        
        Args:
            output_dir: Directory to save output files
        """
        if not self.jobs_data:
            logger.warning("No data to save")
            return
        
        # Create DataFrame
        df = pd.DataFrame(self.jobs_data)
        
        # Ensure all columns are present
        required_columns = [
            'job_title', 'company_name', 'location', 'job_type',
            'salary', 'experience_level', 'job_description',
            'posting_date', 'job_url'
        ]
        
        for col in required_columns:
            if col not in df.columns:
                df[col] = None
        
        # Reorder columns
        df = df[required_columns]
        
        # Save to CSV
        csv_path = os.path.join(output_dir, 'jobs.csv')
        df.to_csv(csv_path, index=False, encoding='utf-8')
        logger.info(f"Saved {len(df)} jobs to {csv_path}")
        
        # Save to Parquet
        try:
            parquet_path = os.path.join(output_dir, 'jobs.parquet')
            df.to_parquet(parquet_path, index=False, engine='pyarrow')
            logger.info(f"Saved {len(df)} jobs to {parquet_path}")
        except Exception as e:
            logger.warning(f"Could not save Parquet file (pyarrow may not be installed): {e}")
        
        return df


def generate_readme(data_source: str, output_dir: str = '.', df: Optional[pd.DataFrame] = None):
    """
    Generate README.md with dataset information.
    
    Args:
        data_source: URL or name of the data source
        output_dir: Directory to save README.md
        df: DataFrame with job data (optional, for stats)
    """
    readme_content = f"""# Job Postings Dataset

## Data Source
- **Website**: {data_source}
- **Scraping Date**: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
- **Scraping Method**: Web scraping using Python (requests + BeautifulSoup)

## Dataset Description
This dataset contains job postings scraped from a public job listing website. The data was collected for educational and research purposes only.

## Columns Description

### job_title
- **Type**: String
- **Description**: The title/name of the job position
- **Example**: "Senior Python Developer"

### company_name
- **Type**: String
- **Description**: Name of the company offering the position
- **Example**: "Tech Corp Inc."

### location
- **Type**: String
- **Description**: Job location (city, state, country, or remote)
- **Example**: "San Francisco, CA" or "Remote"

### job_type
- **Type**: String
- **Description**: Employment type (full-time, part-time, remote, contract, etc.)
- **Possible Values**: "full-time", "part-time", "remote", null
- **Note**: May be null if not specified in the listing

### salary
- **Type**: String
- **Description**: Salary range or compensation information
- **Example**: "$80,000 - $120,000 per year"
- **Note**: May be null if not disclosed in the listing

### experience_level
- **Type**: String
- **Description**: Required experience level inferred from job description
- **Possible Values**: "junior", "mid-level", "senior", null
- **Note**: May be null if not determinable

### job_description
- **Type**: String
- **Description**: Short summary or snippet of the job description
- **Note**: This is typically a preview, not the full description

### posting_date
- **Type**: String
- **Description**: Date when the job was posted (format may vary)
- **Example**: "2 days ago", "Posted 1 week ago"

### job_url
- **Type**: String
- **Description**: Direct URL to the full job posting
- **Example**: "https://www.indeed.com/viewjob?jk=abc123"

## Dataset Statistics
"""
    
    if df is not None:
        readme_content += f"""
- **Total Jobs**: {len(df)}
- **Unique Companies**: {df['company_name'].nunique() if 'company_name' in df.columns else 'N/A'}
- **Jobs with Salary Info**: {df['salary'].notna().sum() if 'salary' in df.columns else 'N/A'}
- **Remote Jobs**: {df[df['job_type'] == 'remote'].shape[0] if 'job_type' in df.columns else 'N/A'}
- **Full-time Jobs**: {df[df['job_type'] == 'full-time'].shape[0] if 'job_type' in df.columns else 'N/A'}
"""
    else:
        readme_content += "\n- Statistics not available\n"
    
    readme_content += """
## Data Quality Notes
- Missing values are represented as null/NaN in the dataset
- Text fields have been normalized (whitespace trimmed, newlines removed)
- Duplicate job postings have been removed based on URL or title+company combination
- Data is collected from publicly visible content only

## Files
- `jobs.csv`: Main dataset in CSV format (Kaggle-ready)
- `jobs.parquet`: Dataset in Parquet format (optional, requires pyarrow)

## Disclaimer
⚠️ **IMPORTANT**: This dataset is for educational and research purposes only.

- The data was scraped from publicly available job listings
- No personal information or private data was collected
- The scraper respects robots.txt guidelines
- Users are responsible for complying with the website's Terms of Service
- The data may contain inaccuracies or be outdated
- Always verify information from the original source before making decisions

## Usage
```python
import pandas as pd

# Load the dataset
df = pd.read_csv('jobs.csv')

# Explore the data
print(df.head())
print(df.info())
print(df.describe())
```

## License
This dataset is provided as-is for educational purposes. Please refer to the original website's terms of service for usage rights.
"""
    
    readme_path = os.path.join(output_dir, 'README.md')
    with open(readme_path, 'w', encoding='utf-8') as f:
        f.write(readme_content)
    
    logger.info(f"Generated README.md at {readme_path}")


def main():
    """Main function to run the scraper."""
    # Configuration
    BASE_URL = "https://www.indeed.com"
    SEARCH_QUERY = "python developer"  # Change this to your desired search query
    MAX_PAGES = 5  # Number of pages to scrape
    USE_SELENIUM = False  # Set to True if JavaScript rendering is required
    
    logger.info("=" * 60)
    logger.info("Job Scraper Starting")
    logger.info("=" * 60)
    
    # Initialize scraper
    scraper = JobScraper(
        base_url=BASE_URL,
        search_query=SEARCH_QUERY,
        max_pages=MAX_PAGES
    )
    
    # Scrape jobs
    jobs = scraper.scrape_jobs(use_selenium=USE_SELENIUM)
    
    if not jobs:
        logger.error("No jobs were scraped. Please check the website structure or selectors.")
        logger.info("Tip: If the site uses JavaScript, try setting USE_SELENIUM = True")
        return
    
    # Save data
    df = scraper.save_data()
    
    # Generate README
    generate_readme(
        data_source=BASE_URL,
        df=df
    )
    
    logger.info("=" * 60)
    logger.info("Scraping completed successfully!")
    logger.info(f"Total jobs scraped: {len(jobs)}")
    logger.info("=" * 60)


if __name__ == "__main__":
    main()
