import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# API-Sports
FOOTBALL_API_KEY = os.getenv("FOOTBALL_API_KEY")
FOOTBALL_API_URL = "https://v3.football.api-sports.io"

# Football-Data.org
FOOTBALL_DATA_ORG_KEY = os.getenv("FOOTBALL_DATA_ORG_KEY")
FOOTBALL_DATA_ORG_URL = "https://api.football-data.org/v4"