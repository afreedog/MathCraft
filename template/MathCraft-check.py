"""Check the default preview, or a named document and its exported PDF(s)."""
from pathlib import Path
from bisect import bisect_left
import hashlib
import json
from datetime import datetime
import os
import re
import sys
from itertools import combinations

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "output"
JOB_NAME = "MathCraft"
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

# Match labels at a line or sentence boundary. A question can legitimately
# mention an answer, ask to solve an equation, or leave the answer blank.
ANSWER_LINE = re.compile(
    r"(?:^|[。；;！？!?])(?:\d+[.．、])?"
    r"(?:(?:参考|正确|标准)?答案(?:为|是(?!否)|选|如下|[：:=])"
    r"|(?:故|所以|应|因此|∴)[，,]?选(?=[（(]?[A-Z])|答[：:])"
    r"|[【\[〔](?:参考|正确|标准)?答案[】\]〕]"
)
EMPTY_ANSWER = re.compile(r"[（()）_＿…?？。．.]+|(?:多少|什么|哪[个项一]).*")
SOLUTION_LINE = re.compile(
    r"^(?:\d+[.．、]\s*)?(?:【|\[|〔)?"
    r"(?:分析(?:与求解|与解答)?|解析|解答|解|参考答案|答案)(?:[】\]〕：:]|\s|$)"
)

def check_student_text(body, loc, issues, warnings):
    suspect = False
    for line in body.splitlines():
        raw = line.strip()
        text = compact(raw)
        match = ANSWER_LINE.search(text)
        if match:
            value = text[match.end():].lstrip("：:为是=")
            if value and not EMPTY_ANSWER.fullmatch(value):
                issues.append(loc + "检测到已填写的答案，请核对学生版并将答案放入 solution。")
                return
            if not value:
                suspect = True
        elif SOLUTION_LINE.match(raw):
            suspect = True
    if suspect:
        warnings.append(loc + "疑似含有单题分析或答案，请核实。")

def check_toc(doc, toc, base, texlog, issues):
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
    if not re.search(r"(?m)^\\openout\d+\s*=.*?" + re.escape(base.name) + r"\.toc['.]", texlog):
        return first
    rows = re.findall(r"\}\{(\d+)\}\{([^{}]+)\}%?\s*$", read(base.with_name(base.name + ".toc")), re.M)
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

def check_slots(pg, spans, blank, loc, issues, answer_color=0xff0000):
    """Find detached right-aligned parentheses without treating formulas as answers."""
    found = 0
    answer_ids = set()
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
        if not blank and (not letters or any(a["color"] != answer_color for a in inside)):
            issues.append(loc + "选择题答案缺失或颜色异常。")
        if not blank:
            answer_ids.update(id(a) for a in inside)
    return found, answer_ids

