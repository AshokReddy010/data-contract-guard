import copy

import pandas as pd
import pytest

from contractguard import diff_contracts, infer_contract, parse_contract, validate
from contractguard.contract import contract_to_dict
from contractguard.infer import infer_type
from tests.conftest import AS_OF


@pytest.mark.parametrize(
    "values, typ",
    [
        (["1", "2", "3"], "integer"),
        (["1.5", "2"], "float"),
        (["true", "false"], "boolean"),
        (["0", "1", "1"], "integer"),
        (["2026-01-01", "2026-02-03"], "date"),
        (["2026-01-01T10:00:00", "2026-01-02 11:30"], "timestamp"),
        (["a", "1"], "string"),
        ([None, ""], "string"),
    ],
)
def test_infer_type(values, typ):
    assert infer_type(pd.Series(values, dtype=object)) == typ


def test_inferred_contract_accepts_its_own_sample(clean_df):
    c = infer_contract(clean_df, dataset="orders")
    assert validate(clean_df, c, as_of=AS_OF).ok
    assert c.primary_key == ("order_id",)
    assert c.column("status").allowed == ("delivered", "placed", "returned", "shipped")
    assert c.column("order_id").pattern == r"^[A-Z]{3}\-[0-9]{6}$"
    assert parse_contract(contract_to_dict(c)) == c  # the draft is a valid contract


def test_inferred_contract_rejects_broken_data(clean_df, broken_df):
    r = validate(broken_df, infer_contract(clean_df), as_of=AS_OF)
    assert len(r.errors) >= 6


def _variant(orders_contract, **edit):
    d = contract_to_dict(orders_contract)
    d = copy.deepcopy(d)
    for k, v in edit.items():
        v(d) if callable(v) else d.__setitem__(k, v)
    return parse_contract(d)


def col(d, name):
    return next(c for c in d["columns"] if c["name"] == name)


def test_no_changes(orders_contract):
    r = diff_contracts(orders_contract, orders_contract)
    assert r.changes == [] and r.required_bump == "none" and r.version_ok


@pytest.mark.parametrize(
    "edit, msg",
    [
        (lambda d: d["columns"].pop(), "column removed"),
        (lambda d: col(d, "quantity").update(type="float"), "type changed integer -> float"),
        (lambda d: col(d, "order_id").update(nullable=True), "now nullable"),
        (lambda d: col(d, "order_id").update(unique=False), "no longer unique"),
        (lambda d: col(d, "discount").update(max=0.9), "max loosened"),
        (lambda d: col(d, "quantity").pop("min"), "min loosened"),
        (lambda d: col(d, "status")["allowed"].append("lost"), "new allowed values"),
        (lambda d: col(d, "order_id").update(pattern="^.*$"), "pattern changed"),
        (lambda d: col(d, "country").update(max_length=3), "max_length loosened"),
        (lambda d: d["rules"].clear(), "rule removed"),
        (lambda d: d["dataset_checks"].update(primary_key=["order_id", "customer_id"]), "primary key changed"),
        (lambda d: d["dataset_checks"]["freshness"].update(max_age_days=30), "freshness limit loosened"),
        (lambda d: d["columns"].append({"name": "x", "nullable": False}), "required and not nullable"),
    ],
)
def test_breaking_changes(orders_contract, edit, msg):
    new = _variant(orders_contract, _=edit)
    r = diff_contracts(orders_contract, new)
    assert any(c.kind == "breaking" and msg in c.message for c in r.changes), r.changes
    assert r.required_bump == "major" and not r.version_ok


@pytest.mark.parametrize(
    "edit, msg",
    [
        (lambda d: d["columns"].append({"name": "channel"}), "new column added"),
        (lambda d: col(d, "discount").update(max=0.3), "max tightened"),
        (lambda d: col(d, "status")["allowed"].remove("cancelled"), "allowed values narrowed"),
        (lambda d: col(d, "ship_date").update(nullable=False), "now not nullable"),
        (lambda d: d["rules"].append({"name": "r2", "expr": "quantity > 0"}), "rule added"),
    ],
)
def test_safe_changes(orders_contract, edit, msg):
    r = diff_contracts(orders_contract, _variant(orders_contract, _=edit))
    assert r.changes and all(c.kind == "non-breaking" for c in r.changes), r.changes
    assert any(msg in c.message for c in r.changes)
    assert r.required_bump == "minor" and not r.version_ok  # version was not bumped at all


def test_version_bump_rules(orders_contract):
    broke = _variant(orders_contract, _=lambda d: d["columns"].pop(), version="2.0.0")
    assert diff_contracts(orders_contract, broke).version_ok
    minor = _variant(orders_contract, _=lambda d: d["columns"].append({"name": "c"}), version="1.3.0")
    assert diff_contracts(orders_contract, minor).version_ok
