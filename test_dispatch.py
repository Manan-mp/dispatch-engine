"""
Proves the core interview-worthy claim: under many concurrent order
requests, no rider is ever double-assigned, and total assignments
never exceed the number of available riders.
Run: python3 test_dispatch.py
"""
import threading
from dispatch import DispatchEngine, haversine_km


def test_nearest_rider_chosen():
    e = DispatchEngine()
    near = e.add_rider(28.45, 77.02)
    far = e.add_rider(29.00, 78.00)
    order = e.create_order(28.451, 77.021)
    assert order.assigned_rider == near, "should pick the nearer rider"
    print("PASS: nearest rider chosen")


def test_no_double_assignment_under_concurrency():
    e = DispatchEngine()
    n_riders = 20
    for _ in range(n_riders):
        e.add_rider(28.45, 77.02)

    n_orders = 200
    results = []
    lock = threading.Lock()

    def place_order():
        o = e.create_order(28.45, 77.02)
        with lock:
            results.append(o)

    threads = [threading.Thread(target=place_order) for _ in range(n_orders)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assigned = [o for o in results if o.status == "assigned"]
    unassigned = [o for o in results if o.status == "no_riders_available"]
    rider_ids = [o.assigned_rider for o in assigned]

    assert len(assigned) == n_riders, f"expected {n_riders} assigned, got {len(assigned)}"
    assert len(unassigned) == n_orders - n_riders
    assert len(rider_ids) == len(set(rider_ids)), "a rider was double-assigned!"
    print(f"PASS: {n_riders} riders, {n_orders} concurrent orders, "
          f"no double-assignment, {len(unassigned)} correctly rejected")


def test_haversine_sanity():
    # Delhi to Gurugram roughly ~30km
    d = haversine_km(28.6139, 77.2090, 28.4595, 77.0266)
    assert 20 < d < 30, f"distance out of expected range: {d}"
    print(f"PASS: haversine distance sanity check ({d:.1f} km)")


if __name__ == "__main__":
    test_nearest_rider_chosen()
    test_no_double_assignment_under_concurrency()
    test_haversine_sanity()
    print("\nAll tests passed.")