def question_regions(doc, texlog):
    """Group the shipped question ranges by PDF page, including split questions."""
    marks, regions, headings = [], {}, {}
    # XeTeX records scaled points from the bottom. PyMuPDF uses bp from the top.
    scale = 72 / (72.27 * 65536)
    for tag, page, y in re.findall(r"^MATHCRAFT-STEM: (start|heading|end) (\d+) (-?\d+)", texlog, re.M):
        if tag == "heading":
            index = len(marks) // 2
            if len(marks) % 2 != 1 or index in headings or not 1 <= int(page) <= len(doc):
                raise ValueError("错题题头位置记录异常。")
            headings[index] = (int(page), doc[int(page)-1].rect.height - int(y) * scale)
        else:
            marks.append((tag, page, y))
    if len(marks) % 2:
        raise ValueError("题干位置记录不完整，请重新编译。")
    for i in range(0, len(marks), 2):
        (start, p, top), (end, q, bottom) = marks[i:i+2]
        p, q = int(p), int(q)
        if (start, end) != ("start", "end") or not 1 <= p <= q <= len(doc):
            raise ValueError("题干位置记录异常，请检查题目环境和 PDF 对应的日志。")
        for page in range(p, q + 1):
            height = doc[page-1].rect.height
            lo = height - int(top) * scale if page == p else 0
            hi = height - int(bottom) * scale if page == q else height
            regions.setdefault(page, []).append((i // 2, lo, hi))
    return regions, headings, [""] * (len(marks) // 2)

HEADER_FIELDS = {
    "mode": "文档模式", "mistakeBook": "错题本模式", "studentInfo": "学生信息栏",
    "sourcePolicy": "出处显示规则", "knowledgePolicy": "知识点显示规则", "errorPolicy": "原错因显示规则",
    "title": "主标题", "subtitle": "副标题", "name": "学生姓名", "period": "收录时间",
    "printedTotal": "首页题数", "structure": "篇章结构", "slots": "选择题答题位置",
}
QUESTION_FIELDS = {
    "kind": "题目环境", "number": "题号", "location": "所属章节或专题",
    "source": "题目出处", "sourceChapter": "来源章节", "sourceNumber": "原题号",
    "sourcePage": "出处页码", "knowledge": "知识点", "error": "原错因",
    "choices": "选项或正确项标记", "stem": "题干或题序",
}

def digest(path):
    sha = hashlib.sha256()
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(1 << 20), b""):
            sha.update(chunk)
    return sha.hexdigest().upper()

def load_record(job, ed, base, pdf_path, issues):
    label = "学生版" if ed == "blank" else "解析版"
    if base.with_suffix(".pending").exists():
        raise ValueError("上次导出未完成，请重新导出。")
    if not base.with_suffix(".json").is_file():
        raise ValueError("缺少编译记录，请用新版模板重新导出。")
    record = json.loads(read(base.with_suffix(".json")))
    if (record.get("schema") != 1 or record["job"] != job or record["version"] != ed
            or not record["run"] or record["count"] != len(record["questions"])
            or not {"pdf", "log", "aux"} <= record["hashes"].keys()
            or not {"mathcraft.cls", job + ".tex"} <= record["inputs"].keys()):
        raise ValueError("主文件、版别或编译记录不匹配。")
    for ext in ("pdf", "log", "aux", "toc"):
        if ext in record["hashes"]:
            path = pdf_path if ext == "pdf" else base.with_suffix("." + ext)
            if digest(path) != record["hashes"][ext]:
                issues.append(f"{label}  {path.name} 与发布记录不匹配，请重新导出。")
    for src, fingerprint in record["inputs"].items():
        path = (ROOT / src).resolve()
        if ROOT not in path.parents or not path.is_file() or digest(path) != fingerprint:
            issues.append(f"{label}  引用文件已变化或缺失  {src}")
    return record

def readable(s):
    """Normalize display spaces and dates only. Never rewrite mathematical signs in stems."""
    s = re.sub(r"\\(?:qquad|quad|enspace|[,;! ])", "", s or "")
    if any(c in s for c in "\\$^_{}"):
        return None
    return compact(s).replace("--", "–")

def check_front(page, record, label, issues, warnings):
    fields = record["fields"]
    page_text = compact(page.get_text())
    loc = label + " PDF 第 1 页  "
    for key in ("title", "subtitle"):
        value = readable(fields.get(key))
        if value is None:
            warnings.append(loc + HEADER_FIELDS[key] + "含公式或自定义命令，请人工核对。")
        elif value and value not in page_text:
            issues.append(loc + HEADER_FIELDS[key] + "与编译记录不符。")
    bar = re.search(r"姓名(.*?)收录时间(.*?)题数(.*?)复练日期", page_text)
    if fields["studentInfo"] == "yes":
        if not bar:
            raise ValueError(loc + "未提取到完整学生信息栏。")
        for key, actual in zip(("name", "period", "printedTotal"), bar.groups()):
            expected = readable(fields.get(key))
            if expected is None:
                warnings.append(loc + HEADER_FIELDS[key] + "含命令，请核对。")
            elif expected != actual:
                issues.append(loc + HEADER_FIELDS[key] + "与编译记录不符。")
        if bar[3] != str(record["count"]):
            issues.append(loc + f"首页题数与实际 {record['count']} 题不符。")
    elif bar:
        issues.append(loc + "意外显示学生信息栏。")
    return bar.groups() if bar else ()

def check_heading(text, q, record, loc, issues, warnings):
    """Check the printed header alone. A topic word may also occur in the question."""
    expected = []
    for key in ("source", "knowledge", "error"):
        policy = record["fields"].get(key + "Policy")
        if policy not in ("true", "false", "full"):
            raise ValueError("错题题头显示规则缺失或无效，请重新导出。")
        if policy == "false" or (policy == "full" and record["version"] == "blank"):
            continue
        keys = ("source", "sourceChapter", "sourceNumber", "sourcePage") if key == "source" else (key,)
        parts = []
        for field in keys:
            value = readable(q.get(field))
            if value == "":
                continue
            if value is None:
                warnings.append(loc + QUESTION_FIELDS[field] + "含公式或命令，请核对。")
            # An unextractable formula must not absorb a later, hidden field.
            pattern = re.escape(value) if value is not None else r"(?:(?!知识点|原错因|〔|〕).)+?"
            parts.append("第" + pattern + "页" if field == "sourcePage" else pattern)
        if parts:
            expected.append("〔" + "·".join(parts) + "〕" if key == "source" else QUESTION_FIELDS[key] + parts[0])
    if not re.fullmatch("".join(expected), compact(text)):
        issues.append(loc + "错题题头与显示规则或原始内容不符，请检查出处、知识点和原错因。")

def check_question_fields(stems, headings, record, label, issues, warnings):
    if len(stems) != record["count"] or any(not s for s in stems):
        raise ValueError(label + "  题干提取不完整，请核对 PDF 和编译记录。")
    for i, q in enumerate(record["questions"], 1):
        loc = f"{label} 第 {i} 题（PDF 第 {q['page']} 页）  "
        if label == "学生版" and q["grouped"] == "yes":
            if "spaceMin" not in q and q["solution"] == "missing":
                issues.append(loc + "未找到作答区，请检查题组内的留白设置。")
            if q["page"] != q["endPage"]:
                issues.append(loc + "题干跨页，请调整分页。")
        if label == "解析版":
            if q["solution"] == "empty" or (q["solution"] == "missing" and q["grouped"] == "yes"):
                issues.append(loc + "解答缺失。")
            elif q["solution"] == "missing":
                warnings.append(loc + "题目未配对 solution，请确认是否需要解析。")
        if record["fields"]["mode"] == "practice":
            check_heading(headings[i-1], q, record, loc, issues, warnings)

def check_solution_marks(doc, regions, record, label, warnings):
    """Look between the end of a stem and the next one, even across a page break."""
    starts, ends, labels = {}, {}, []
    for page, entries in sorted(regions.items()):
        for index, top, bottom in entries:
            starts.setdefault(index, (page, top))
            ends[index] = (page, bottom)
    for k in range(min(starts.values())[0] if starts else len(doc)+1, len(doc)+1):
        pg = doc[k-1]
        for block in pg.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                if not line["spans"]:
                    continue
                sp = line["spans"][0]
                y = (sp["bbox"][1] + sp["bbox"][3]) / 2
                if 62 < y < pg.rect.height-62 and sp["text"].strip() in {"解", "分析", "参考答案", "解题思路"}:
                    labels.append((k, y))
    labels.sort()
    for index, q in enumerate(record["questions"]):
        if q["solution"] != "present":
            continue
        stop = starts.get(index + 1, (len(doc)+1, 0))
        pos = bisect_left(labels, ends[index])
        seen = pos < len(labels) and labels[pos] < stop
        if label == "学生版" and seen:
            warnings.append(f"学生版第 {index+1} 题后（PDF 第 {labels[pos][0]} 页）疑似出现解答或分析。")
        if label == "解析版" and not seen:
            warnings.append(f"解析版第 {index+1} 题后未识别到解答标签，请从 PDF 第 {q['endPage']} 页复核。")

def compare_records(a, b, details, issues):
    if a["run"] != b["run"]:
        details.append("两版分次导出，按各自引用文件的指纹与内容记录核对。")
    for key, desc in HEADER_FIELDS.items():
        if a["fields"].get(key) != b["fields"].get(key):
            issues.append(f"两版的{desc}不一致。")
    for i, (left, right) in enumerate(zip(a["questions"], b["questions"]), 1):
        for key, desc in QUESTION_FIELDS.items():
            if left.get(key) != right.get(key):
                issues.append(f"第 {i} 题的{desc}不一致（学生版第 {left['page']} 页，"
                              f"解析版第 {right['page']} 页）。")

def inspect(base, pdf_path, expected, details, issues, warnings, record=None):
    if expected and base.with_suffix(".pending").exists():
        raise ValueError("最近一次导出未完成，请重新导出后再检查。")
    texlog = read(base.with_name(base.name + ".log"))
    output_line = re.search(r"^MATHCRAFT-OUTPUT: (blank|full)\s*$", texlog, re.M)
    if not output_line or "Output written on " not in texlog:
        raise ValueError("没有成功编译的版本记录，请先用 XeLaTeX 重新编译。")
    edition = output_line[1]
    if expected and expected != edition:
        raise ValueError("文件名与编译日志记录的版本不一致。")
    mode_line = re.search(r"^MATHCRAFT-MODE: (\w+)", texlog, re.M)
    mode = mode_line[1] if mode_line else "book"
    mistake_book = mode == "practice" and "MATHCRAFT-MISTAKE-BOOK: true" in texlog.splitlines()
    answer_color = 0x000000 if mistake_book else 0xff0000
    label = "学生版" if edition == "blank" else "解析版"
    undefined = False
    for line in texlog.splitlines():
        if re.match(r"^LaTeX Warning: (?:Reference|Hyper reference) .*\bundefined\b", line):
            undefined = True
            issues.append(label + "  存在未定义的交叉引用  " + line[:140])
            continue
        if line.startswith("LaTeX Warning: There were undefined references."):
            if not undefined:
                issues.append(label + "  存在未定义的交叉引用，请检查编译日志。")
            continue
        if re.search(r"Overfull \\[hv]box|Missing character:|Question too tall|^! |"
                     r"^LaTeX Font Warning:|^Package (?:MathCraft-\S+|fancyhdr|hyperref) Warning:"
                     r"|^LaTeX Warning:.*(?:undefined|multiply defined)", line):
            target = issues if line.startswith((
                "!", "Missing character:", "Package MathCraft-space Warning: Question too tall"
            )) else warnings
            target.append(label + "  " + line.strip()[:140])
    if pdf is None:
        raise RuntimeError("未找到 PyMuPDF，无法检查 PDF。请安装 pymupdf。")
    with pdf.open(pdf_path) as doc:
        student_bar = ()
        if record:
            if (record["fields"]["mode"] != mode
                    or (record["fields"]["mistakeBook"] == "yes") != mistake_book):
                issues.append(label + "  文档模式与编译记录不符。")
            student_bar = check_front(doc[0], record, label, issues, warnings)
        toc = doc.get_toc()
        first = check_toc(doc, toc, base, texlog, issues) if toc or mode == "book" else 1
        pages = set(map(int, re.findall(r"^MATHCRAFT-MAP: (\d+)", texlog, re.M)))
        regions, heading_ends, stems = question_regions(doc, texlog)
        headings = [""] * len(stems)
        # The outline level of a chapter depends on whether a part precedes it.
        # Hyperref destination names are stable in both layouts.
        outline = doc.get_toc(simple=False)
        topics = re.findall(r"^MATHCRAFT-TOPIC: (\d+)", texlog, re.M)
        if topics:
            entries = [(t, p) for _, t, p, dest in outline
                       if (dest.get("nameddest") or "").startswith("mathcraft.topic.")]
            if topics != [f"{i+1:02}" for i in range(len(entries))]:
                issues.append(label + "  请核对专题编号和书签数量。")
            for num, (title, page) in zip(topics, entries):
                tag = "专题" + num
                if not compact(title).startswith(tag) or tag not in compact(doc[page-1].get_text()):
                    issues.append(f"{label}  专题 {num} 的书签与纸面题头不一致。")
        parts = {p for _, _, p, dest in outline if (dest.get("nameddest") or "").startswith("part.")}
        chapters = [(p, t) for _, t, p, dest in outline
                    if (dest.get("nameddest") or "").startswith("chapter.")]
        if mode != "book":
            # 讲义标题是根书签。短文档也可从第一题开始，没有章或封面。
            first, chapters = 1, []
            # 即使没有纸面目录，也可用标题实际落页检查跨页后的书签。
            section_pages = {key: int(p) for p, key in re.findall(
                r"\}\{(\d+)\}\{((?:sub)?section\.(?:topic\.)?[\d.]+)\}", read(base.with_name(base.name + ".aux")))}
            for _, title, page, target in outline:
                key = target.get("nameddest")
                if key in section_pages and section_pages[key] != page:
                    issues.append(f"{label}  书签「{title}」没有跳到标题所在页。")
        elif not chapters:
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
            if mode != "book" or k in regions or "例题" in body:
                lines = [line for block in pg.get_text("dict")["blocks"] for line in block.get("lines", [])]
                spans = [sp for line in lines for sp in line["spans"]
                         if 62 < sp["bbox"][1] < pg.rect.height - 62]
                count, answer_ids = check_slots(pg, spans, edition == "blank", loc, issues, answer_color)
                slots += count
                for index, lo, hi in regions.get(k, []):
                    heading_end = heading_ends.get(index, (0, 0))
                    for sp in spans:
                        y = (sp["bbox"][1] + sp["bbox"][3]) / 2
                        if id(sp) in answer_ids or not lo <= y < hi:
                            continue
                        text = sp["text"].replace(" ", "")
                        # Keep the number in the stem whether it precedes a header or the question.
                        if (k, y) < heading_end and (stems[index] or not re.fullmatch(r"\d+[.．]", text)):
                            headings[index] += text
                        else:
                            stems[index] += text
                if re.search(r"(?m)^解\s*(?:因此，?)?(?:应(?:该)?)?选\s*[(（]?\s*[A-D]\s*[)）]?[。．.，,]", body):
                    issues.append(loc + "检查与题干括号重复的答案行。")
            if not blocks:
                warnings.append(loc + "未提取到正文，检查空白页或整页插图。")
                continue
            if k in pages:
                node_count += check_map(pg, loc, issues)
            summaries += body.count("方法总结")
            tail = compact(max(blocks, key=lambda b: b[3])[4])
            if re.fullmatch(r"解(?:因此，?)?(?:应(?:该)?)?选[(（]?[A-D][)）]?[。．.]?", tail):
                warnings.append(loc + "页末短答案与后续解析可能分离。")
            if tail in ("解", "证明", "分析", "方法总结", "解题思路") or (
                len(tail) < 35 and re.match(r"^(?:题型[一二三四五六七八九十]|"
                  r"（[一二三四五六七八九十]+）|[一二三四五六七八九十]+、|考核知识要点讲解|常考题型及其解题方法)", tail)
            ):
                warnings.append(loc + "检查页末孤立标题或标签 " + tail[:28])
            if edition == "blank":
                check_student_text(body, loc, issues, warnings)
            if mode == "practice":
                # 题号独占版心左端的数字字形，避开解答中的缩进列表。
                for line in lines:
                    if not line["spans"]:
                        continue
                    sp = line["spans"][0]
                    if (abs(sp["bbox"][0] - 56.7) < 1 and
                            re.fullmatch(r"\d+[.．]", sp["text"].strip())):
                        numbers.append(sp["text"].strip()[:-1])
                if edition == "blank" and re.search(r"(?m)^(?:评注|解题思路|方法总结)", body):
                    warnings.append(loc + "习题学生版疑似包含提示。")
                continue
            if mode == "handout":
                numbers.extend(re.findall(r"(?m)^例题\s*(\d+)", body))
                continue
            for num, ex in re.findall(r"例题\s*(\d+)\s*[.．]\s*(\d+)", body):
                if int(ex) != len(seq) + 1 or (seq and seq[0] != num):
                    issues.append(loc + f"核对例题编号 {num}.{ex}")
                seq.append(num)
                numbers.append((chapter, num, ex))
        if mode != "book":
            printed = re.findall(r"^MATHCRAFT-QUESTION:\s*(\S+)", texlog, re.M)
            if numbers != printed or printed != [str(i + 1) for i in range(len(printed))]:
                issues.append(label + "  请核对连续题号与实际排版数量。")
        slot_ids = re.findall(r"^HANDOUT-SLOT:\s*(\S+)", texlog, re.M)
        if slots != len(slot_ids):
            issues.append(f"{label}  选择题括号识别到 {slots} 处，排版记录为 {len(slot_ids)} 处。")
        expected = sum(map(int, re.findall(r"MAP-MEASURE:\s*nodes=(\d+)", texlog)))
        if node_count != expected:
            issues.append(label + f"  导图识别到 {node_count} 个节点，日志记录 {expected} 个。")
        chapter_count = f"{len(chapters)} 章，" if mode == "book" else ""
        if topics:
            chapter_count = f"{len(topics)} 个专题，"
        kind = "习题" if mode == "practice" else "例题"
        details.append(f"{label} ({mode})  {len(doc)} 页，{chapter_count}{len(numbers)} 道{kind}，{slots} 个选择题答题位置，"
                       f"{len(toc)} 个书签，{len(pages)} 幅导图，{node_count} 个节点，"
                       f"{summaries} 处方法总结。")
        if record:
            check_question_fields(stems, headings, record, label, issues, warnings)
            check_solution_marks(doc, regions, record, label, warnings)
            if mode == "practice" and record["count"] != len(numbers):
                issues.append(label + "  印刷题号数量与编译记录不符。")
        return (numbers, [(level, title) for level, title, _ in toc], summaries, slot_ids, mode), stems, student_bar

def run(job, editions):
    results, records = {}, {}
    details, issues, warnings, incomplete = [], [], [], []
    if len(editions) == 2:
        editions = ["blank", "full"]
    for ed in editions or [None]:
        base = OUTPUT / "build" / job / ed / "document" if ed else ROOT / job
        pdf_path = (OUTPUT / ed if ed else ROOT) / (job + ".pdf")
        try:
            if ed:
                records[ed] = load_record(job, ed, base, pdf_path, issues)
            results[ed] = inspect(base, pdf_path, ed, details, issues, warnings, records.get(ed))
        except Exception as exc:
            incomplete.append(f"{pdf_path.relative_to(ROOT)}  {exc}")
    if results.get("blank") and results.get("full"):
        blank, blank_stems, blank_bar = results["blank"]
        full, full_stems, full_bar = results["full"]
        compare_records(records["blank"], records["full"], details, issues)
        for a, b, field in zip(blank_bar, full_bar, ("学生姓名", "收录时间", "首页题数")):
            if a != b:
                issues.append(f"两版 PDF 首页的{field}不一致。")
        for a, b, label in zip(blank, full,
                              ["题号或顺序", "目录书签", "方法总结数量", "选择题答题位置或题号", "文档模式"]):
            if a != b:
                issues.append("两版的" + label + "不一致。")
        for edition, info, stems in (("学生版", blank, blank_stems), ("解析版", full, full_stems)):
            if len(stems) < len(info[0]) or any(not s for s in stems):
                issues.append(edition + "  题干提取不完整，请用当前模板重新编译并核对日志。")
        if len(blank_stems) != len(full_stems):
            issues.append("两版的题干数量不一致。")
        for i, (a, b) in enumerate(zip(blank_stems, full_stems), 1):
            if a != b:
                p = records["blank"]["questions"][i-1]["page"]
                q = records["full"]["questions"][i-1]["page"]
                issues.append(f"第 {i} 题的 PDF 文字有差异（学生版第 {p} 页，解析版第 {q} 页）。")
    name = job if editions else f"{job}-preview"
    if len(editions) == 1:
        path = OUTPUT / "build" / job / editions[0] / "check.txt"
    else:
        path = OUTPUT / "build" / (name + "-check.txt")
    path.parent.mkdir(parents=True, exist_ok=True)
    status = ("未完成" if incomplete else "有错误" if issues else "待复核" if warnings else "检查通过")
    scope = {"blank": "仅学生版", "full": "仅解析版"}.get(editions[0], "") if len(editions)==1 else (
        "双版本完整检查" if editions else "预览检查")
    stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    text = [f"MathCraft   {name}   {scope}   {status}", stamp, "", *details, "",
            f"错误 {len(issues)} 项   警告 {len(warnings)} 项   未完成 {len(incomplete)} 项"]
    for tag, messages in [("错误", issues), ("警告", warnings), ("未完成", incomplete)]:
        text.extend(f"[{tag}] {message}" for message in messages)
    text += ["", "页码按 PDF 实际页数计算。请人工复核图形、复杂公式及解答的数学正确性。"]
    path.write_text("\n".join(text) + "\n", encoding="utf-8-sig")
    print(f"{scope}   {status}   {path}")
    return 2 if incomplete else int(bool(issues))
if __name__ == "__main__":
    arg = sys.argv[1] if len(sys.argv) > 1 else JOB_NAME
    job = arg[:-4] if arg.lower().endswith(".tex") else arg
    # Preserve the old "handout" alias unless it names an actual document.
    if arg == "handout" and not (ROOT / "handout.tex").is_file():
        job = JOB_NAME
    editions = sys.argv[2:] or (["blank", "full"] if len(sys.argv) > 1 else [])
    if editions == ["preview"]:
        editions = []
    if (len(set(editions)) != len(editions) or not job or job in (".", "..") or re.search(r"[/\\:]", job)
            or set(editions) - {"blank", "full"}):
        sys.exit("Usage: MathCraft-check.py [NAME[.tex] [preview | blank | full]]")
    sys.exit(run(job, editions))
