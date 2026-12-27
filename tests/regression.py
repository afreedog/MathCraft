"""Build public fixtures in a clean directory, without touching teaching PDFs."""
import argparse
from itertools import product
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
if os.getenv("LOCALAPPDATA"):
    sys.path.append(str(Path(os.environ["LOCALAPPDATA"]) / "MathHandout" /
                        ("py%d%d" % sys.version_info[:2])))
import pymupdf as pdf

EDITIONS = ("blank", "full")
DEMOS = {
    "layout": ("practice", 4), "flow": ("practice", 3),
    "teaching": ("book", 4), "solutions-end": ("book", 2),
    "solutions-section": ("handout", 3), "solutions-inline": ("practice", 2),
    "questions": ("handout", 5), "question-aliases": ("practice", 2),
    "question-forms": ("practice", 1), "question-legacy": ("practice", 1),
}
BANNED = re.compile(r"^(?:elegantbook|exam-zh(?:-.*)?)\.(?:sty|cls)$", re.I)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def variants(work):
    source = (work / "question-forms.tex").read_text(encoding="utf-8-sig")
    (work / "question-legacy.tex").write_text(
        "\\def\\UseLegacy{1}\n" + source, encoding="utf-8")


def prepare(work):
    # Copy an explicit list. Never copy output/, content/local/ or a personal master.
    files = ["mathcraft.cls", "MathCraft.tex", "sample-mistakes.tex", "MathCraft-manual.tex",
             "content/zero-product.tex", "content/zero-product-questions.tex",
             "content/mistake-questions.tex", "template/MathCraft-export.ps1",
             "template/MathCraft-check.py"]
    files.extend(("MathCraft-advanced.tex", "MathCraft-examples.tex"))
    if (ROOT / "local/logo.pdf").is_file():
        files.append("local/logo.pdf")
    files.extend(p.relative_to(ROOT) for p in (ROOT / "template").glob("MathCraft-*.sty"))
    for name in files:
        target = work / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    for name in ("choices.tex", "structure.tex", "compatibility.tex"):
        shutil.copyfile(ROOT / "tests" / name, work / name)
    for name in DEMOS:
        if name == "question-legacy":
            continue
        demo = ROOT / "examples" / (name + ".tex")
        if demo.exists():
            (work / "examples").mkdir(exist_ok=True)
            shutil.copyfile(demo, work / "examples" / demo.name)
        shutil.copyfile(demo if demo.exists() else ROOT / "tests" / demo.name, work / demo.name)
    variants(work)
    source = (work / "MathCraft.tex").read_text(encoding="utf-8-sig")
    for mode in ("handout", "practice"):
        (work / (mode + ".tex")).write_text(
            source.replace("[book,font=auto]", f"[{mode},font=auto]"), encoding="utf-8")
    (work / "portable.tex").write_text(source.replace("font=auto", "font=portable"), encoding="utf-8")


def dependencies(recorder, *, export=False):
    names = {Path(line[6:].replace("\\", "/")).name for line in
             recorder.read_text(encoding="utf-8", errors="replace").splitlines()
             if line.startswith("INPUT ")}
    old = [n for n in names if BANNED.fullmatch(n)]
    require(not old, f"{recorder}: loaded {old}")
    modules = ("base", "theme", "fonts", "structure", "theorem", "choices", "editions")
    required = {"book.cls", "mathcraft.cls"} | {f"MathCraft-{key}.sty" for key in modules}
    require(required <= names, f"{recorder}: missing {required - names}")
    require(("MathCraft-audit.sty" in names) == export, f"{recorder}: wrong audit mode")


