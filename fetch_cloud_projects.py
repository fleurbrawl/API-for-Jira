import csv
import requests
import os
import sys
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
sys.stdout = Logger("get_projects_log.txt")
# ----------------------

load_dotenv()

# Configuration
DOMAIN = os.getenv('DOMAIN')
EMAIL = os.getenv('EMAIL')
API_TOKEN = os.getenv('API_KEY')
OUTPUT_FILE = "cloud_projects.csv"

if not all([DOMAIN, EMAIL, API_TOKEN]):
    print("Error: Missing required environment variables. Check your .env file.")
    sys.exit(1)

print(f"Running against {DOMAIN} with user {EMAIL}")

auth = HTTPBasicAuth(EMAIL, API_TOKEN)
headers = {"Accept": "application/json"}


def get_all_projects():
    all_projects = []
    start_at = 0
    max_results = 50  # Atlassian's max per page for this endpoint

    try:
        while True:
            url = f"https://{DOMAIN}/rest/api/3/project/search"
            params = {
                "startAt": start_at,
                "maxResults": max_results,
                "expand": "lead"  # Include project lead details
            }

            response = requests.get(url, auth=auth, headers=headers, params=params)

            if response.status_code == 401:
                print("Auth Error: Please check your EMAIL and API_KEY in .env")
                sys.stdout.close()
                sys.exit(1)
            elif response.status_code != 200:
                print(f"Failed to retrieve projects: {response.status_code} - {response.text}")
                sys.stdout.close()
                sys.exit(1)

            page = response.json()
            values = page.get("values", [])

            if not values:
                break  # No more projects to retrieve

            all_projects.extend(values)
            print(f"Retrieved {len(all_projects)} projects so far...")

            # This endpoint is paginated and tells us when we're on the last page
            if page.get("isLast", True):
                break

            start_at += len(values)

        print(f"Total projects retrieved: {len(all_projects)}")
        return all_projects

    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return []


def write_to_csv(projects):
    if not projects:
        print("No projects to write.")
        return

    try:
        with open(OUTPUT_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(
                f,
                fieldnames=[
                    "id", "key", "name", "projectTypeKey",
                    "style", "isPrivate", "leadAccountId", "leadDisplayName"
                ]
            )
            writer.writeheader()
            for project in projects:
                lead = project.get("lead") or {}
                writer.writerow({
                    "id": project.get("id", ""),
                    "key": project.get("key", ""),
                    "name": project.get("name", ""),
                    "projectTypeKey": project.get("projectTypeKey", ""),
                    "style": project.get("style", ""),
                    "isPrivate": project.get("isPrivate", ""),
                    "leadAccountId": lead.get("accountId", ""),
                    "leadDisplayName": lead.get("displayName", "")
                })
        print(f"Project list written to {OUTPUT_FILE}")

    except Exception as e:
        print(f"Failed to write CSV: {e}")


if __name__ == "__main__":
    projects = get_all_projects()
    write_to_csv(projects)
    sys.stdout.close()
