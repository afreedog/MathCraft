"""Read-only PDF & TeX log checks. Run at the book root or via .latexmkrc."""
from pathlib import Path
import os
import re
import sys
from itertools import combinations

ROOT = Path(__file__).resolve().parent.parent
BUILD, PDF = ROOT / "handout-build", ROOT / "handout-pdf"
try:
    import pymupdf as pdf
except ImportError:
    # Windows: optional app-specific dependencies, separate from the system Python.
    if os.getenv("LOCALAPPDATA"):
        sys.path.append(str(Path(os.environ["LOCALAPPDATA"]) / "MathHandout" /
                            ("py%d%d" % sys.version_info[:2])))
    try:
        import pymupdf as pdf
    except ImportError:
        pdf = None

def read(path):
    return path.read_text(encoding="utf-8-sig", errors="replace")

def compact(s):
    return "".join(s.split())

def check_toc(doc, toc, stem, issues):
    if not toc:
        issues.append("书签为空。")
        return 1
    first = toc[0][2]
    if not 1 <= first <= len(doc):
        issues.append("第一个书签的目标页无效。")
        return 1
    if any(not 1 <= p <= len(doc) for _, _, p in toc):
        issues.append("存在越界的书签目标页。")
    # A single-topic handout may omit the printed table of contents.
    # Only use a .toc opened in this run, not one left by a previous build.
    if not re.search(r"(?m)^OUTPUT .*?" + re.escape(stem) + r"\.toc\s*$", read(BUILD / (stem + ".fls"))):
        return first
    rows = re.findall(r"\}\{(\d+)\}\{([^{}]+)\}%?\s*$", read(BUILD / (stem + ".toc")), re.M)
    if [int(n) + first - 1 for n, _ in rows] != [p for _, _, p in toc]:
        issues.append("目录项数量或目录页码与 PDF 书签不一致。")
    links = {}
    for i in range(first - 1):
        for a in doc[i].get_links():
            if "nameddest" in a:
                links[a["nameddest"]] = a.get("page", -1) + 1
    bad = [key for n, key in rows if links.get(key) != int(n) + first - 1]
    if bad:
        issues.append("目录链接缺失或目标页不符 " + ", ".join(bad[:8]))
    return first

def check_map(pg, loc, issues):
    frame = [a["rect"] for a in pg.get_drawings()
             if a["type"] == "fs" and a["rect"].height > 16 and a["rect"].width > 32]
    if not frame:
        issues.append(loc + "未找到导图节点。")
        return 0
    if any(a.intersects(b) for a, b in combinations(frame, 2)):
        issues.append(loc + "导图节点相交。")
    if any(not pg.rect.contains(r) for r in frame):
        issues.append(loc + "导图节点超出页面。")
    for x, y, x2, y2, word, *_ in pg.get_text("words"):
        mid = pdf.Point((x+x2)/2, (y+y2)/2)
        if 150 < y < pg.rect.height - 65 and not any(r.contains(mid) for r in frame):
            issues.append(loc + "检查导图文字位置 " + word[:16])
            break
    return len(frame)

def check_slots(pg, blank, loc, issues):
    """Find detached right-aligned parentheses without treating formulas as answers."""
    spans = [sp for block in pg.get_text("dict")["blocks"]
             for line in block.get("lines", []) for sp in line["spans"]
             if 62 < sp["bbox"][1] < pg.rect.height - 62]
    found = 0
    for op in spans:
        x, _, u, _ = op["bbox"]
        if op["text"].strip() != "(" or x < pg.rect.width * .72:
            continue
        line = [a for a in spans if abs(a["origin"][1] - op["origin"][1]) < 1.6]
        close = next((a for a in line if a["text"].strip() == ")"
                      and 15 < a["bbox"][0] - x < 65), None)
        if not close:
            continue
        inside = [a for a in line if u - .5 <= a["bbox"][0] < close["bbox"][0] - .1]
        letters = compact("".join(a["text"] for a in inside))
        if letters and not re.fullmatch(r"[A-Z](?:[,，][A-Z])*", letters):
            continue
        found += 1
        if abs(close["bbox"][2] - (pg.rect.width - 56.7)) > 1:
            issues.append(loc + "选择题括号未对齐版心右缘。")
        if not any(a["bbox"][0] < x-4 and a["text"].strip() for a in line):
            issues.append(loc + "检查单独占行的选择题括号。")
        if blank and letters:
            issues.append(loc + "空白版选择题括号内出现答案。")
        if not blank and (not letters or any(a["color"] != 0xff0000 for a in inside)):
            issues.append(loc + "选择题答案缺失或颜色异常。")
    return found

