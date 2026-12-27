"""Build public fixtures in a clean directory, without touching teaching PDFs."""
import argparse
from concurrent.futures import ThreadPoolExecutor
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
WORKBOOK_NUMBERS = {
    "sample-practice": ["1.1-1", "1.1-2", "1.2-1", "2.1-1", "2.1-2"],
    "workbook-b5": list("12345"),
    "workbook-chapter": ["1", "2", "3", "1", "2"],
    "workbook-mixed": ["1-1", "1-2", "1.1-1", "2-1", "2-2"],
}
DEMOS = {
    "layout": ("practice", 4), "flow": ("practice", 3),
    "teaching": ("book", 4), "solutions-end": ("book", 2),
    "solutions-section": ("handout", 3), "solutions-inline": ("practice", 2),
    "questions": ("handout", 5), "question-aliases": ("practice", 2),
    "question-forms": ("practice", 1), "question-legacy": ("practice", 1),
    "printing": ("book", 3), "print-economy": ("practice", 4),
    "print-book": ("book", 1), "print-map": ("book", 2),
    "print-parts": ("book", 2),
    "plots": ("handout", 6), "plots-mono": ("handout", 2), "plots-tikz": ("practice", 1),
}
BANNED = re.compile(r"^(?:elegantbook|exam-zh(?:-.*)?)\.(?:sty|cls)$", re.I)


def require(ok, message):
    if not ok:
        raise RuntimeError(message)


def variants(work):
    # B5 单题与作答区可能把小节标题推到下一页，书签必须跟着移动。
    workbook = (work / "sample-practice.tex").read_text(encoding="utf-8-sig")
    opts = ("student-info=true,student-name={李明},collection-period={春季},"
            "paper=b5,sides=double,binding=4mm,"
            "solutions=end,answer-key=true")
    (work / "workbook-b5.tex").write_text(
        workbook.replace("exam-year=2028,solutions=inline", opts)
        .replace("practice-numbering=section", "practice-numbering=continuous")
        .replace("基础习题册", "强化习题册")
        .replace(r"\begin{document}", r"\logo{}\begin{document}"), encoding="utf-8")
    (work / "workbook-chapter.tex").write_text(
        workbook.replace("practice-numbering=section", "practice-numbering=chapter")
        .replace("solutions=inline", "solutions=chapter"), encoding="utf-8")
    # 首章先出题再分节，次章不分节。题号、答案速查与交叉引用都应省略空层级。
    mixed = (workbook.replace("practice-numbering=section,", "")
             .replace("solutions=inline", "solutions=end,answer-key=true,student-info=true")
             .replace(r"\section{函数极限}", "").replace(r"\section{一元函数求导}", "")
             .replace(r"\subsection{导数的定义}", "").replace(r"\subsection{复合函数求导}", ""))
    (work / "workbook-mixed.tex").write_text(mixed, encoding="utf-8")
    toc = (work / "toc-zhixu.tex").read_text(encoding="utf-8-sig")
    (work / "toc-zhixu-two.tex").write_text("\\def\\TwoColumnTest{1}\n" + toc, encoding="utf-8")
    source = (work / "MathCraft.tex").read_text(encoding="utf-8-sig")
    small = r"\MathCraftSetup{paper=b5,sides=single,print=mono}"
    (work / "print-map.tex").write_text(
        source.replace(r"\begin{document}", small + "\n" + r"\begin{document}"), encoding="utf-8")
    source = (work / "question-forms.tex").read_text(encoding="utf-8-sig")
    (work / "question-legacy.tex").write_text(
        "\\def\\UseLegacy{1}\n" + source, encoding="utf-8")


