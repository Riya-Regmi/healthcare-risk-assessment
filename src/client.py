import time

import httpx

from src import config

SERVER_ERRORS = {500, 502, 503, 504}


class ApiError(Exception):
    pass


def extract_patients(body):
    if isinstance(body, list):
        return body
    if isinstance(body, dict):
        for key in ("data", "patients", "results"):
            if isinstance(body.get(key), list):
                return body[key]
    return None


def extract_has_next(body):
    if not isinstance(body, dict):
        return None
    pagination = body.get("pagination")
    if not isinstance(pagination, dict):
        return None
    if isinstance(pagination.get("hasNext"), bool):
        return pagination["hasNext"]
    page = pagination.get("page")
    total_pages = pagination.get("totalPages")
    if isinstance(page, int) and isinstance(total_pages, int):
        return page < total_pages
    return None


def extract_total(body):
    if not isinstance(body, dict):
        return None
    pagination = body.get("pagination")
    if not isinstance(pagination, dict):
        return None
    total = pagination.get("total")
    if isinstance(total, int) and not isinstance(total, bool):
        return total
    return None


def extract_total(body):
    if not isinstance(body, dict):
        return None
    pagination = body.get("pagination")
    if not isinstance(pagination, dict):
        return None
    total = pagination.get("total")
    if isinstance(total, int) and not isinstance(total, bool):
        return total
    return None


def retry_after_seconds(response):
    if response is None:
        return 0.0
    value = response.headers.get("Retry-After")
    if value is None:
        try:
            body = response.json()
        except ValueError:
            body = None
        if isinstance(body, dict):
            value = body.get("retry_after")
    try:
        return min(float(value), 60.0)
    except (TypeError, ValueError):
        return 0.0


class PatientApiClient:
    def __init__(self, api_key, base_url=config.BASE_URL, http=None,
                 sleep=time.sleep, max_retries=config.MAX_RETRIES):
        self.base_url = base_url
        self.headers = {"x-api-key": api_key}
        self.http = http or httpx.Client(timeout=config.TIMEOUT_SECONDS)
        self.sleep = sleep
        self.max_retries = max_retries
        self.reported_total = None

    def _request(self, method, path, safe_to_retry=True, **kwargs):
        url = self.base_url + path
        problem = "unknown error"

        for attempt in range(1, self.max_retries + 1):
            response = None
            try:
                response = self.http.request(method, url, headers=self.headers, **kwargs)
            except httpx.TransportError as error:
                if not safe_to_retry:
                    raise ApiError(f"network error on {method} {path}: {error}") from error
                problem = f"network error ({type(error).__name__})"
            else:
                status = response.status_code
                if status == 429 or (safe_to_retry and status in SERVER_ERRORS):
                    problem = f"HTTP {status}"
                elif response.is_error:
                    raise ApiError(f"{method} {path} returned {status}: {response.text[:200]}")
                else:
                    try:
                        return response.json()
                    except ValueError:
                        if not safe_to_retry:
                            raise ApiError(f"{method} {path} returned non-JSON: {response.text[:200]}")
                        problem = "response was not JSON"

            if attempt < self.max_retries:
                backoff = min(2 ** (attempt - 1), 30)
                wait = max(backoff, retry_after_seconds(response))
                print(f"  {method} {path} failed ({problem}), retry {attempt} in {wait:.1f}s")
                self.sleep(wait)

        raise ApiError(f"{method} {path} still failing after {self.max_retries} tries ({problem})")

    def get_page(self, page, limit=config.PAGE_SIZE):
        for _ in range(self.max_retries):
            body = self._request("GET", "/patients", params={"page": page, "limit": limit})
            patients = extract_patients(body)
            if patients is not None:
                total = extract_total(body)
                if total is not None:
                    self.reported_total = max(total, self.reported_total or 0)
                return patients, extract_has_next(body)
            print(f"  page {page}: unexpected response shape, retrying")
            self.sleep(1.0)
        raise ApiError(f"page {page}: could not find patients in the response")

    def iter_pages(self, limit=config.PAGE_SIZE, max_pages=config.MAX_PAGES):
        for page in range(1, max_pages + 1):
            patients, has_next = self.get_page(page, limit)
            yield page, patients
            if has_next is False:
                return
            if has_next is None and len(patients) < limit:
                return
            self.sleep(config.PAGE_DELAY_SECONDS)
        raise ApiError(f"stopped after {max_pages} pages, API never said it was done")

    def submit(self, payload):
        return self._request("POST", "/submit-assessment", json=payload, safe_to_retry=False)