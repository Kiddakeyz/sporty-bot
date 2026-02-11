import requests
from config import FOOTBALL_API_KEY, FOOTBALL_API_URL

headers = {
    "x-apisports-key": FOOTBALL_API_KEY
}

def get_today_matches():
    url = f"{FOOTBALL_API_URL}/fixtures?date=today"
    response = requests.get(url, headers=headers)

    if response.status_code != 200:
        return []

    data = response.json()
    return data.get("response", [])