def prepare(work):
    # Copy an explicit list. Never copy output/, content/local/ or a personal master.
    files = ["mathcraft.cls", "MathCraft.tex", "sample-practice.tex", "sample-mistakes.tex", "MathCraft-manual.tex",
             "content/zero-product.tex", "content/zero-product-questions.tex",
             "content/mistake-questions.tex", "template/MathCraft-export.ps1",
             "template/MathCraft-check.py"]
    files.extend(("MathCraft-advanced.tex", "MathCraft-examples.tex", "template/figure/logo-blue.png"))
    if (ROOT / "local/logo.pdf").is_file():
        files.append("local/logo.pdf")
    files.extend(p.relative_to(ROOT) for p in (ROOT / "template").glob("MathCraft-*.sty"))
    for name in files:
        target = work / name
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(ROOT / name, target)
    for name in ("choices.tex", "structure.tex", "compatibility.tex", "theorem-heading.tex",
                 "theorem-mark.tex", "toc-zhixu.tex"):
        shutil.copyfile(ROOT / "tests" / name, work / name)
    for name in DEMOS:
        if name in ("question-legacy", "print-map"):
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
    master = recorder.parents[1].name if export else recorder.stem
    if master in {"MathCraft", "practice", "handout", "sample-mistakes", "MathCraft-manual",
                  "MathCraft-advanced", "plots", "plots-mono", "plots-tikz"}:
        graph = master in {"plots", "plots-mono", "plots-tikz", "MathCraft-advanced"}
        require(("MathCraft-plots.sty" in names) == graph, f"{master}: drawing module load")
        require(("pgfplots.sty" in names) == (graph and master != "plots-tikz"),
                f"{master}: unexpected PGFPlots load state")


def check_print_sample(doc, rel):
    a4 = rel.stem == "print-book"
    w, h = (210, 297) if a4 else (176, 250)
    for page in doc:
        require(abs(page.rect.width - w*72/25.4) < .3 and
                abs(page.rect.height - h*72/25.4) < .3, f"{rel}: paper size")
        if not a4:
            pixels = page.get_pixmap(dpi=48, colorspace=pdf.csRGB, alpha=False).samples
            colored = sum(1 for r, g, b in zip(pixels[::3], pixels[1::3], pixels[2::3])
                          if max(r, g, b) - min(r, g, b) > 4)
            require(colored == 0, f"{rel} page {page.number+1}: {colored} colored pixels")
    page1 = "".join(doc[0].get_text().split())
    if rel.stem in ("printing", "print-book"):
        key = rel.stem == "printing"
        counts = (3, 2, 3) if key else (1, 2, int(rel.parent.name == "full"))
        links = [a for pg in doc for a in pg.get_links()]
        for tag, count in zip(("examples", "theorems", "equations"), counts):
            entries = {a.get("nameddest", "") for a in links
                       if a.get("nameddest", "").startswith("mc.idx." + tag + ".")}
            require(len(entries) == count, f"{rel}: wrong {tag} index: {entries}")
        require(any(a.get("nameddest") == "mc.contents" for a in links),
                f"{rel}: no link back to contents")
        require(("目录" in page1) == a4, f"{rel}: cover mode")
        if key:
            require("高等数学中的函数、导数与积分" in page1, f"{rel}: long cover title")
            require(not doc[1].get_text().strip() and not doc[1].get_drawings(),
                    f"{rel}: reverse of cover should be empty")
    if rel.stem == "print-economy":
        for i, value in enumerate(("1.", "3.")):
            tag = next(s for b in doc[i].get_text("dict")["blocks"]
                       for l in b.get("lines", []) for s in l["spans"] if s["text"].strip() == value)
            require(abs(tag["bbox"][0] - (20 if i == 0 else 13)*72/25.4) < .8,
                    f"{rel}: wrong odd/even binding margin")


