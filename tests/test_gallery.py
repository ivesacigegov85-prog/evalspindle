from html.parser import HTMLParser
from urllib.parse import unquote

import pytest

from evalspindle import AgentSpec, Plan, builtin
from evalspindle.reports.export import write_reports
from marketplace.templates.gallery import gallery, main


class Links(HTMLParser):
    def __init__(self):
        super().__init__()
        self.links = []

    def handle_starttag(self, tag, attrs):
        assert tag not in {"script", "iframe"}
        if tag == "a":
            self.links.append(dict(attrs)["href"])


def test_gallery_read_only_complete_sets(engine, tmp_path, monkeypatch):
    plan = Plan(suite=builtin("extraction"), label="Base <page> & review")
    base = engine.run(plan)
    plan.agents = [AgentSpec.local("quick")]
    candidate = engine.run(plan, baseline=base)
    first, second = tmp_path / "原版 #1", tmp_path / "candidate"
    paths = write_reports(base, first) + write_reports(candidate, second)
    evidence = {p: p.read_bytes() for p in paths}
    monkeypatch.setattr(engine.__class__, "run", lambda *args: pytest.fail("Unexpected dispatch"))
    output = tmp_path / "library.html"
    args = [str(first), str(second), "-o", str(output), "--lang", "zh"]
    main(args)
    text = output.read_text(encoding="utf-8")
    assert text == gallery(output, [first, second], "zh")
    assert '<html lang="zh-CN">' in text and "门禁未通过" in text and "Gate passed" in text
    assert "Base &lt;page&gt; &amp; review" in text and "tag-scan" in text
    assert str(tmp_path) not in text and "%20%231" in text
    assert text.count("<article ") == 2
    links = Links()
    links.feed(text)
    assert len(links.links) == 12 and all(x.startswith("./") for x in links.links)
    assert {tmp_path / unquote(x) for x in links.links} == set(paths)
    with pytest.raises(SystemExit) as failure:
        main(args)
    assert failure.value.code == 1
    assert evidence == {p: p.read_bytes() for p in paths}


def test_gallery_missing_or_changed_file(tiny, engine, tmp_path, capsys):
    folder = tmp_path / "input"
    output = tmp_path / "index.html"
    write_reports(engine.run(tiny), folder)
    assert '<html lang="en">' in gallery(output, [folder])
    changed = folder / "report.html"
    changed.write_text("<script>private-example</script>", encoding="utf-8")
    with pytest.raises(ValueError, match="changed exports"):
        gallery(output, [folder])
    changed.unlink()
    with pytest.raises(SystemExit) as failure:
        main([str(folder), "-o", str(output)])
    assert failure.value.code == 1 and not output.exists()
    assert "private-example" not in capsys.readouterr().err


def test_gallery_scope_and_gate_coverage(tiny, engine, tmp_path):
    source = tmp_path / "input"
    output = tmp_path / "library.html"
    report = engine.run(tiny)
    write_reports(report, source)
    with pytest.raises(ValueError, match="Duplicate"):
        gallery(output, [source, source])
    with pytest.raises(ValueError, match="below"):
        gallery(source / "index.html", [tmp_path])
    with pytest.raises(ValueError, match="HTML destination"):
        gallery(output.with_suffix(".txt"), [source])
    report.gates.clear()
    write_reports(report, source)
    with pytest.raises(ValueError, match="per-agent gates"):
        gallery(output, [source])
