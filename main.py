"""
Thin HTTP layer over DispatchEngine. No matching/locking logic lives here —
that's all in dispatch.py. This file only translates HTTP <-> engine calls.
"""
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from dispatch import DispatchEngine

app = FastAPI(title="Rider Dispatch Engine")
engine = DispatchEngine()


class RiderIn(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class OrderIn(BaseModel):
    pickup_lat: float = Field(ge=-90, le=90)
    pickup_lon: float = Field(ge=-180, le=180)


@app.post("/riders")
def add_rider(rider: RiderIn):
    rider_id = engine.add_rider(rider.lat, rider.lon)
    return {"rider_id": rider_id}


@app.get("/riders")
def list_riders():
    return engine.list_riders()


@app.post("/orders")
def create_order(order: OrderIn):
    result = engine.create_order(order.pickup_lat, order.pickup_lon)
    if result.status == "no_riders_available":
        raise HTTPException(status_code=503, detail="no riders available")
    return result


@app.get("/orders/{order_id}")
def get_order(order_id: str):
    try:
        return engine.get_order(order_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="order not found")


@app.post("/orders/{order_id}/complete")
def complete_order(order_id: str):
    try:
        order = engine.get_order(order_id)
    except KeyError:
        raise HTTPException(status_code=404, detail="order not found")
    if order.status != "assigned":
        raise HTTPException(status_code=400, detail=f"order is '{order.status}', not 'assigned'")
    return engine.complete_order(order_id)
