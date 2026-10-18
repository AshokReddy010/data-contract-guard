from datetime import datetime, timezone

import pandas as pd

from contractguard import parse_contract, validate
from tests.conftest import AS_OF, mini


def failing(report):
    return {(r.target, r.check) for r in report.results if r.status != "pass"}


def test_clean_example_passes(clean_df, orders_contract):
    r = validate(clean_df, orders_contract, as_of=AS_OF)
    assert r.ok and not r.warnings, failing(r)
    assert r.rows == 500


def test_every_planted_problem_is_caught(broken_df, orders_contract):
    r = validate(broken_df, orders_contract, as_of=AS_OF)
    assert failing(r) == {
        ("dataset", "primary_key"),
        ("order_id", "unique"),
        ("order_id", "pattern"),
        ("customer_id", "not_null"),
        ("quantity", "type"),
        ("quantity", "range"),
        ("status", "allowed_values"),
        ("ships_on_or_after_order", "rule"),
        ("discount", "range"),
        ("email", "pattern"),
        ("order_date", "type"),
    }
    assert [w.target for w in r.warnings] == ["email"]  # severity warn does not fail the run
    assert len(r.errors) == 10 and not r.ok


def test_examples_point_at_the_bad_values(broken_df, orders_contract):
    r = validate(broken_df, orders_contract, as_of=AS_OF)
    by = {(x.target, x.check): x for x in r.results}
    assert by[("status", "allowed_values")].examples == ["lost_in_space"]
    assert by[("quantity", "type")].examples == ["two"]
    assert by[("customer_id", "not_null")].examples == ["row 22"]
    assert by[("ships_on_or_after_order", "rule")].examples[0]["ship_date"] == "2026-08-01"


def run(contract, df, **kw):
    return validate(df, parse_contract(contract), as_of=kw.get("as_of", AS_OF))


def test_types():
    df = pd.DataFrame(
        {
            "i": ["1", "2.5", "x"],
            "f": ["1", "2.5", "x"],
            "b": ["true", "no", "maybe"],
            "d": ["2026-01-01", "2026-01-01T10:00:00", "soon"],
            "t": ["2026-01-01T10:00", "2026-01-02", "?"],
        }
    )
    r = run(
        mini(
            columns=[
                {"name": n, "type": t}
                for n, t in [("i", "integer"), ("f", "float"), ("b", "boolean"), ("d", "date"), ("t", "timestamp")]
            ]
        ),
        df,
    )
    counts = {x.target: x.failing_rows for x in r.results if x.check == "type"}
    assert counts == {"i": 2, "f": 1, "b": 1, "d": 2, "t": 1}


def test_blank_strings_count_as_missing():
    df = pd.DataFrame({"id": ["1", "  ", None]})
    r = run(mini(), df)
    nn = next(x for x in r.results if x.check == "not_null")
    assert nn.failing_rows == 2
    assert next(x for x in r.results if x.check == "type").passed  # blanks are not type errors


def test_required_and_extra_columns():
    df = pd.DataFrame({"other": [1]})
    r = run(mini(dataset_checks={"allow_extra_columns": False}), df)
    assert failing(r) == {("dataset", "required_columns"), ("dataset", "no_extra_columns")}


def test_optional_column_may_be_missing():
    df = pd.DataFrame({"id": [1]})
    r = run(mini(columns=[{"name": "id", "type": "integer"}, {"name": "note", "required": False}]), df)
    assert r.ok


def test_row_count_bounds():
    df = pd.DataFrame({"id": range(5)})
    assert not run(mini(dataset_checks={"row_count": {"min": 10}}), df).ok
    assert not run(mini(dataset_checks={"row_count": {"max": 2}}), df).ok
    assert run(mini(dataset_checks={"row_count": {"min": 1, "max": 5}}), df).ok


def test_freshness():
    df = pd.DataFrame({"id": [1, 2], "at": ["2026-10-10", "2026-10-16"]})
    c = mini(
        columns=[{"name": "id", "type": "integer"}, {"name": "at", "type": "date"}],
        dataset_checks={"freshness": {"column": "at", "max_age_days": 3}},
    )
    assert run(c, df).ok
    stale = run(c, df, as_of=datetime(2026, 10, 25, tzinfo=timezone.utc))
    assert failing(stale) == {("at", "freshness")}
    assert "9.0 days old" in next(x for x in stale.results if x.check == "freshness").message


def test_composite_primary_key():
    df = pd.DataFrame({"a": [1, 1, 2, None], "b": ["x", "y", "x", "z"]})
    c = mini(columns=[{"name": "a", "type": "integer"}, {"name": "b"}], dataset_checks={"primary_key": ["a", "b"]})
    assert run(c, df).results[1].failing_rows == 1  # only the blank key part
    df.loc[1, "b"] = "x"
    pk = next(x for x in run(c, df).results if x.check == "primary_key")
    assert pk.failing_rows == 3


def test_date_range_and_length():
    df = pd.DataFrame({"d": ["2019-05-01", "2024-01-01"], "s": ["ab", "abcdef"]})
    c = mini(columns=[{"name": "d", "type": "date", "min": "2020-01-01"}, {"name": "s", "max_length": 4}])
    assert failing(run(c, df)) == {("d", "range"), ("s", "length")}


def test_rule_that_cannot_run_fails_loudly():
    r = run(mini(rules=[{"name": "bad", "expr": "nope > 1"}]), pd.DataFrame({"id": [1]}))
    assert not r.ok and "could not evaluate" in r.errors[0].message


def test_rule_skips_blank_and_unreadable_values():
    df = pd.DataFrame({"id": range(11), "a": ["5"] * 9 + ["x", ""], "b": ["1"] * 9 + ["9", "9"]})
    c = mini(
        columns=[{"name": "id", "type": "integer"}, {"name": "a"}, {"name": "b"}],
        rules=[{"name": "r", "expr": "a > b", "severity": "warn"}],
    )
    r = run(c, df)
    assert r.ok and not r.warnings


def test_parquet_and_jsonl(tmp_path, clean_df, orders_contract):
    from contractguard.io import read_data

    clean_df.to_parquet(tmp_path / "o.parquet")
    clean_df.to_json(tmp_path / "o.jsonl", orient="records", lines=True)
    for f in ("o.parquet", "o.jsonl"):
        assert validate(read_data(tmp_path / f), orders_contract, as_of=AS_OF).ok, f