def verify_pdf(work, rel, baseline):
    with pdf.open(work / rel) as doc:
        require(len(doc) > 0, f"{rel}: empty PDF")
        if baseline:
            with pdf.open(baseline / rel) as ref:
                require(len(doc) == len(ref), f"{rel}: page count changed")
                require(doc.get_toc() == ref.get_toc(), f"{rel}: bookmarks changed")
                for i, page in enumerate(doc):
                    image = page.get_pixmap(dpi=144)
                    other = ref[i].get_pixmap(dpi=144)
                    require(image.irect == other.irect and image.samples == other.samples,
                            f"{rel}: changed rendering at page {i + 1}")
        if rel.name in ("choices.pdf", "compatibility.pdf"):
            red = [s["text"].strip() for page in doc for block in page.get_text("dict")["blocks"]
                   for line in block.get("lines", []) for s in line["spans"]
                   if s["color"] == 0xff0000]
            answers = "".join("".join(red).split())
            expected = "A,CCACABA" if rel.parent.name == "full" else ""
            if rel.name == "compatibility.pdf":
                expected = "5b,d"
                require(len(doc) == 4 and not doc[1].get_text().strip() and not doc[1].get_drawings(),
                        "Double-sided blank page should have no header or page number")
                require("解析版" not in doc[-1].get_text() and
                        not any(d["rect"].y0 < 72 for d in doc[-1].get_drawings()),
                        "Header rule or edition still present")
            require(answers == expected, f"{rel}: unexpected choice answers {answers!r}")
        if rel.stem in ("layout", "flow"):
            # A grid has many vertical rules that do not occur in the teacher's copy.
            bars = sum(1 for pg in doc for d in pg.get_drawings()
                       if d["rect"].width < .5 and 12 < d["rect"].height < 25)
            require((bars > 40) == (rel.parent.name == "blank"),
                    f"{rel}: grid missing or leaked to the full edition")
            for pg in doc:
                colors = {s["color"] for b in pg.get_text("dict")["blocks"]
                          for l in b.get("lines", []) for s in l["spans"] if s["text"].strip()}
                require(0xc2c2c2 not in colors, f"{rel}: answer rule color leaked into text")
            if rel.stem == "layout" and rel.parent.name == "blank":
                title_page = next(i for _, title, i in doc.get_toc() if "综合应用" in title)
                page = doc[title_page - 1]
                require(page.search_for("综合应用"), f"{rel}: detached section bookmark")
                # At 7 mm spacing the 30 mm ruled part has four lines and the 50 mm
                # grid has seven complete rows. The last 80 mm part stays empty.
                y = [page.search_for(f"（{i}）")[0].y0 for i in (1, 2, 3)]
                rules = [d["rect"].y0 for d in page.get_drawings() if d["rect"].width > 400]
                lines = [r for r in rules if y[0] < r < y[1]]
                require(len(lines) == 4 and abs(lines[3]-lines[0]-21*72/25.4) < .2,
                        f"{rel}: wrong ruling interval")
                require(abs(y[1]-y[0]-(y[2]-y[1])+20*72/25.4) < 2 and
                        not any(y[2] < r < y[2] + 80*72/25.4 for r in rules),
                        f"{rel}: unexpected subquestion heights")
            if rel.stem == "flow":
                content = "".join("".join(page.get_text() for page in doc).split())
                require(len(doc) >= 2 and content.count("两个端点") == 45,
                        f"{rel}: part of a long question was lost")
        if rel.stem == "teaching" or rel.stem.startswith("solutions-"):
            text = "".join("".join(p.get_text() for p in doc).split())
            full = rel.parent.name == "full"
            names = [dest.get("nameddest", "") for _, _, _, dest in doc.get_toc(simple=False)]
            expected = {"teaching": 2, "solutions-end": 1, "solutions-section": 3,
                        "solutions-inline": 0}[rel.stem]
            require(sum(n.startswith("mcsol.batch.") for n in names) == (expected if full else 0),
                    f"{rel}: wrong solution placement")
            require(("答案速查" in text) == full, f"{rel}: wrong answer key visibility")
            if not full:
                protected = ["教师核验标记", "洛必达法则", "易错提醒", "解法一", "返回原题", "解析核验"]
                require(all(s not in text for s in protected), f"{rel}: solution in student copy")
                directory = work / "output/build" / rel.stem / "blank"
                for ext in ("aux", "out", "toc", "json", "mca"):
                    path = directory / f"document.{ext}"
                    if path.exists():
                        data = path.read_text(encoding="utf-8-sig")
                        require(not any(s in data for s in ("hidden:limit", "hidden:slope",
                                                             "教师核验标记", "洛必达法则")),
                                f"{rel}: teacher content found in {ext}")
            elif rel.stem == "teaching":
                require(text.count("解法一") == text.count("解法二") == 2,
                        "Method numbering should restart for each question")
                require("B" in text.split("答案速查")[-1], "Missing automatic choice key")
            elif rel.stem == "solutions-inline":
                require("A,C" in text.split("答案速查")[-1], "Missing multiple-choice key")
            elif rel.stem == "solutions-end":
                dests = {a["nameddest"]: a["page"] for p in doc for a in p.get_links()
                         if a.get("nameddest") in ("mc.q.1", "mc.q.2")}
                require(len(set(dests.values())) == 2, "Repeated question numbers share a target")
                require("??" not in text and all(f"S{i}" in text for i in (1, 2)),
                        "Collected equations or cross references failed")
        if rel.stem == "question-legacy":
            with pdf.open(work / rel.with_name("question-forms.pdf")) as short:
                require(len(doc) == len(short) and doc.get_toc() == short.get_toc(),
                        "Short and long question forms differ in structure")
                for i, page in enumerate(doc):
                    require(page.get_pixmap(dpi=180).samples == short[i].get_pixmap(dpi=180).samples,
                            f"{rel}: short and long forms differ on page {i+1}")
            def questions(name):
                file = work / "output/build" / name / rel.parent.name / "document.json"
                return json.loads(file.read_text(encoding="utf-8-sig"))["questions"]
            require(questions("question-forms") == questions("question-legacy"),
                    f"{rel}: short form changed the question audit")
        if rel.name == "MathCraft-advanced.pdf":
            require(all(p.get_links() and all(0 <= a.get("page", -1) < len(doc)
                                              for a in p.get_links()) for p in doc),
                    "Broken navigation in the advanced manual")
        print(f"  {rel} ({len(doc)} pages)")