def check_graph_geometry(doc, rel):
    """Check actual vector paths. A visible but tiny surface is still a failure."""
    mesh = [d["rect"] for d in doc[0].get_drawings()
            if abs((d.get("width") or 0) - .23) < .03]
    require(len(mesh) >= 300 and max(r.x1 for r in mesh) - min(r.x0 for r in mesh) > 90 and
            max(r.y1 for r in mesh) - min(r.y0 for r in mesh) > 37,
            f"{rel}: surface missing or compressed into a dot")
    if rel.stem == "plots-mono":
        require(len(doc) == 1, f"{rel}: the cone and its question were separated")
        return

    # Shoelace area divided by the enclosing rectangle. The ratios survive any
    # page scaling. The normal region has ratio sqrt(2*pi) * P(-1<X<1) / 2.
    expected = ((1/6,), (1/3,), (.855624, 1/2))
    for page, target in zip(doc, expected):
        ratios = []
        for drawing in page.get_drawings():
            box = drawing["rect"]
            if not drawing.get("fill") or not (40 < box.width < 200 and box.height > 35):
                continue
            segments = [item for item in drawing["items"] if item[0] == "l"]
            if not segments:
                continue
            twice_area = sum(a.x*b.y - a.y*b.x for _, a, b in segments)
            ratios.append(abs(twice_area) / (2*box.width*box.height))
        require(len(ratios) == len(target) and
                all(abs(a-b) < .003 for a, b in zip(sorted(ratios), sorted(target))),
                f"{rel} page {page.number+1}: wrong shaded geometry {ratios}")


def check_theorem_headings(doc):
    require(len(doc) == 3, "Expected two pages of statements and one index")
    for page, headings in zip(doc, (
        ("定义1（正数）", "定理2（平方非负）", "引理（平方为零）", "命题3", "公理（加法与大小关系）", "公设"),
        ("推论4（平方和）",),
    )):
        lines = [("".join("".join(s["text"] for s in line["spans"]).split()), line["bbox"])
                 for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])]
        for heading in headings:
            i = next((i for i, (text, _) in enumerate(lines) if text == heading), None)
            require(i is not None and i + 1 < len(lines), f"Missing or run-in heading: {heading}")
            title, body = lines[i][1], lines[i + 1][1]
            require(title[3] < body[1] < title[1] + 32, f"Wrong first line below {heading}")
            if not heading.startswith(("定理", "公理")):  # display math and list
                require(abs(title[0] - body[0]) < 1, f"Indented body below {heading}")
    targets = {(a.get("nameddest"), a["page"]) for a in doc[2].get_links()}
    require(targets == {(f"mc.idx.theorems.{i}", page) for i, page in enumerate((0, 0, 0, 1), 1)},
            "Wrong statement index after moving a heading to the next page")


def check_theorem_marks(doc):
    """Check the three silhouettes even when the palette is monochrome."""
    require(len(doc) == 1, "Statement ornaments changed pagination")
    fills = [d for d in doc[0].get_drawings() if d.get("fill") and min(d["fill"]) < .9]
    frames = [d for d in fills if d["rect"].width > 450]
    require(len(frames) == 7, "Expected all seven framed statements")
    for i, frame in enumerate(frames):
        x, y = frame["rect"].br
        corner = pdf.Rect(x - 14, y - 14, x - 2, y - 2)
        paths = [d for d in fills if corner.contains(d["rect"])]
        star = i not in (0, 4)  # The definition and proposition have four solid petals.
        require(len(paths) == (1 if star else 4) and
                all(d["fill"] == frame["fill"] and d["even_odd"] == star and
                    any(item[0] == "c" for item in d["items"]) == (i != 4) for d in paths),
                f"Wrong ornament on statement {i + 1}")


def check_zhixu_contents(doc, two_columns):
    page = doc[0]
    outline = doc.get_toc(simple=False)
    require(outline[0][1:3] == ["目录", 1] and len(outline) == 12, "Missing contents entries")
    links = page.get_links()
    for _, title, target, dest in outline[1:]:
        hits = [a for a in links if a.get("nameddest") == dest.get("nameddest")]
        require(len(hits) >= 2 and all(a.get("page") == target-1 for a in hits),
                f"Incorrect title or page link for {title}")
    require(any(a.get("nameddest") == "mc.contents" and a.get("page") == 0
                for a in doc[-1].get_links()), "Missing link back to contents")
    require("附录A" in "".join(page.get_text().split()), "Lost appendix label")
    part = page.search_for("高等数学")[0]
    for text in ("极限与连续", "知识结构网络图", "函数极限", "用左右极限"):
        require(abs(page.search_for(text)[0].x0 - part.x0) < 1, f"Misaligned contents entry: {text}")
    second = page.search_for("第二篇")[0]
    require((second.x0 > page.rect.width/2) == two_columns, "Unexpected contents column count")
    if two_columns:
        require(len(page.search_for("概率论与数理统计")) == 1, "B5 part name split across lines")
        require(all(s["color"] >> 16 == (s["color"] >> 8 & 255) == (s["color"] & 255)
                    for b in page.get_text("dict")["blocks"]
                    for line in b.get("lines", []) for s in line["spans"]), "Colored text in mono contents")


