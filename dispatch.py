"""
Rider Dispatch Engine
---------------------
Nearest-available-rider assignment for a food-delivery style platform
(the kind of matching problem behind Zomato/Eternal-style dispatch).

Design notes (say these out loud in an interview):
- Haversine distance for real lat/lon matching (not Euclidean).
- Per-rider threading.Lock to make assignment atomic -> prevents two
  concurrent orders from grabbing the same rider (race condition).
  In production this lock would be a Redis SETNX / distributed lock
  (you already used Redis for rate limiting in your API Security Gateway,
  so you can honestly say "here I simulated with in-process locks; in
  prod I'd use the same Redis primitives for cross-instance locking").
- In-memory store here == Postgres/Supabase table in production.
"""

from __future__ import annotations
import math
import threading
import time
import uuid
from dataclasses import dataclass, field
from typing import Optional


def haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


@dataclass
class Rider:
    id: str
    lat: float
    lon: float
    available: bool = True
    lock: threading.Lock = field(default_factory=threading.Lock)


@dataclass
class Order:
    id: str
    pickup_lat: float
    pickup_lon: float
    assigned_rider: Optional[str] = None
    status: str = "pending"  # pending -> assigned -> completed


class DispatchEngine:
    def __init__(self):
        self._riders: dict[str, Rider] = {}
        self._orders: dict[str, Order] = {}
        self._registry_lock = threading.Lock()  # protects the riders dict itself

    # ---- rider management ----
    def add_rider(self, lat: float, lon: float) -> str:
        rid = str(uuid.uuid4())[:8]
        with self._registry_lock:
            self._riders[rid] = Rider(id=rid, lat=lat, lon=lon)
        return rid

    def list_riders(self) -> list[dict]:
        with self._registry_lock:
            return [
                {"id": r.id, "lat": r.lat, "lon": r.lon, "available": r.available}
                for r in self._riders.values()
            ]

    # ---- order assignment (the core algorithm) ----
    def create_order(self, pickup_lat: float, pickup_lon: float) -> Order:
        oid = str(uuid.uuid4())[:8]
        order = Order(id=oid, pickup_lat=pickup_lat, pickup_lon=pickup_lon)
        self._orders[oid] = order

        # snapshot available riders, sorted nearest-first
        with self._registry_lock:
            candidates = sorted(
                (r for r in self._riders.values() if r.available),
                key=lambda r: haversine_km(pickup_lat, pickup_lon, r.lat, r.lon),
            )

        for rider in candidates:
            # try to atomically claim this specific rider
            acquired = rider.lock.acquire(timeout=0.5)
            if not acquired:
                continue
            try:
                if rider.available:  # re-check after acquiring lock
                    rider.available = False
                    order.assigned_rider = rider.id
                    order.status = "assigned"
                    return order
            finally:
                rider.lock.release()
            # someone else grabbed it between the sort and the lock -> try next

        order.status = "no_riders_available"
        return order

    def complete_order(self, order_id: str) -> Order:
        order = self._orders[order_id]
        rider = self._riders[order.assigned_rider]
        with rider.lock:
            rider.available = True
        order.status = "completed"
        return order

    def get_order(self, order_id: str) -> Order:
        return self._orders[order_id]


if __name__ == "__main__":
    # quick manual smoke test
    engine = DispatchEngine()
    r1 = engine.add_rider(28.45, 77.02)   # Gurugram-ish coords
    r2 = engine.add_rider(28.50, 77.10)
    o = engine.create_order(28.46, 77.03)
    print("Assigned:", o.assigned_rider, "expected nearest:", r1)
    print(engine.list_riders())
