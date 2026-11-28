import time

import httpx


def post(url: str, *, timeout: float, **kwargs) -> httpx.Response:
    """POST with one retry after 1 s on 429/503. Raises httpx.HTTPError on transport failure."""
    for attempt in range(2):
        with httpx.Client(timeout=timeout) as client:
            resp = client.post(url, **kwargs)
        if resp.status_code not in (429, 503) or attempt == 1:
            return resp
        time.sleep(1)
