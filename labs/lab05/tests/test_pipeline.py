import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from labs.lab05 import analysis, main
from labs.lab05.parsing import RAW_COLUMNS, PageStructureError, parse_page

DATA_DIR = Path(__file__).resolve().parents[1] / "data" / "variant_09"


def card(record_id="T-1", date="2026-10-19", group="group-1", x="1", y="2"):
    parts = [f'<article class="measurement" data-id="{record_id}">']
    if date is not None:
        parts.append(f'<time datetime="{date}">Date</time>')
    for name, value in (("group", group), ("x", x), ("y", y)):
        if value is not None:
            parts.append(f'<span class="{name}"> {value} </span>')
    return "".join(parts) + "</article>"


def page(*cards: str) -> str:
    return (
        '<html><body><aside><span class="y">999999</span></aside>'
        f'<main id="measurements">{"".join(cards)}</main></body></html>'
    )


def raw_table(*rows: dict) -> pd.DataFrame:
    records = []
    for index, row in enumerate(rows, start=1):
        base = {
            "source_file": "page_1.html",
            "card_index": index,
            "record_id": f"T-{index}",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "1",
            "y": "1",
        }
        records.append(base | row)
    return pd.DataFrame(records, columns=list(RAW_COLUMNS))


def test_card_inside_container_is_parsed_and_aside_is_skipped():
    records = parse_page(page(card(x="0", y="26,25")), "page_1.html")
    assert records == [
        {
            "source_file": "page_1.html",
            "card_index": 1,
            "record_id": "T-1",
            "observed_at": "2026-10-19",
            "group": "group-1",
            "x": "0",
            "y": "26,25",
        }
    ]


def test_missing_elements_become_empty_strings():
    records = parse_page(page(card(date=None, y=None)), "page_2.html")
    assert records[0]["observed_at"] == ""
    assert records[0]["y"] == ""


@pytest.mark.parametrize(
    "html",
    [
        "<html><body><article class='measurement'></article></body></html>",
        '<main id="measurements"><p>empty</p></main>',
        '<main id="other">' + card() + "</main>",
    ],
    ids=["no-container", "no-cards", "wrong-id"],
)
def test_bad_structure_raises(html):
    with pytest.raises(PageStructureError):
        parse_page(html, "page_1.html")


def test_decimal_comma_and_allowed_missing_y():
    result = analysis.clean_data(
        raw_table({"y": "12,5"}, {"y": "—"}, {"y": ""}, {"y": " 0 "})
    )
    assert result.rejected.empty
    assert result.clean["y"].iloc[0] == pytest.approx(12.5)
    assert result.clean["y"].isna().tolist() == [False, True, True, False]
    assert result.clean["y"].iloc[3] == 0.0


@pytest.mark.parametrize(
    ("row", "reason"),
    [
        ({"y": "abc"}, "y не є числом"),
        ({"y": "nan"}, "y не є числом"),
        ({"y": "inf"}, "y нескінченний"),
        ({"y": "-0,75"}, "y від'ємний"),
        ({"x": ""}, "x не є числом"),
        ({"x": "-1"}, "x від'ємний"),
        ({"record_id": "  "}, "порожній record_id"),
        ({"observed_at": "2026-02-30"}, "observed_at"),
        ({"observed_at": "2026-1-05"}, "observed_at"),
        ({"observed_at": ""}, "observed_at"),
        ({"group": "group-5"}, "невідома група"),
    ],
)
def test_bad_rows_are_rejected_with_reason(row, reason):
    result = analysis.clean_data(raw_table({}, row))
    assert len(result.clean) == 1
    assert len(result.rejected) == 1
    assert reason in result.rejected["reason"].iloc[0]


def test_first_valid_duplicate_is_kept():
    raw = raw_table(
        {"record_id": "D-1", "y": "5"},
        {"record_id": "D-1", "y": "abc"},
        {"record_id": "D-1", "y": "7", "source_file": "page_2.html"},
        {"record_id": "D-2"},
    )
    result = analysis.clean_data(raw)
    assert result.duplicate_count == 1
    assert len(result.rejected) == 1
    assert result.clean["record_id"].tolist() == ["D-1", "D-2"]
    assert result.clean["y"].iloc[0] == 5.0
    assert result.quality(len(raw)) == {
        "raw_count": 4,
        "rejected_count": 1,
        "duplicate_count": 1,
        "clean_count": 2,
        "missing_y_count": 0,
    }


def test_control_example_from_section_6_2():
    raw = raw_table(
        {"x": "1", "y": "10"}, {"x": "2", "y": ""}, {"x": "3", "y": "30"}
    )
    result = analysis.clean_data(raw)
    groups = analysis.group_summary(result.clean, threshold=30)
    assert groups.to_dict("records") == [
        {
            "group": "group-1",
            "rows": 3,
            "known_y": 2,
            "missing_y": 1,
            "mean_y": 20.0,
            "median_y": 20.0,
            "above_count": 1,
        }
    ]
    summary = analysis.build_summary(
        1,
        30,
        result.quality(len(raw)),
        analysis.numpy_summary(result.clean),
        analysis.correlations(result.clean),
    )
    assert summary == {
        "variant": 1,
        "threshold": 30,
        "quality": {
            "raw_count": 3,
            "rejected_count": 0,
            "duplicate_count": 0,
            "clean_count": 3,
            "missing_y_count": 1,
        },
        "numpy_summary": {"mean_y": 20.0, "std_y": 10.0},
        "correlation": {
            "overall": {"pairs": 2, "r": None, "status": "insufficient_data"},
            "by_group": {
                "group-1": {
                    "pairs": 2,
                    "r": None,
                    "status": "insufficient_data",
                }
            },
        },
    }


