import csv
import requests
import os
import sys
import time
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

# --- LOGGING SETUP ---
class Logger:
    def __init__(self, filename):
        self.terminal = sys.stdout
        self.log = open(filename, "a", encoding="utf-8")

    def write(self, message):
        self.terminal.write(message)
        self.log.write(message)

    def flush(self):
        self.terminal.flush()
        self.log.flush()

    def close(self):
        self.log.flush()
        self.log.close()

# Redirects all print statements to both terminal and file
sys.stdout = Logger("get_project_issue_stats_log.txt")
# ----------------------

load_dotenv()

# Configuration
DOMAIN = os.getenv('DOMAIN')
EMAIL = os.getenv('EMAIL')
API_TOKEN = os.getenv('API_KEY')
INPUT_FILE = "cloud_projects.csv"            # produced by fetch_cloud_projects.py
OUTPUT_FILE = "cloud_project_issue_stats.csv"
MAX_RETRIES = 5

if not all([DOMAIN, EMAIL, API_TOKEN]):
    print("Error: Missing required environment variables. Check your .env file.")
    sys.exit(1)

print(f"Running against {DOMAIN} with user {EMAIL}")

auth = HTTPBasicAuth(EMAIL, API_TOKEN)
headers = {"Accept": "application/json", "Content-Type": "application/json"}
session = requests.Session()


def request_with_retry(method, url, **kwargs):
    """Make a request, backing off if Jira rate limits us (HTTP 429)."""
    for attempt in range(1, MAX_RETRIES + 1):
        response = session.request(method, url, auth=auth, headers=headers, **kwargs)

        if response.status_code == 401:
            print("Auth Error: Please check your EMAIL and API_KEY in .env")
            sys.stdout.close()
            sys.exit(1)

        if response.status_code == 429:
            wait = int(response.headers.get("Retry-After", 5))
            print(f"  Rate limited, waiting {wait}s (attempt {attempt}/{MAX_RETRIES})...")
            time.sleep(wait)
            continue

        return response

    return response


def read_projects():
    try:
        with open(INPUT_FILE, mode='r', newline='', encoding='utf-8') as f:
            return list(csv.DictReader(f))
    except FileNotFoundError:
        print(f"Error: {INPUT_FILE} not found. Run fetch_cloud_projects.py first.")
        sys.stdout.close()
        sys.exit(1)


def get_issue_count(project_key):
    """Total issues in the project (uses Jira's approximate-count endpoint)."""
    url = f"https://{DOMAIN}/rest/api/3/search/approximate-count"
    payload = {"jql": f'project = "{project_key}"'}

    response = request_with_retry("POST", url, json=payload)
    if response.status_code != 200:
        raise RuntimeError(f"count failed: {response.status_code} - {response.text}")

    return response.json().get("count", 0)


def get_last_updated(project_key):
    """Most recent 'updated' timestamp of any issue in the project, or '' if none."""
    url = f"https://{DOMAIN}/rest/api/3/search/jql"
    params = {
        "jql": f'project = "{project_key}" ORDER BY updated DESC',
        "maxResults": 1,
        "fields": "updated"
    }

    response = request_with_retry("GET", url, params=params)
    if response.status_code != 200:
        raise RuntimeError(f"last updated failed: {response.status_code} - {response.text}")

    issues = response.json().get("issues", [])
    if not issues:
        return ""

    return issues[0].get("fields", {}).get("updated", "")


def collect_stats(projects):
    results = []
    total = len(projects)

    for i, project in enumerate(projects, start=1):
        key = project.get("key", "")
        name = project.get("name", "")
        print(f"[{i}/{total}] {key} - {name}")

        row = {"key": key, "name": name, "issueCount": "", "lastUpdated": "", "error": ""}

        try:
            row["issueCount"] = get_issue_count(key)
            # Skip the second call for empty projects
            if row["issueCount"] != 0:
                row["lastUpdated"] = get_last_updated(key)
            print(f"  {row['issueCount']} issues, last updated: {row['lastUpdated'] or 'n/a'}")
        except Exception as e:
            row["error"] = str(e)
            print(f"  Error: {e}")

        results.append(row)

    return results


def write_to_csv(results):
    if not results:
        print("No results to write.")
        return

    try:
        with open(OUTPUT_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f, fieldnames=["key", "name", "issueCount", "lastUpdated", "error"]
            )
            writer.writeheader()
            writer.writerows(results)
        print(f"Project issue stats written to {OUTPUT_FILE}")

    except Exception as e:
        print(f"Failed to write CSV: {e}")


if __name__ == "__main__":
    projects = read_projects()
    print(f"Loaded {len(projects)} projects from {INPUT_FILE}")
    results = collect_stats(projects)
    write_to_csv(results)
    sys.stdout.close()
