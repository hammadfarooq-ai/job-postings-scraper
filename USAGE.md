# Job Scraper Usage Guide

## Quick Start

1. **Install dependencies:**
```bash
pip install -r requirements.txt
```

2. **Run the scraper:**
```bash
python job_scraper.py
```

## Configuration

Edit the `main()` function in `job_scraper.py` to customize:

- `BASE_URL`: Target job board URL (default: Indeed.com)
- `SEARCH_QUERY`: Job search query (default: "python developer")
- `MAX_PAGES`: Number of pages to scrape (default: 5)
- `USE_SELENIUM`: Enable Selenium for JavaScript rendering (default: False)

## Output Files

- `jobs.csv`: Main dataset in CSV format
- `jobs.parquet`: Dataset in Parquet format (optional)
- `README.md`: Auto-generated dataset documentation
- `scraper.log`: Scraping logs

## Using Selenium

If the target website requires JavaScript rendering:

1. Install ChromeDriver:
   - Download from: https://chromedriver.chromium.org/
   - Add to system PATH, or
   - Use `webdriver-manager`: `pip install webdriver-manager`

2. Set `USE_SELENIUM = True` in the `main()` function

## Customizing for Different Job Boards

To adapt the scraper for a different job board:

1. Update the URL construction in `scrape_jobs()`
2. Adjust CSS selectors in `parse_job_card()` to match the target site's HTML structure
3. Test with a small number of pages first

## Notes

- The scraper respects robots.txt
- Includes delays between requests to avoid aggressive scraping
- Handles missing values gracefully
- Removes duplicate job postings automatically
- All text is normalized (whitespace trimmed)