def verify_pdf(work, rel, baseline):
    with pdf.open(work / rel) as doc:
        require(len(doc) > 0, f"{rel}: empty PDF")
        if rel.stem in {"sample-practice", "workbook-b5"}:
            contents = "".join(doc[1].get_text().split())
            require("目录" in contents and "函数的连续性" in contents and "导数与微分" in contents,
                    "Workbook contents missing on the page after the cover")
            require("复合函数求导" not in contents and "复练日期" not in contents,
                    "Subsections or student information leaked into workbook contents")
            links = {link.get("nameddest"): link.get("page") for link in doc[1].get_links()}
            require(any(a.get("nameddest") == "mc.contents" and a.get("page") == 1
                        for a in doc[2].get_links()), "Missing return link to workbook contents")
            require(links.get("chapter.1") == 2 and links.get("chapter.2", 0) > 2,
                    "Workbook contents links must point to the correct chapters")
        if rel.stem == "workbook-b5":
            cover = "".join(doc[0].get_text().split())
            require("强化习题册" in cover and "考研数学" not in cover and not doc[0].get_images(),
                    "Unexpected workbook year or logo")
            require("李明" in doc[2].get_text(), "Student information missing from first body page")
        elif rel.stem == "workbook-mixed" and rel.parent.name == "full":
            text = "".join("".join(p.get_text() for p in doc).split())
            solutions, _, key = text.partition("集中解析")[2].partition("答案速查")
            for part, body in (("集中解析", solutions), ("答案速查", key)):
                labels = re.findall(r"题(\d+(?:\.\d+)?-\d+)", body)
                require(labels == WORKBOOK_NUMBERS[rel.stem], f"Wrong {part} labels: {labels}")
        elif rel.stem == "sample-practice":
            cover = "".join(doc[0].get_text().split())
            require(all(word in cover for word in ("CALCULUS", "2028考研数学", "高等数学", "基础习题册", "姓名", "班级")),
                    "Workbook cover text changed")
            require(not any(word in cover for word in ("学生版", "解析版", "第一册", "基础阶段")),
                    "Extra edition or volume on workbook cover")
            title, subtitle = [doc[0].search_for(t)[0] for t in ("高等数学", "基础习题册")]
            require(title.x1 < subtitle.x0 and title.y0 < subtitle.y0 < title.y1,
                    "Workbook titles must share a row without overlap")
            # 两版题号顺序相同。第一题须排完 D 选项再开始解答。
            expected = [["1.1-1", "D.", "解", "1.1-2", "解", "1.2-1", "解"], ["2.1-1", "解", "2.1-2", "解"]]
            if rel.parent.name != "full":
                expected = [[s for s in row if s != "解"] for row in expected]
            labels = [re.findall(r"^(?:\d+\.\d+-\d+\.?|D\.|解(?!析版))", page.get_text(), re.M)
                      for page in list(doc)[2:]]
            require(labels == expected, f"Wrong workbook numbers or detached solutions: {labels}")
        elif rel.stem == "theorem-heading":
            check_theorem_headings(doc)
        elif rel.stem == "theorem-mark":
            check_theorem_marks(doc)
        elif rel.stem in {"toc-zhixu", "toc-zhixu-two"}:
            check_zhixu_contents(doc, rel.stem == "toc-zhixu-two")
        # Earlier comparison directories predate these fixtures.
        if (rel.stem in {"theorem-heading", "theorem-mark", "toc-zhixu", "toc-zhixu-two", *WORKBOOK_NUMBERS} and baseline
                and not (baseline / rel).exists()):
            baseline = None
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
        if rel.stem in ("printing", "print-economy", "print-book", "print-map"):
            check_print_sample(doc, rel)
        if rel.stem == "print-parts":
            entries = "".join(doc[-1].get_text().split())
            full = rel.parent.name == "full"
            require("第1篇例1.1" in entries and "第2篇例1.1" in entries, "Missing repeated example")
            for num in (1, 2):
                require((f"第{num}篇公式(S{num})" in entries) == full, "Wrong solution part")
            require(("几何法" in "".join(pg.get_text() for pg in doc)) == full,
                    "Hidden solution diagram in the wrong edition")
            require(not any("??" in pg.get_text() for pg in doc), "Unresolved cross-part reference")
        if rel.stem in ("plots", "plots-mono"):
            check_graph_geometry(doc, rel)
        if rel.stem == "plots":
            require(len(doc) == 3, f"{rel}: expected one page per subject")
            for pg, caption in zip(doc, ("切线与切点", "单位正方形", "联合密度")):
                require(caption in "".join(pg.get_text().split()), f"{rel}: misplaced panel")
                paths = pg.get_drawings()
                require(any(d.get("fill") and d["rect"].width * d["rect"].height > 300 for d in paths),
                        f"{rel}: missing region on page {pg.number+1}")
                require(any(d.get("dashes") and not d["dashes"].startswith("[]") and
                            d["rect"].width > 10 for d in paths), f"{rel}: no dashed curve")
                require(not pg.get_images(), f"{rel}: expected vector graphics")
        if rel.stem == "plots-mono":
            check_print_sample(doc, rel)
        if rel.stem == "plots-tikz":
            text = "".join("".join(p.get_text() for p in doc).split())
            require(("原向量" in text) == (rel.parent.name == "full"),
                    f"{rel}: wrong visibility of solution diagram")
        if rel.name == "MathCraft-advanced.pdf":
            require(all(p.get_links() and all(0 <= a.get("page", -1) < len(doc)
                                              for a in p.get_links()) for p in doc),
                    "Broken navigation in the advanced manual")
            require({a["page"] for a in doc[0].get_links()} == set(range(1, len(doc))),
                    "The advanced manual contents must link to every topic exactly by page")
            require(all(any(a.get("page") == 0 for a in pg.get_links()) for pg in list(doc)[1:]),
                    "Every topic needs a link back to the contents")
            require([p for _, _, p in doc.get_toc()] == list(range(1, len(doc)+1)),
                    "Expected one advanced topic per page")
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


