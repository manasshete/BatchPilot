from ortools.sat.python import cp_model

from backend.workspaces import PlanningConfig

OPEN, CLOSE = 13 * 60, 21 * 60
OVENS = ("Oven 1", "Oven 2")
RECIPES = {
    "Gingerbread boxes": (15, 35, 20),
    "Chocolate cupcakes": (10, 30, 25),
    "Christmas fruit cake": (20, 50, 30),
}
BATCH_CAPACITY = {
    "Gingerbread boxes": 36,
    "Chocolate cupcakes": 24,
    "Christmas fruit cake": 2,
}
DEFAULT = PlanningConfig(OPEN, CLOSE, OVENS, RECIPES, BATCH_CAPACITY)


def configuration(state):
    setup = state.get("workspace")
    if not setup:
        return DEFAULT
    jobs = setup["jobs"]
    return PlanningConfig(
        setup["opens"], setup["closes"], tuple(setup["resources"]),
        {job["name"]: (0, job["minutes"], 0) for job in jobs},
        {job["name"]: job["capacity"] for job in jobs},
    )


SEED = [
    ("Meera", 0, 24, 14, 35), ("Arjun", 1, 18, 14, 45),
    ("Sana", 2, 2, 15, 10), ("Kabir", 0, 36, 15, 30),
    ("Ananya", 1, 24, 15, 35), ("Riya", 2, 1, 16, 0),
    ("Dev", 0, 24, 16, 15), ("Ishaan", 1, 12, 16, 30),
    ("Naina", 2, 2, 17, 5), ("Amit", 0, 12, 17, 30),
    ("Priya", 1, 24, 18, 0), ("Zoya", 2, 2, 18, 30),
]


def seed_orders():
    return [
        dict(id=f"BP-{101 + index}", customer=customer, product=tuple(RECIPES)[recipe],
             quantity=quantity, pickup=hours * 60 + minutes)
        for index, (customer, recipe, quantity, hours, minutes) in enumerate(SEED)
    ]


def batches(order, config=DEFAULT):
    capacity = config.capacities[order["product"]]
    quantity = order["quantity"]
    if quantity <= capacity:
        return [order]
    return [
        {**order, "id": f"{order['id']}.{index + 1}", "orderId": order["id"],
         "quantity": min(capacity, quantity - offset)}
        for index, offset in enumerate(range(0, quantity, capacity))
    ]


def fit_order(order, plan, outages, config=DEFAULT):
    """Fill the earliest free oven slots without moving any existing batch."""
    required = batches(order, config)
    prep, bake, finish = config.recipes[order["product"]]
    slots = []
    for oven in config.resources:
        cursor = max(config.opens + prep, outages.get(oven, config.opens))
        busy = sorted((row["start"], row["end"]) for row in plan if row["oven"] == oven)
        for start, end in [*busy, (config.closes - finish, config.closes)]:
            while cursor + bake <= min(start, config.closes - finish):
                slots.append((cursor, oven))
                cursor += bake
            cursor = max(cursor, end)
    if len(slots) < len(required):
        return []
    return [
        {**batch, "oven": oven, "start": start, "end": start + bake,
         "ready": start + bake + finish, "lateBy": max(0, start + bake + finish - order["pickup"])}
        for batch, (start, oven) in zip(required, sorted(slots))
    ]


def solve(orders, outages, previous=None, config=DEFAULT):
    model = cp_model.CpModel()
    intervals = {oven: [] for oven in config.resources}
    for oven, unavailable_until in outages.items():
        intervals[oven].append(
            model.new_fixed_size_interval_var(config.opens, unavailable_until - config.opens, f"{oven} outage")
        )
    existing = {row["id"]: row for row in previous or []}
    assignments, changes = [], []
    delays = {order["id"]: [] for order in orders}
    for order in (batch for order in orders for batch in batches(order, config)):
        key = order["id"]
        prep, bake, finish = config.recipes[order["product"]]
        start = model.new_int_var(config.opens + prep, config.closes - bake - finish, f"{key} start")
        selected = {}
        for oven in config.resources:
            use = model.new_bool_var(f"{key} {oven}")
            intervals[oven].append(
                model.new_optional_fixed_size_interval_var(start, bake, use, f"{key} baking")
            )
            selected[oven] = use
        model.add_exactly_one(selected.values())
        delay = model.new_int_var(0, config.closes - config.opens, f"{key} delay")
        model.add_max_equality(delay, [0, start + bake + finish - order["pickup"]])
        delays[order.get("orderId", key)].append(delay)
        if key in existing:
            original = existing[key]
            moved = model.new_bool_var(f"{key} time moved")
            model.add(start == original["start"]).only_enforce_if(moved.negated())
            model.add(start != original["start"]).only_enforce_if(moved)
            changes.extend([moved, 1 - selected[original["oven"]]])
        assignments.append((order, start, selected, delay, bake, finish))
    for oven_intervals in intervals.values():
        model.add_no_overlap(oven_intervals)
    late_flags, late_minutes = [], []
    for order_id, batch_delays in delays.items():
        delay = model.new_int_var(0, config.closes - config.opens, f"{order_id} order delay")
        model.add_max_equality(delay, batch_delays)
        late = model.new_bool_var(f"{order_id} order late")
        model.add(delay >= 1).only_enforce_if(late)
        model.add(delay == 0).only_enforce_if(late.negated())
        late_flags.append(late)
        late_minutes.append(delay)
    change_weight = len(changes) + 1
    late_weight = (len(orders) * (config.closes - config.opens) + 1) * change_weight
    model.minimize(sum(late_flags) * late_weight + sum(late_minutes) * change_weight + sum(changes))
    solver = cp_model.CpSolver()
    solver.parameters.max_time_in_seconds = 3
    solver.parameters.num_search_workers = 1
    status = solver.solve(model)
    if status not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        return None, solver.status_name(status)
    rows = []
    for order, start, choices, delay, bake, finish in assignments:
        begins = solver.value(start)
        rows.append({
            **order, "oven": next(oven for oven, use in choices.items() if solver.value(use)),
            "start": begins, "end": begins + bake, "ready": begins + bake + finish,
            "lateBy": solver.value(delay),
        })
    return sorted(rows, key=lambda row: row["start"]), solver.status_name(status)


def conflicts(plan, outages, config=DEFAULT):
    return sorted({
        row.get("orderId", row["id"]) for row in plan
        if row["start"] < outages.get(row["oven"], config.opens)
    })


def compare(plan, proposal, outages, config=DEFAULT):
    baseline = set(conflicts(plan, outages, config))
    baseline.update(row.get("orderId", row["id"]) for row in plan if row["lateBy"])
    old_slots = {row["id"]: (row["oven"], row["start"]) for row in plan}
    revised_delays = {}
    for row in proposal:
        order_id = row.get("orderId", row["id"])
        revised_delays[order_id] = max(revised_delays.get(order_id, 0), row["lateBy"])
    return {
        "atRisk": len(baseline),
        "late": sum(delay > 0 for delay in revised_delays.values()),
        "lateMinutes": sum(revised_delays.values()),
        "moved": sum(old_slots.get(row["id"]) != (row["oven"], row["start"]) for row in proposal),
    }
