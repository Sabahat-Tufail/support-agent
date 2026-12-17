"""Check the store API. Start the API first, then run: python -m evals.test_api"""

import os

import httpx
from dotenv import load_dotenv

load_dotenv(override=True)
URL = os.getenv("STORE_API_URL", "http://127.0.0.1:8000")
api = httpx.Client(
    base_url=URL, headers={"X-API-Key": os.environ["STORE_API_KEY"]}, timeout=30
)


def check(name, response, *expected):
    result = "PASS" if response.status_code in expected else "FAIL"
    print(result, "|", name, "|", response.status_code, response.text[:150])


shoes = {"order_id": 1001, "reason": "too small"}

check("no key", httpx.get(f"{URL}/orders/1002", timeout=30), 401, 403)
check(
    "wrong key",
    httpx.get(f"{URL}/orders/1002", headers={"X-API-Key": "x"}, timeout=30),
    401,
)
check("reset", api.post("/reset"), 200)
check("order 1002", api.get("/orders/1002"), 200)
check("order 9999", api.get("/orders/9999"), 404)
check("return 1001", api.post("/returns", json=shoes), 201)
check("return 1001 again", api.post("/returns", json=shoes), 409)
check(
    "return 1002, shipped", api.post("/returns", json={**shoes, "order_id": 1002}), 409
)
check(
    "return 1003, too late", api.post("/returns", json={**shoes, "order_id": 1003}), 409
)
check(
    "return 1005, above 200",
    api.post("/returns", json={**shoes, "order_id": 1005}),
    409,
)
check("return 9999", api.post("/returns", json={**shoes, "order_id": 9999}), 404)
check(
    "escalate",
    api.post("/escalations", json={"reason": "angry", "phone": "0300-1234567"}),
    201,
)
check("list escalations", api.get("/escalations"), 200)
check("list returns", api.get("/returns"), 200)
check("reset again", api.post("/reset"), 200)
