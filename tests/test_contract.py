import pytest

from contractguard import ContractError, parse_contract
from contractguard.contract import contract_to_dict
from tests.conftest import mini


def test_example_contract_loads(orders_contract):
    c = orders_contract
    assert c.dataset == "orders" and c.version == "1.2.0"
    assert c.primary_key == ("order_id",)
    assert c.column("email").severity == "warn"
    assert not c.allow_extra_columns


def test_round_trip(orders_contract):
    again = parse_contract(contract_to_dict(orders_contract))
    assert again == orders_contract


@pytest.mark.parametrize(
    "raw, fragment",
    [
        ([1, 2], "must be a YAML mapping"),
        ({"version": "1.0.0", "columns": [{"name": "a"}]}, "'dataset'"),
        (mini(version="v1"), "semantic versioning"),
        (mini(columns=[]), "non-empty list"),
        (mini(columns=[{"name": "a", "type": "money"}]), "unknown type 'money'"),
        (mini(columns=[{"name": "a", "type": "integer", "min": 5, "max": 1}]), "min (5) is above max (1)"),
        (mini(columns=[{"name": "a", "type": "string", "min": 1}]), "min/max make no sense"),
        (mini(columns=[{"name": "a", "pattern": "("}]), "not a valid regular expression"),
        (mini(columns=[{"name": "a", "colour": "red"}]), "unknown key 'colour'"),
        (mini(columns=[{"name": "a"}, {"name": "a"}]), "defined twice"),
        (mini(columns=[{"name": "a", "severity": "fatal"}]), "severity"),
        (mini(columns=[{"name": "a", "max_length": -1}]), "whole number"),
        (mini(columns=[{"name": "a", "allowed": "x"}]), "must be a list"),
        (mini(dataset_checks={"primary_key": ["zzz"]}), "not a column"),
        (mini(dataset_checks={"freshness": {"column": "id"}}), "max_age_days"),
        (mini(dataset_checks={"row_count": {"min": 9, "max": 1}}), "row_count: min is above max"),
        (mini(dataset_checks={"nope": 1}), "unknown key 'nope'"),
        (mini(rules=[{"name": "r"}]), "needs 'name' and 'expr'"),
        (mini(extra=1), "unknown top-level key 'extra'"),
    ],
)
def test_contract_mistakes_are_reported(raw, fragment):
    with pytest.raises(ContractError) as e:
        parse_contract(raw)
    assert any(fragment in p for p in e.value.problems), e.value.problems


def test_all_problems_reported_together():
    with pytest.raises(ContractError) as e:
        parse_contract(mini(version="x", columns=[{"name": "a", "type": "money", "colour": 1}]))
    assert len(e.value.problems) == 3
