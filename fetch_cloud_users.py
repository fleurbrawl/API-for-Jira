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
sys.stdout = Logger("get_users_log.txt")
# ----------------------

load_dotenv()

# Configuration
DOMAIN = os.getenv('DOMAIN')
EMAIL = os.getenv('EMAIL')
API_TOKEN = os.getenv('API_KEY')
OUTPUT_FILE = "cloud_users.csv"

if not all([DOMAIN, EMAIL, API_TOKEN]):
    print("Error: Missing required environment variables. Check your .env file.")
    sys.exit(1)

print(f"Running against {DOMAIN} with user {EMAIL}")

auth = HTTPBasicAuth(EMAIL, API_TOKEN)
headers = {"Accept": "application/json"}


def get_all_users():
    all_users = []
    start_at = 0
    max_results = 50  # Atlassian's max per page

    try:
        while True:
            url = f"https://{DOMAIN}/rest/api/3/users/search"
            params = {
                "startAt": start_at,
                "maxResults": max_results
            }

            response = requests.get(url, auth=auth, headers=headers, params=params)

            if response.status_code == 401:
                print("Auth Error: Please check your EMAIL and API_KEY in .env")
                sys.stdout.close()
                sys.exit(1)
            elif response.status_code != 200:
                print(f"Failed to retrieve users: {response.status_code} - {response.text}")
                sys.stdout.close()
                sys.exit(1)

            page = response.json()

            if not page:
                break  # No more users to retrieve

            all_users.extend(page)
            print(f"Retrieved {len(all_users)} users so far...")
            start_at += max_results

        print(f"Total users retrieved: {len(all_users)}")
        return all_users

    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return []


def write_to_csv(users):
    if not users:
        print("No users to write.")
        return

    try:
        with open(OUTPUT_FILE, mode='w', newline='', encoding='utf-8') as f:
            writer = csv.DictWriter(f, fieldnames=["accountId", "displayName", "emailAddress", "accountType"])
            writer.writeheader()
            for user in users:
                writer.writerow({
                    "accountId": user.get("accountId", ""),
                    "displayName": user.get("displayName", ""),
                    "emailAddress": user.get("emailAddress", ""),
                    "accountType": user.get("accountType", "")
                })
        print(f"User list written to {OUTPUT_FILE}")

    except Exception as e:
        print(f"Failed to write CSV: {e}")


if __name__ == "__main__":
    users = get_all_users()
    write_to_csv(users)
    sys.stdout.close()
