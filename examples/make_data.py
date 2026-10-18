"""Generate the example orders data: a clean file and one with planted contract violations (seeded, reproducible)."""

import random
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

OUT = Path(__file__).parent / "data"


def clean(n: int = 500, seed: int = 7) -> pd.DataFrame:
    rng = random.Random(seed)
    start = date(2026, 9, 1)
    rows = []
    for i in range(n):
        od = start + timedelta(days=rng.randint(0, 45))
        rows.append(
            {
                "order_id": f"ORD-{100000 + i:06d}",
                "customer_id": f"C{rng.randint(1, 120):04d}",
                "order_date": od.isoformat(),
                "ship_date": (od + timedelta(days=rng.randint(0, 6))).isoformat(),
                "status": rng.choice(["placed", "shipped", "delivered", "delivered", "delivered", "returned"]),
                "country": rng.choice(["US", "US", "US", "CA", "GB", "IN", "DE"]),
                "quantity": rng.randint(1, 8),
                "unit_price": round(rng.uniform(3, 250), 2),
                "discount": round(rng.choice([0, 0, 0, 0.05, 0.1, 0.2]), 2),
                "email": f"user{rng.randint(1, 999)}@example.com",
            }
        )
    return pd.DataFrame(rows)


def broken(df: pd.DataFrame) -> pd.DataFrame:
    """Plant one of each kind of problem a contract should catch; the README lists them."""
    b = df.astype(object).copy()
    b.loc[3, "order_id"] = b.loc[2, "order_id"]  # 1 duplicate key
    b.loc[10, "order_id"] = "ORD-12A"  # 2 bad id format
    b.loc[20, "customer_id"] = None  # 3 blank required value
    b.loc[30, "quantity"] = "two"  # 4 not an integer
    b.loc[31, "quantity"] = -1  # 5 negative quantity
    b.loc[40, "status"] = "lost_in_space"  # 6 unknown status
    b.loc[50, "ship_date"] = "2026-08-01"  # 7 ships before it was ordered
    b.loc[60, "discount"] = 0.9  # 8 discount above 50%
    b.loc[70, "email"] = "not-an-email"  # 9 bad email (warn only)
    b.loc[80, "order_date"] = "2026-13-45"  # 10 impossible date
    return b


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    c = clean()
    c.to_csv(OUT / "orders_clean.csv", index=False)
    broken(c).to_csv(OUT / "orders_broken.csv", index=False)
    c.head(200).to_json(OUT / "orders_sample.jsonl", orient="records", lines=True)
    print("wrote", sorted(p.name for p in OUT.iterdir()))