FIELDS = {"source": "随堂练习", "knowledge": "等价无穷小", "error": "漏掉根式展开的系数"}


def field_cases(work):
    source = (work / "sample-mistakes.tex").read_text(encoding="utf-8-sig")
    cases = {}
    for states in product(("true", "false", "full"), repeat=len(FIELDS)):
        name = "fields-" + "-".join(states)
        text = source
        cases[name] = dict(zip(FIELDS, states))
        for key, state in cases[name].items():
            old = f"mistake-{key}=true"
            require(old in text, f"Missing setting in sample: {old}")
            text = text.replace(old, f"mistake-{key}={state}")
        (work / (name + ".tex")).write_text(text, encoding="utf-8")
    return cases


def check_fields(path, fields, policies, edition):
    # Inspect only the first heading. A solution may repeat words from the heading.
    with pdf.open(path) as doc:
        heading, stem, _ = "".join(doc[0].get_text().split()).partition("当")
    require(stem, f"{path}: first question not found")
    for key, state in policies.items():
        require(fields[key + "Policy"] == state, f"{path}: wrong {key} record")
        visible = state == "true" or (state == "full" and edition == "full")
        require((FIELDS[key] in heading) == visible, f"{path}: wrong {key} visibility")


def check_link_validation(work):
    """Simulate two wrong destinations on the same page, without writing either PDF."""
    import runpy
    from types import SimpleNamespace
    checker = runpy.run_path(str(work / "template/MathCraft-check.py"))
    base = work / "output/build/teaching/full/document"
    log = base.with_suffix(".log").read_text(encoding="utf-8")
    record = json.loads(base.with_suffix(".json").read_text(encoding="utf-8-sig"))
    with pdf.open(work / "output/full/teaching.pdf") as doc:
        anchors = {a["nameddest"]: a for p in doc for a in p.get_links()
                   if a.get("nameddest") in ("mc.sol.1", "mc.sol.2")}
        require(len(anchors) == 2 and anchors["mc.sol.1"]["page"] == anchors["mc.sol.2"]["page"],
                "Test requires two different solutions on the same page")

        class Swapped:
            def __len__(self):
                return len(doc)

            def __getitem__(self, index):
                return doc[index]

            def __iter__(self):
                for page in doc:
                    links = page.get_links()
                    for link in links:
                        name = link.get("nameddest")
                        if name in anchors:
                            other = "mc.sol.2" if name == "mc.sol.1" else "mc.sol.1"
                            link["nameddest"] = other
                            link["to"] = anchors[other]["to"]
                    yield SimpleNamespace(number=page.number, get_links=lambda rows=links: rows)

        check = checker["check_teaching"]
        outline = doc.get_toc(simple=False)
        issues = []
        check(doc, outline, log, record, "full", issues, [])
        require(not issues, f"Original link validation failed: {issues}")
        check(Swapped(), outline, log, record, "full", issues, [])
        require(sum("题号未链接" in item for item in issues) == 2, "Swapped links went unnoticed")
        issues.clear()
        check(doc, outline, log, record, "blank", issues, [])
        require(any("学生版" in item for item in issues), "Teacher navigation went unnoticed")
        issues.clear()
        missing = re.sub(r"^MATHCRAFT-SOLUTION: 1 .*$", "", log, count=1, flags=re.M)
        check(doc, outline, missing, record, "full", issues, [])
        require(any("漏题" in item for item in issues), "Missing solution went unnoticed")
    print("  Link checks caught swapped targets, a missing answer and teacher-only navigation.")


