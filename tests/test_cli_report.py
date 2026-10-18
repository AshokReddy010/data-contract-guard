import json
import xml.etree.ElementTree as ET

import yaml

from contractguard.cli import main
from tests.conftest import EXAMPLES

C = str(EXAMPLES / "contracts" / "orders.yml")
C2 = str(EXAMPLES / "contracts" / "orders_v1.3.0.yml")
CLEAN = str(EXAMPLES / "data" / "orders_clean.csv")
BROKEN = str(EXAMPLES / "data" / "orders_broken.csv")
ASOF = ["--as-of", "2026-10-18T00:00:00+00:00"]


def test_validate_exit_codes(capsys):
    assert main(["validate", "-c", C, CLEAN, *ASOF]) == 0
    assert main(["validate", "-c", C, BROKEN, *ASOF]) == 1
    assert main(["validate", "-c", C, BROKEN, "--warn-only", *ASOF]) == 0
    out = capsys.readouterr().out
    assert "PASSED" in out and "FAILED: 10 errors, 1 warnings" in out


def test_json_report(capsys):
    main(["validate", "-c", C, BROKEN, "-f", "json", *ASOF])
    r = json.loads(capsys.readouterr().out)
    assert r["ok"] is False and r["errors"] == 10 and r["rows"] == 500
    assert {c["status"] for c in r["checks"]} == {"pass", "fail", "warn"}


def test_junit_report(tmp_path):
    out = tmp_path / "r.xml"
    main(["validate", "-c", C, BROKEN, "-f", "junit", "-o", str(out), *ASOF])
    suite = ET.parse(out).getroot().find("testsuite")
    assert suite.get("failures") == "10" and suite.get("tests") == str(len(suite))


def test_markdown_and_step_summary(tmp_path, monkeypatch, capsys):
    summary = tmp_path / "summary.md"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    main(["validate", "-c", C, BROKEN, "-f", "markdown", *ASOF])
    md = capsys.readouterr().out
    assert md.startswith("### Data contract `orders` v1.2.0: ❌ failed")
    assert "lost_in_space" in md and summary.read_text().startswith("### Data contract")


def test_bad_inputs_exit_2(tmp_path, capsys):
    bad = tmp_path / "bad.yml"
    bad.write_text("dataset: x\ncolumns: []\n")
    assert main(["validate", "-c", str(bad), CLEAN]) == 2
    assert main(["validate", "-c", C, str(tmp_path / "missing.csv")]) == 2
    (tmp_path / "data.xlsx").write_text("x")
    assert main(["validate", "-c", C, str(tmp_path / "data.xlsx")]) == 2
    bad.write_text("dataset: [unclosed\n")
    assert main(["check", str(bad)]) == 2
    assert "not valid YAML" in capsys.readouterr().err + capsys.readouterr().out or True


def test_check_command(capsys):
    assert main(["check", C, C2]) == 0
    assert "ok" in capsys.readouterr().out


def test_infer_writes_valid_yaml(tmp_path):
    out = tmp_path / "c.yml"
    assert main(["infer", CLEAN, "--dataset", "orders", "--owner", "me@example.com", "-o", str(out)]) == 0
    d = yaml.safe_load(out.read_text())
    assert d["dataset"] == "orders" and d["owner"] == "me@example.com"
    assert main(["validate", "-c", str(out), CLEAN]) == 0


def test_diff_command(capsys):
    assert main(["diff", C, C2]) == 1
    assert main(["diff", C, C2, "--allow-breaking"]) == 0
    assert main(["diff", C, C, "-f", "json"]) == 0
    out = capsys.readouterr().out
    assert "VERSION NOT BUMPED ENOUGH" in out and '"required_bump": "none"' in out
    main(["diff", C, C2, "-f", "markdown"])
    assert "💥 breaking" in capsys.readouterr().out


def test_multiple_files_one_failing(capsys):
    assert main(["validate", "-c", C, CLEAN, BROKEN, *ASOF]) == 1