def test_opposite_pairs_give_minus_one():
    result = analysis.correlation(
        pd.Series([1.0, 2.0, 3.0]), pd.Series([3.0, 2.0, 1.0])
    )
    assert result["status"] == "ok"
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(-1.0)


def test_pairs_are_taken_from_the_same_rows():
    x = pd.Series([1.0, 2.0, None, 4.0, 5.0])
    y = pd.Series([1.0, None, 3.0, 4.0, 5.0])
    result = analysis.correlation(x, y)
    assert result["pairs"] == 3
    assert result["r"] == pytest.approx(1.0)


def test_constant_column_gives_constant_input():
    result = analysis.correlation(
        pd.Series([100.0, 100.0, 100.0]), pd.Series([1.0, 5.0, 9.0])
    )
    assert result == {"pairs": 3, "r": None, "status": "constant_input"}


def test_threshold_is_inclusive():
    clean = pd.DataFrame(
        {
            "group": ["group-4"] * 3,
            "x": [1.0, 2.0, 3.0],
            "y": [14.99, 15.0, 15.01],
        }
    )
    groups = analysis.group_summary(clean, threshold=15)
    assert groups["above_count"].tolist() == [2]


def test_group_without_known_y():
    clean = pd.DataFrame(
        {
            "group": ["group-2", "group-2"],
            "x": [1.0, 2.0],
            "y": [np.nan, np.nan],
        }
    )
    groups = analysis.group_summary(clean, threshold=15)
    row = groups.iloc[0]
    assert (row["rows"], row["known_y"], row["missing_y"]) == (2, 0, 2)
    assert pd.isna(row["mean_y"])
    assert row["above_count"] == 0
    assert analysis.numpy_summary(clean) == {"mean_y": None, "std_y": None}


def run(capsys, input_dir: Path, output_dir: Path) -> tuple[int, str, str]:
    code = main.main(
        ["--input-dir", str(input_dir), "--output-dir", str(output_dir)]
    )
    captured = capsys.readouterr()
    return code, captured.out, captured.err


def test_full_run_on_variant_9(capsys, tmp_path):
    output = tmp_path / "run"
    code, out, err = run(capsys, DATA_DIR, output)
    assert code == 0
    assert err == ""
    assert sorted(p.name for p in output.iterdir()) == sorted(
        main.OUTPUT_FILES
    )
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    assert summary["quality"] == {
        "raw_count": 40,
        "rejected_count": 4,
        "duplicate_count": 2,
        "clean_count": 34,
        "missing_y_count": 2,
    }
    assert summary["correlation"]["overall"]["pairs"] == 32
    assert summary["correlation"]["by_group"]["group-4"]["status"] == (
        "constant_input"
    )
    groups = pd.read_csv(output / "group_summary.csv")
    assert groups["rows"].tolist() == [9, 9, 8, 8]
    assert groups["known_y"].tolist() == [8, 8, 8, 8]
    rejected = pd.read_csv(output / "rejected.csv", keep_default_na=False)
    assert all(rejected["reason"] != "")
    clean = pd.read_csv(output / "clean.csv", keep_default_na=False)
    assert clean.loc[clean["record_id"] == "V09-033", "y"].item() == ""
    assert "Збережено" in out


def test_non_empty_output_dir_is_not_overwritten(capsys, tmp_path):
    output = tmp_path / "run"
    output.mkdir()
    (output / "old.txt").write_text("keep", encoding="utf-8")
    code, out, err = run(capsys, DATA_DIR, output)
    assert code == 1
    assert out == ""
    assert "не порожній" in err
    assert [p.name for p in output.iterdir()] == ["old.txt"]


def test_missing_page_exit_1(capsys, tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    shutil.copy(DATA_DIR / "page_1.html", source)
    code, _, err = run(capsys, source, tmp_path / "out")
    assert code == 1
    assert "page_2.html" in err
    assert not (tmp_path / "out").exists()


def test_bad_utf8_and_structure_exit_1(capsys, tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    (source / "page_1.html").write_bytes("<p>опади</p>".encode("cp1251"))
    (source / "page_2.html").write_text(page(card()), encoding="utf-8")
    code, _, err = run(capsys, source, tmp_path / "out")
    assert code == 1
    assert "UTF-8" in err
    (source / "page_1.html").write_text("<p>без карток</p>", encoding="utf-8")
    code, _, err = run(capsys, source, tmp_path / "out")
    assert code == 1
    assert "структура" in err


def test_no_valid_rows_exit_1(capsys, tmp_path):
    source = tmp_path / "input"
    source.mkdir()
    for name in main.PAGE_FILES:
        (source / name).write_text(page(card(y="abc")), encoding="utf-8")
    code, _, err = run(capsys, source, tmp_path / "out")
    assert code == 1
    assert "придатних" in err
    assert not (tmp_path / "out").exists()