def inspect(name, edition, details, issues):
    stem = name + "-" + edition
    texlog = read(BUILD / (stem + ".log"))
    label = "学生版" if edition == "blank" else "解析版"
    for line in texlog.splitlines():
        if re.search(r"Overfull \\[hv]box|Missing character:|Question too tall|^! |"
                     r"^LaTeX Font Warning:|^Package (?:handout-\S+|fancyhdr|hyperref) Warning:"
                     r"|^LaTeX Warning:.*(?:undefined|multiply defined)", line):
            issues.append(label + "  " + line.strip()[:140])
    if pdf is None:
        issues.append(label + "  已检查日志。未找到 PyMuPDF，未检查 PDF，请安装 pymupdf。")
        return
    with pdf.open(PDF / (stem + ".pdf")) as doc:
        toc = doc.get_toc()
        first = check_toc(doc, toc, stem, issues)
        pages = {p for _, t, p in toc if compact(t) == "知识结构网络图"}
        # The outline level of a chapter depends on whether a part precedes it.
        # Hyperref destination names are stable in both layouts.
        outline = doc.get_toc(simple=False)
        parts = {p for _, _, p, dest in outline if (dest.get("nameddest") or "").startswith("part.")}
        chapters = [(p, t) for _, t, p, dest in outline
                    if (dest.get("nameddest") or "").startswith("chapter.")]
        if not chapters:
            depth = 2 if parts else 1
            chapters = [(p, t) for level, t, p in toc if level == depth]
        chapter_at = dict(chapters)
        node_count = summaries = slots = 0
        numbers, seq, chapter = [], [], ""
        for k in range(first, len(doc) + 1):
            pg = doc[k-1]
            if k in chapter_at:
                chapter, seq = chapter_at[k], []
            if k in parts:
                continue
            loc = f"{label} PDF 第 {k} 页  "
            # Ignore running heads and folios. Coordinates are for the handout's A4 geometry.
            blocks = [b for b in pg.get_text("blocks") if 62 < b[1] < pg.rect.height - 62]
            body = "\n".join(b[4] for b in blocks)
            if "例题" in body:
                slots += check_slots(pg, edition == "blank", loc, issues)
                if re.search(r"(?m)^解\s*(?:因此，?)?(?:应(?:该)?)?选\s*[(（]?\s*[A-D]\s*[)）]?[。．.，,]", body):
                    issues.append(loc + "检查与题干括号重复的答案行。")
            if not blocks:
                issues.append(loc + "未提取到正文，检查空白页或整页插图。")
                continue
            if k in pages:
                node_count += check_map(pg, loc, issues)
            summaries += body.count("方法总结")
            tail = compact(max(blocks, key=lambda b: b[3])[4])
            if re.fullmatch(r"解(?:因此，?)?(?:应(?:该)?)?选[(（]?[A-D][)）]?[。．.]?", tail):
                issues.append(loc + "页末短答案与后续解析可能分离。")
            if tail in ("解", "证明", "分析", "方法总结", "解题思路") or (
                len(tail) < 35 and re.match(r"^(?:题型[一二三四五六七八九十]|"
                  r"（[一二三四五六七八九十]+）|[一二三四五六七八九十]+、|考核知识要点讲解|常考题型及其解题方法)", tail)
            ):
                issues.append(loc + "检查页末孤立标题或标签 " + tail[:28])
            if edition == "blank" and re.search(
                    r"(?m)^(?:分析(?:与求解|与解答)?|参考答案|答案|解)(?:\s|[：:])", body):
                issues.append(loc + "疑似含有单题分析或答案，请核实。")
            for num, ex in re.findall(r"例题\s*(\d+)\s*[.．]\s*(\d+)", body):
                if int(ex) != len(seq) + 1 or (seq and seq[0] != num):
                    issues.append(loc + f"核对例题编号 {num}.{ex}")
                seq.append(num)
                numbers.append((chapter, num, ex))
        slot_ids = re.findall(r"^HANDOUT-SLOT:\s*(\S+)", texlog, re.M)
        if slots != len(slot_ids):
            issues.append(f"{label}  选择题括号识别到 {slots} 处，排版记录为 {len(slot_ids)} 处。")
        expected = sum(map(int, re.findall(r"MAP-MEASURE:\s*nodes=(\d+)", texlog)))
        if node_count != expected:
            issues.append(label + f"  导图识别到 {node_count} 个节点，日志记录 {expected} 个。")
        details.append(f"{label}  {len(doc)} 页，{len(chapters)} 章，{len(numbers)} 道例题，{slots} 个选择题答题位置，"
                       f"{len(toc)} 个书签，{len(pages)} 幅导图，{node_count} 个节点，"
                       f"{summaries} 处方法总结。")
        return numbers, [(level, title) for level, title, _ in toc], summaries, slot_ids

def run(name, editions):
    results, details, issues = {}, [], []
    for ed in editions:
        try:
            results[ed] = inspect(name, ed, details, issues)
        except Exception as exc:
            issues.append(f"{ed}  检查未完成  {exc}")
    if results.get("blank") and results.get("full"):
        for a, b, label in zip(results["blank"], results["full"],
                              ["例题编号或顺序", "目录书签", "方法总结数量", "选择题答题位置或题号"]):
            if a != b:
                issues.append("两版的" + label + "不一致。")
    BUILD.mkdir(exist_ok=True)
    path = BUILD / (name + "-check.txt")
    status = f"待复核 {len(issues)} 项" if issues else "检查通过"
    text = [f"讲义排版检查   {name}   {status}", "", *details, "", *issues,
            "", "页码为 PDF 文件页。孤立标题、答案和导图检查为自动筛查，需人工判断。"
            "本检查不校验数学正误。"]
    path.write_text("\n".join(text) + "\n", encoding="utf-8-sig")
    print(f"Handout check: {len(issues)} item(s) to review. See handout-build/{path.name}")
    return int(bool(issues))

if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "handout":
        sys.exit("Expected handout.")
    editions = sys.argv[2:] or ["blank", "full"]
    if set(editions) - {"blank", "full"}:
        sys.exit("Expected blank or full.")
    sys.exit(run(sys.argv[1], editions))