class SwappedLinks:
    """Exchange two links on one physical page, keeping the saved PDF untouched."""

    def __init__(self, doc, prefix):
        self.doc = doc
        first, second = prefix + "1", prefix + "2"
        self.swap = {first: second, second: first}
        self.anchors = {a["nameddest"]: a for p in doc for a in p.get_links()
                        if a.get("nameddest") in self.swap}
        require(len(self.anchors) == 2 and
                self.anchors[first]["page"] == self.anchors[second]["page"],
                f"Test requires two different {prefix} destinations on the same page")

    def __len__(self):
        return len(self.doc)

    def __getitem__(self, index):
        return self.doc[index]

    def resolve_names(self):
        return self.doc.resolve_names() if hasattr(self.doc, "resolve_names") else {}

    def __iter__(self):
        from types import SimpleNamespace
        for page in self.doc:
            links = page.get_links()
            for link in links:
                name = link.get("nameddest")
                if name in self.swap:
                    other = self.swap[name]
                    link["nameddest"] = other
                    link["to"] = self.anchors[other]["to"]
            yield SimpleNamespace(number=page.number, rect=page.rect,
                                  get_links=lambda rows=links: rows)


def check_link_validation(work):
    import runpy
    checker = runpy.run_path(str(work / "template/MathCraft-check.py"))
    base = work / "output/build/teaching/full/document"
    log = base.with_suffix(".log").read_text(encoding="utf-8")
    record = json.loads(base.with_suffix(".json").read_text(encoding="utf-8-sig"))
    with pdf.open(work / "output/full/teaching.pdf") as doc:
        check = checker["check_teaching"]
        outline = doc.get_toc(simple=False)
        issues = []
        check(doc, outline, log, record, "full", issues, [])
        require(not issues, f"Original link validation failed: {issues}")
        check(SwappedLinks(doc, "mc.sol."), outline, log, record, "full", issues, [])
        require(sum("题号未链接" in item for item in issues) == 2, "Swapped links went unnoticed")
        issues.clear()
        check(doc, outline, log, record, "blank", issues, [])
        require(any("学生版" in item for item in issues), "Teacher navigation went unnoticed")
        issues.clear()
        missing = re.sub(r"^MATHCRAFT-SOLUTION: 1 .*$", "", log, count=1, flags=re.M)
        check(doc, outline, missing, record, "full", issues, [])
        require(any("漏题" in item for item in issues), "Missing solution went unnoticed")
    log = (work / "output/build/print-book/full/document.log").read_text(encoding="utf-8")
    with pdf.open(work / "output/full/print-book.pdf") as doc:
        check = checker["check_print"]
        outline = doc.get_toc(simple=False)
        issues = []
        check(doc, outline, log, "print", issues, [])
        require(not issues, f"Original index validation failed: {issues}")
        check(SwappedLinks(doc, "mc.idx.theorems."), outline, log, "print", issues, [])
        require(sum("没有跳回" in item for item in issues) == 2, "Swapped index links went unnoticed")
    print("  Detected swapped solutions, swapped indexes, a missing answer and teacher-only navigation.")


