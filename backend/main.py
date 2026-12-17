import os
import secrets

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import APIKeyHeader
from pydantic import BaseModel

from backend import store
from backend.setup_db import reset_database

api_key_header = APIKeyHeader(name="X-API-Key")


def check_key(key: str = Security(api_key_header)):
    if not secrets.compare_digest(key.encode(), os.environ["STORE_API_KEY"].encode()):
        raise HTTPException(status_code=401, detail="Wrong API key")


app = FastAPI(title="Store API", dependencies=[Depends(check_key)])


class ReturnRequest(BaseModel):
    order_id: int
    reason: str


class EscalationRequest(BaseModel):
    reason: str
    phone: str | None = None


@app.get("/orders/{order_id}")
def read_order(order_id: int):
    order = store.get_order(order_id)
    if order is None:
        raise HTTPException(404, f"No order found with id {order_id}")
    return order


@app.get("/returns")
def read_returns():
    return store.list_returns()


@app.post("/returns", status_code=201)
def create_return(request: ReturnRequest):
    order = read_order(request.order_id)
    if order["return_check"] != "allowed":
        raise HTTPException(409, order["return_check"])
    if not store.add_return(request.order_id, request.reason):
        raise HTTPException(409, "A return already exists for this order.")
    return {
        "success": f"Return created for order {request.order_id}. No email is sent. There are no further instructions."
    }


@app.get("/escalations")
def read_escalations():
    return store.list_escalations()


@app.post("/escalations", status_code=201)
def create_escalation(request: EscalationRequest):
    escalation_id = store.add_escalation(request.reason, request.phone)
    return {
        "success": "A human agent will contact the customer.",
        "escalation_id": escalation_id,
    }


@app.post("/reset")
def reset():
    reset_database()
    return {"success": "Demo data reset."}


class PhoneRequest(BaseModel):
    phone: str


@app.patch("/escalations/{escalation_id}")
def update_phone(escalation_id: int, request: PhoneRequest):
    store.set_phone(escalation_id, request.phone)
    return {"success": "Phone saved."}