def run(work, baseline, extended, fields):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    require(shell, "PowerShell is required for the MathCraft export commands.")
    prepare(work)
    names = ["MathCraft", "handout", "practice", "sample-mistakes", "choices"]
    if extended:
        names.append("portable")
        names.extend(DEMOS)
    cases = field_cases(work) if fields else {}
    names.extend(cases)
    for name in names:
        subprocess.run([shell, "-NoProfile", "-File", "template/MathCraft-export.ps1",
                        "both", name + ".tex"], cwd=work, check=True)
        subprocess.run([sys.executable, "-B", "-X", "utf8", "template/MathCraft-check.py",
                        name + ".tex"], cwd=work, check=True)
        report = work / "output/build" / (name + "-check.txt")
        require("检查通过" in report.read_text(encoding="utf-8-sig").splitlines()[0], str(report))
        for ed in EDITIONS:
            base = work / "output/build" / name / ed
            dependencies(base / "document.fls", export=True)
            record = json.loads((base / "document.json").read_text(encoding="utf-8-sig"))
            mode = {"MathCraft": "book", "portable": "book", "handout": "handout"}.get(name, "practice")
            count = {"sample-mistakes": 8, "choices": 6}.get(name, 8 if name in cases else 2)
            mode, count = DEMOS.get(name, (mode, count))
            require(record["fields"]["mode"] == mode, f"{name}: wrong mode")
            require(record["count"] == count, f"{name}: wrong question count")
            rel = Path("output", ed, name + ".pdf")
            verify_pdf(work, rel, baseline)
            if name in cases:
                check_fields(work / rel, record["fields"], cases[name], ed)
    if extended:
        check_link_validation(work)
    previews = ["structure", "compatibility"]
    if extended:
        previews.extend(["MathCraft-manual", "MathCraft-advanced"])
    for master in previews:
        for _ in range(2):
            subprocess.run(["xelatex", "-halt-on-error", "-no-shell-escape", "-recorder",
                            "-interaction=batchmode", master + ".tex"], cwd=work, check=True)
        dependencies(work / (master + ".fls"))
        log = (work / (master + ".log")).read_text(encoding="utf-8", errors="replace")
        require(not re.search(r"Missing character:|Overfull \\[hv]box|undefined references|"
                              r"multiply defined|^!", log, re.M), f"Check {master}.log")
        verify_pdf(work, Path(master + ".pdf"), baseline)
    counters = (work / "compatibility.aux").read_text(encoding="utf-8")
    require(r"\newlabel{d:first}{{1.1}" in counters and r"\newlabel{t:next}{{1.2}" in counters,
            "Shared statement numbering changed")
    aux = (work / "structure.aux").read_text(encoding="utf-8")
    dest = re.findall(r"\\newlabel\{th:[qr]\}\{\{1\.1\}\{\d+\}\{[^}]*\}\{([^}]+)\}", aux)
    require(len(set(dest)) == 2, f"Theorems in different parts must have distinct targets: {dest}")
    with pdf.open(work / "structure.pdf") as doc:
        toc = doc.get_toc()
        require(sum("第一章" in row[1] for row in toc) == 2, "Chapter numbering changed")
        require("结论索引" in toc[-1][1], "Appendix missing")
        require(len({link.get("page") for link in doc[-1].get_links()
                     if link.get("nameddest") in dest}) == 2, "Incorrect theorem links")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true", help="Include portable fonts, examples and manuals")
    parser.add_argument("--fields", action="store_true", help="Test all 27 mistake field policies")
    parser.add_argument("--compare", type=Path, help="Compare with a previous test directory")
    args = parser.parse_args()
    directory = ROOT / "output" / "build"
    directory.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="regression-", dir=directory))
    print(f"Test files: {work}", flush=True)
    run(work, args.compare, args.full, args.fields)
    print(f"Passed. Test files: {work}")