def builds(build, names, jobs):
    """Run independent subprocesses in parallel. Keep all in-process PDF reads serial."""
    if jobs == 1:
        yield from map(build, names)
    else:
        with ThreadPoolExecutor(max_workers=jobs) as pool:
            yield from pool.map(build, names)


def run(work, baseline, extended, fields, jobs=1):
    shell = shutil.which("pwsh") or shutil.which("powershell")
    require(shell, "PowerShell is required for the MathCraft export commands.")
    prepare(work)
    names = ["MathCraft", "handout", "practice", *WORKBOOK_NUMBERS, "sample-mistakes", "choices"]
    if extended:
        names.append("portable")
        names.extend(DEMOS)
    cases = field_cases(work) if fields else {}
    names.extend(cases)

    def export(name):
        # Keep --jobs a bound on concurrent XeLaTeX processes. The integration
        # suite also exercises the default parallel exporter on one master.
        subprocess.run([shell, "-NoProfile", "-File", "template/MathCraft-export.ps1",
                        "both", name + ".tex", "-Serial"], cwd=work, check=True)
        subprocess.run([sys.executable, "-B", "-X", "utf8", "template/MathCraft-check.py",
                        name + ".tex"], cwd=work, check=True)
        return name

    for name in builds(export, names, jobs):
        report = work / "output/build" / (name + "-check.txt")
        result = report.read_text(encoding="utf-8-sig")
        require("检查通过" in result.splitlines()[0] and
                re.search(r"错误 0 项 +警告 0 项 +未完成 0 项", result), str(report))
        for ed in EDITIONS:
            base = work / "output/build" / name / ed
            dependencies(base / "document.fls", export=True)
            record = json.loads((base / "document.json").read_text(encoding="utf-8-sig"))
            mode = {"MathCraft": "book", "portable": "book", "handout": "handout"}.get(name, "practice")
            count = {"sample-mistakes": 8, "choices": 6}.get(name, 8 if name in cases else 2)
            if name in WORKBOOK_NUMBERS:
                count = len(WORKBOOK_NUMBERS[name])
            mode, count = DEMOS.get(name, (mode, count))
            require(record["fields"]["mode"] == mode, f"{name}: wrong mode")
            require(record["count"] == count, f"{name}: wrong question count")
            if name in WORKBOOK_NUMBERS:
                require([q["number"] for q in record["questions"]] == WORKBOOK_NUMBERS[name],
                        f"{name} {ed}: wrong workbook question numbers")
            if name == "sample-practice":
                questions = record["questions"]
                require(record["fields"]["practiceNumbering"] == "section", "Workbook must use section numbers")
                require(record["fields"]["coverMode"] == "workbook", "Missing workbook cover")
                require(record["fields"]["solutions"] == "inline", "Workbook solutions must follow each question")
                require(questions[0]["page"] == 3 and questions[3]["page"] > questions[2]["endPage"],
                        "Practice chapter pagination changed")
                if ed == "blank":
                    log = (base / "document.log").read_text(encoding="utf-8")
                    marks = re.findall(r"^MATHCRAFT-STEM: (end|space) (\d+) (\d+)", log, re.M)
                    require([kind for kind, _, _ in marks] == ["end", "space"] * 5,
                            "Every student question needs its own work area")
                    for start, stop, target, limit in zip(marks[::2], marks[1::2],
                                                           (3, 4, 4, 6, 8), (5, 6.5, 6.5, 9, 12)):
                        height = (int(start[2]) - int(stop[2])) * 2.54 / (65536 * 72.27)
                        require(start[1] == stop[1] and target + .2 < height <= limit + .01,
                                f"Workbook page did not distribute free space: {height:.2f} cm")
            if ed == "blank" and name == "flow":
                first, *rest = record["questions"]
                require(first["page"] < first["endPage"] and first.get("flowSplit") == "yes",
                        "The long stem was not split by flow mode")
                require(all("flowSplit" not in q for q in rest), "Flow mode exempted short questions")
                marks = re.findall(r"^MATHCRAFT-STEM: space (\d+) (-?\d+)",
                                   (base / "document.log").read_text(encoding="utf-8"), re.M)
                require([int(p) for p, y in marks] == [q["endPage"] for q in record["questions"]],
                        "An answer area is missing or separated from the end of its stem")
            rel = Path("output", ed, name + ".pdf")
            verify_pdf(work, rel, baseline)
            if name in cases:
                check_fields(work / rel, record["fields"], cases[name], ed)
    if extended:
        check_link_validation(work)
    previews = ["sample-practice", "structure", "compatibility", "theorem-heading", "theorem-mark",
                "toc-zhixu", "toc-zhixu-two"]
    if extended:
        previews.extend(["MathCraft-manual", "MathCraft-advanced"])

    def preview(master):
        for _ in range(2):
            subprocess.run(["xelatex", "-halt-on-error", "-no-shell-escape", "-recorder",
                            "-interaction=batchmode", master + ".tex"], cwd=work, check=True)
        return master

    for master in builds(preview, previews, jobs):
        dependencies(work / (master + ".fls"))
        log = (work / (master + ".log")).read_text(encoding="utf-8", errors="replace")
        require(not re.search(r"Missing character:|Overfull \\[hv]box|undefined references|"
                              r"multiply defined|^!", log, re.M), f"Check {master}.log")
        verify_pdf(work, Path(master + ".pdf"), baseline)
        if master == "sample-practice":
            subprocess.run([sys.executable, "-B", "-X", "utf8", "template/MathCraft-check.py",
                            master, "preview"], cwd=work, check=True)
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
    parser.add_argument("--invalid", action="store_true", help="Verify errors for invalid settings and questions")
    parser.add_argument("--integration", action="store_true", help="Test parallel/serial exports and recovery")
    parser.add_argument("--jobs", type=int, choices=range(1, 7), default=1,
                        help="Maximum concurrent test builds (default 1)")
    args = parser.parse_args()
    directory = ROOT / "output" / "build"
    directory.mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="regression-", dir=directory))
    print(f"Test files: {work}", flush=True)
    run(work, args.compare, args.full, args.fields, args.jobs)
    if args.invalid:
        from invalid import run_invalid
        run_invalid(work, args.jobs)
    if args.integration:
        from integration import run_integration
        run_integration(work, shutil.which("pwsh") or shutil.which("powershell"), require, verify_pdf)
    print(f"Passed. Test files: {work}")
