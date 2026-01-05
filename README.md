# Job Postings Dataset

## Data Source
- **Website**: https://www.indeed.com
- **Scraping Date**: 2026-01-05 16:59:23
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

- **Total Jobs**: 32
- **Unique Companies**: 27
- **Jobs with Salary Info**: 0
- **Remote Jobs**: 7
- **Full-time Jobs**: 0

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
