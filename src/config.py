import os

from dotenv import load_dotenv

load_dotenv()  # reads the .env file

BASE_URL = os.getenv("API_BASE_URL", "https://assessment.ksensetech.com/api").rstrip("/")

PAGE_SIZE = 20        
MAX_PAGES = 50        
MAX_RETRIES = 8   
TIMEOUT_SECONDS = 15  
PAGE_DELAY_SECONDS = 1.5


def get_api_key():
    key = os.getenv("API_KEY")
    if not key:
        raise RuntimeError("API_KEY is not set. Add it to your .env file.")
    return key