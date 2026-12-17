from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from tools import create_return, escalate_to_human, get_order_status, save_phone

app = FastAPI(title="Store API")


class ReturnRequest(BaseModel):
    order_id: int
    reason: str


class EscalationRequest(BaseModel):
    reason: str
    phone: str | None = None


@app.get("/orders/{order_id}")
def read_order(order_id: int):
    order = get_order_status(order_id)
    if "error" in order:
        raise HTTPException(status_code=404, detail=order["error"])
    return order


@app.post("/returns", status_code=201)
def add_return(request: ReturnRequest):
    read_order(request.order_id)  # gives 404 if the order does not exist
    result = create_return(request.order_id, request.reason)
    if "error" in result:
        raise HTTPException(status_code=409, detail=result["error"])
    return result


@app.post("/escalations", status_code=201)
def add_escalation(request: EscalationRequest):
    result = escalate_to_human(request.reason)
    if request.phone:
        save_phone(result["escalation_id"], request.phone)
    return result
