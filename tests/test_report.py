"""The PDF report prints stored results only."""
import json
import re

from nine_euro import ROOT, report

TEXT = (report.OUT / "report.typ").read_text(encoding="utf-8")


def test_stored_numbers_are_current():
    stored = json.loads((report.OUT / "numbers.json").read_text(encoding="utf-8"))
    assert stored == json.loads(json.dumps(report.numbers()))


def test_no_estimate_is_typed_into_the_text():
    body = TEXT[TEXT.index("*Summary.*"):TEXT.index("#heading(numbering: none)[References]")]
    body = re.sub(r"https?://[^\"]*|PM2\.5|CC BY 4\.0", "", body)
    assert re.findall(r"\d+\.\d+", body) == []


def test_every_number_in_the_text_exists():
    numbers = report.numbers()
    used = set(re.findall(r"#?\bn\.([a-z_0-9]+(?:\.[a-z_0-9]+)?)", TEXT))
    assert len(used) > 40
    for name in used:
        value = numbers
        for part in name.split("."):
            value = value[part]


def test_references_are_cited():
    body, references = TEXT.split("#heading(numbering: none)[References]")
    entries = re.findall(r"^([A-Z][\w\-ü]+), .*?\((\d{4})\)", references, flags=re.M)
    assert len(entries) == 10
    for name, year in entries:
        assert re.search(rf"{name}[^.;]*{year}|{name}[^.;]*\({year}", body.replace("et al.", "et al")), (name, year)


def test_readme_numbers_match_the_results():
    text = (ROOT / "README.md").read_text(encoding="utf-8")
    n = report.numbers()
    rebuilt = next(r for r in n["choices"] if "rebuilt" in r[0])[1]
    for value in [rebuilt.replace("(", "(SE "), n["headline"]["index"], n["headline"]["se"], n["robustness"]["no2_negative"],
                  str(n["robustness"]["models"]), str(n["replication"]["regressions"])]:
        assert value in text, value


def test_links_in_the_notes_resolve():
    for page in [ROOT / "README.md", *(ROOT / "docs").glob("*.md")]:
        for target in re.findall(r"\]\((?!https?:|#)([^)#]+)", page.read_text(encoding="utf-8")):
            assert (page.parent / target).exists(), (page.name, target)
