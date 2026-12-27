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
# New label styles may share a PDF text line with the start of the stem.
SECTION_NUMBER = r"\d+(?:[.．]\d+)?-\d+"
LABEL_NUMBER = rf"(?:{SECTION_NUMBER}|\d+(?:[.．]\d+)*)"
QUESTION_PREFIX = re.compile(
    rf"^(?:(?:例题?|练习|问题)\s*{LABEL_NUMBER}|【\s*例\s*{LABEL_NUMBER}\s*】"
    rf"|第\s*{LABEL_NUMBER}\s*题|[（(]\s*{LABEL_NUMBER}\s*[)）]|{SECTION_NUMBER}|{LABEL_NUMBER}[.．、])\s*"
)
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
        raw = QUESTION_PREFIX.sub("", line.strip(), count=1)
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
    # A divider may precede the first numbered chapter.
    offset = first - int(rows[0][0]) if rows else first - 1
    if [int(n) + offset for n, _ in rows] != [p for _, _, p in toc]:
        issues.append("目录项数量或目录页码与 PDF 书签不一致。")
    links = {}
    for i in range(first - 1):
        for a in doc[i].get_links():
            if "nameddest" in a:
                links[a["nameddest"]] = a.get("page", -1) + 1
    bad = [key for n, key in rows if links.get(key) != int(n) + offset]
    if bad:
        issues.append("目录链接缺失或目标页不符 " + ", ".join(bad[:8]))
    return first

def check_practice_toc(doc, outline, base, start, body, label, issues, details):
    """Page references in the contents are body folios, PDF targets are physical pages."""
    if not 1 <= start < body <= len(doc):
        raise ValueError(label + "  习题目录与正文起始页无效。")
    targets = {dest.get("nameddest"): page for _, _, page, dest in outline}
    if not any(targets.get(key) == start for key in ("mcnav.practicecontents.0", "mcnav.contents.0")):
        issues.append(label + "  目录书签缺失或目标页不符。")
    rows = re.findall(r"^\\contentsline\s*\{(?:chapter|section)\}.*\}\{(\d+)\}\{([^{}]+)\}%?\s*$",
                      read(base.with_name(base.name + ".toc")), re.M)
    if not rows:
        issues.append(label + "  目录没有章、节条目，请检查章节配置并重新编译。")
    links = {}
    for i in range(start - 1, body - 1):
        page = doc[i]
        for a in page.get_links():
            key = a.get("nameddest")
            if key:
                # 条目标题可换行，最右侧的独立链接是印刷页码。
                links.setdefault(key, []).append((i, a))
    for folio, key in rows:
        expected = body - 1 + int(folio)
        items = links.get(key, [])
        if (targets.get(key) != expected or len(items) < 2
                or any(a.get("page", -1) + 1 != expected for _, a in items)):
            issues.append(f"{label}  目录标题或页码链接与书签不符 {key}。")
            continue
        i, entry = max(items, key=lambda item: item[1]["from"].x0)
        if compact(doc[i].get_textbox(entry["from"] + (-1, -2, 1, 2))) != folio:
            issues.append(f"{label}  目录中的 {key} 应标为正文第 {folio} 页。")
    details.append(f"{label}  独立目录从 PDF 第 {start} 页开始，共 {len(rows)} 项，正文从第 {body} 页开始。")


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

def check_slots(pg, spans, blank, loc, issues, answer_color=0xff0000, width=0, right=None):
    """Find detached right-aligned parentheses without treating formulas as answers."""
    found = 0
    answer_ids = set()
    for op in spans:
        x, _, u, _ = op["bbox"]
        if op["text"].strip() != "(" or x < min(pg.rect.width * .72, pg.rect.width - 80 - width):
            continue
        line = [a for a in spans if abs(a["origin"][1] - op["origin"][1]) < 1.6]
        close = next((a for a in line if a["text"].strip() == ")"
                      and (3 if width else 15) < a["bbox"][0] - x < max(65, width + 16)), None)
        if not close:
            continue
        inside = [a for a in line if u - .5 <= a["bbox"][0] < close["bbox"][0] - .1]
        letters = compact("".join(a["text"] for a in inside))
        if letters and not re.fullmatch(r"[A-Z](?:[,，][A-Z])*", letters):
            continue
        found += 1
        if abs(close["bbox"][2] - (right if right is not None else pg.rect.width - 56.7)) > 1:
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

def check_labels(labels, headings, stems, heading_ends, record, mode, label, issues):
    """Verify optional question labels against the printed start of each question."""
    if len(labels) != len(stems):
        raise ValueError(label + "  自定义题号数量与题干位置记录不一致。")
    names = {"example": "例题", "exercise": "练习", "problem": "问题"}
    numbers = []
    for i, (style, kind, number) in enumerate(labels):
        expected = {"short": "例" + number, "standard": names[kind] + number,
                    "boxed": "【例" + number + "】", "ordinal": "第" + number + "题",
                    "number": number + ".", "section": number, "paren": "（" + number + "）"}[style]
        # A visible mistake heading is on the same line as the number.
        head = compact(headings[i] if i in heading_ends else stems[i])
        if not head.startswith(expected):
            issues.append(f"{label} 第 {i+1} 题的印刷题号与设置不符，期望 {expected}。")
        elif i in heading_ends:
            headings[i] = head[len(expected):]
            stems[i] = expected + stems[i]
        if record and (i >= record["count"] or record["questions"][i]["number"] != number):
            issues.append(f"{label} 第 {i+1} 题的编号与导出记录不一致。")
        if mode == "practice" or kind == "example":
            numbers.append(number)
    return numbers


def expected_question_numbers(record, texlog, count):
    """Derive the sequence from locations, independently of the printed labels."""
    if record:
        mode = record["fields"].get("practiceNumbering")
        if mode not in ("section", "chapter"):
            return [str(i + 1) for i in range(count)]
        stop = 3 if mode == "section" else 2
        groups = [q["location"].split(".")[1:stop] for q in record["questions"]]
    else:
        # Preview builds have no JSON record. Use the counters logged before each question.
        groups = re.findall(r"^MATHCRAFT-QUESTION-SECTION: (\d+)\.(\d+)$", texlog, re.M)
        if not groups:
            groups = [(c,) for c in re.findall(r"^MATHCRAFT-QUESTION-CHAPTER: (\d+)$", texlog, re.M)]
    result, previous, ordinal = [], None, 0
    for group in groups or [()] * count:
        ordinal = ordinal + 1 if group == previous else 1
        prefix = ".".join(n for n in group if n != "0") if len(group) == 2 else ""
        result.append(f"{prefix}-{ordinal}" if prefix else str(ordinal))
        previous = group
    return result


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
    "printStyle": "打印方式", "coverMode": "封面",
    "examYear": "考试年份", "practiceNumbering": "习题编号", "practiceToc": "习题目录",
    "solutions": "解析位置", "answerKey": "答案速查",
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

def check_front(doc, record, label, issues, warnings, body):
    page = doc[0]
    fields = record["fields"]
    page_text = compact(page.get_text())
    loc = label + " PDF 第 1 页  "
    for key in (() if fields.get("coverMode") == "none" else ("title", "subtitle")):
        value = readable(fields.get(key))
        if value is None:
            warnings.append(loc + HEADER_FIELDS[key] + "含公式或自定义命令，请人工核对。")
        elif value and value not in page_text:
            issues.append(loc + HEADER_FIELDS[key] + "与编译记录不符。")
    if fields.get("coverMode") == "workbook":
        year = readable(fields.get("examYear"))
        if year and year + "考研数学" not in page_text:
            issues.append(loc + "封面年份与编译记录不符。")
        if not all(t in page_text for t in ("姓名", "班级")):
            issues.append(loc + "习题册封面缺少姓名或班级。")
    if body > 1:
        if len(doc) < body:
            raise ValueError(loc + "习题册缺少正文。")
        page_text = compact(doc[body - 1].get_text())
        loc = f"{label} PDF 第 {body} 页  "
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
            if "spaceMin" not in q and ("bodyBottom" in record["fields"] or q["solution"] == "missing"):
                issues.append(loc + "未找到作答区，请检查题组内的留白设置。")
            if q["page"] != q["endPage"] and q.get("flowSplit") != "yes":
                issues.append(loc + "题干跨页，请调整分页。")
        if label == "解析版":
            if q["solution"] == "empty" or (q["solution"] == "missing" and q["grouped"] == "yes"):
                issues.append(loc + "解答缺失。")
            elif q["solution"] == "missing":
                warnings.append(loc + "题目未配对 solution，请确认是否需要解析。")
        if record["fields"]["mode"] == "practice":
            check_heading(headings[i-1], q, record, loc, issues, warnings)

def link_matches(doc, links, name, source, target):
    """Match actual positions as several destinations can share one page."""
    if not source or not target:
        return False
    for number, link in links.get(name, []):
        if number != source[0] or link.get("page", -1)+1 != target[0]:
            continue
        rect = link["from"]
        y = doc[number-1].rect.height - source[1]
        if not rect.y0-4 <= y <= rect.y1+4:
            continue
        point = link.get("to")
        if target[1] is not None and hasattr(point, "y") and min(abs(point.y-target[1]),
                                       abs(doc[target[0]-1].rect.height-point.y-target[1])) > 8:
            continue
        return True
    return False


def check_teaching(doc, outline, texlog, record, edition, issues, details):
    """Validate teacher-only destinations and each printed pair, including repeated numbers."""
    setup = re.search(r"^MATHCRAFT-TEACH: (inline|section|chapter|end) (yes|no)$", texlog, re.M)
    place, key = setup.groups() if setup else ("inline", "no")
    batches = [(title, page) for _, title, page, dest in outline
               if (dest.get("nameddest") or "").startswith("mcsol.batch.")]
    keys = [page for _, _, page, dest in outline
            if (dest.get("nameddest") or "").startswith("mcsol.key.")]
    marks, positions = {}, {}
    for tag in ("ORIGINAL", "SOLUTION", "KEY"):
        values = re.findall(rf"^MATHCRAFT-{tag}: (\d+) (\d+) (\d+)$", texlog, re.M)
        marks[tag] = [(int(i), int(p)) for i, p, _ in values]
        for i, p, y in values:
            positions[tag, int(i)] = (int(p), int(y) / 65536 * 72 / 72.27)
    links = {}
    for pg in doc:
        for link in pg.get_links():
            name = link.get("nameddest") or ""
            if name.startswith(("mc.q.", "mc.sol.")):
                links.setdefault(name, []).append((pg.number+1, link))

    answers, quick = marks["SOLUTION"], marks["KEY"]
    if edition == "blank":
        if batches or keys or answers or quick or links or marks["ORIGINAL"]:
            issues.append("学生版出现集中解析、答案速查或其跳转链接。")
        return False
    remote = place != "inline"
    if (answers or batches) and not remote or (quick or keys) and key == "no":
        issues.append("解析版出现未启用的集中解析或答案速查。")
    if any(not 1 <= p <= len(doc) for _, p in batches + answers + quick):
        issues.append("解析版集中解析或速查表页码越界。")
    if answers:
        title = {"section": "本节解析", "chapter": "本章解析", "end": "集中解析"}.get(place)
        if not batches or any(t != title or t not in compact(doc[p-1].get_text())
                              for t, p in batches if 1 <= p <= len(doc)):
            issues.append("集中解析书签与实际标题不符。")
    if quick and (len(keys) != 1 or not 1 <= keys[0] <= len(doc)
                  or "答案速查" not in compact(doc[keys[0]-1].get_text())):
        issues.append("答案速查书签缺失或目标不正确。")
    if record:
        questions = record["questions"]
        expected = [i for i, q in enumerate(questions, 1) if q["solution"] == "present"]
        if remote and [i for i, _ in answers] != expected:
            issues.append("集中解析存在漏题、重复或顺序错误。")
        if key == "yes" and [i for i, _ in quick] != list(range(1, len(questions)+1)):
            issues.append("答案速查表的题号与实际题目不一致。")
        if remote or key == "yes":
            if marks["ORIGINAL"] != [(i, q["page"]) for i, q in enumerate(questions, 1)]:
                issues.append("解析版的原题链接标记与题目记录不一致。")
        for tag in ("SOLUTION", "KEY"):
            for i, page in marks[tag]:
                if not 1 <= i <= len(questions):
                    issues.append(f"解析版第 {i} 条跳转记录找不到原题。")
                    continue
                q = questions[i-1]
                origin, dest = positions.get(("ORIGINAL", i)), positions.get((tag, i))
                if not link_matches(doc, links, f"mc.q.{i}", dest, origin):
                    issues.append(f"解析版第 {i} 题的返回链接缺失或目标错误（PDF 第 {page} 页）。")
                if tag == "SOLUTION" and q["grouped"] == "yes":
                    if not link_matches(doc, links, f"mc.sol.{i}", origin, dest):
                        issues.append(f"解析版第 {i} 题的题号未链接到对应解析。")
    if remote or key == "yes":
        layout = f"{len(batches)} 组集中解析，{len(answers)} 道解答" if remote else "逐题解析"
        details.append(f"解析版  {layout}，答案速查 {len(quick)} 条。")
    return remote


def check_solution_marks(doc, regions, record, label, warnings, inset):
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
                if inset < y < pg.rect.height-inset and sp["text"].strip() in {
                        "解", "分析", "参考答案", "解题思路", "解法一", "答案", "提示",
                        "注意", "易错提醒", "评注", "小结", "推广"}:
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

def check_print(doc, outline, texlog, label, issues, details):
    """Use the text block computed by geometry, including mirrored binding margins."""
    config = re.search(r"^MATHCRAFT-PRINT: (\w+) (\w+) (\w+) (\w+) (\w+)$", texlog, re.M)
    style, paper, sides, cover, source = config.groups() if config else (
        "color", "a4", "single", "default", "original")
    widths = re.search(r"^MATHCRAFT-TEXT: ([\d.]+) ([\d.]+) ([\d.]+) ([\d.]+)$", texlog, re.M)
    if config and not widths:
        raise ValueError(label + "  缺少版心尺寸记录。")
    left, even, width, top = (map(lambda s: float(s)*72/72.27, widths.groups()) if widths
                              else (56.7, 56.7, doc[0].rect.width-113.4, 72))
    duplex = sides == "double"
    if source == "set":
        sizes = {"a4": (210, 297), "b5": (176, 250)}
        w, h = sizes[paper]
        for i, page in enumerate(doc, 1):
            if abs(page.rect.width-w*72/25.4) > .3 or abs(page.rect.height-h*72/25.4) > .3:
                issues.append(f"{label} 第 {i} 页纸张尺寸不符，应为 {w} × {h} mm。")
        if duplex and abs(doc[0].rect.width-left-width-even) > .5:
            issues.append(label + "  双面装订版心没有按奇偶页镜像。")
        details.append(f"{label}  {paper.upper()}，{'双面' if duplex else '单面'}，"
                       f"版心宽 {width*25.4/72:.1f} 毫米。")
    versos = {int(p) for p in re.findall(r"^MATHCRAFT-VERSO: (\d+)", texlog, re.M)}
    for p in versos:
        if not duplex or not 1 <= p <= len(doc) or doc[p-1].get_text().strip() or doc[p-1].get_drawings():
            issues.append(f"{label}  双面打印预留的第 {p} 页含有内容或页码无效。")
    toc_pages = [p for _, _, p, d in outline if (d.get("nameddest") or "").startswith("mcnav.contents.")]
    index_pages = {d.get("nameddest").split(".")[1]: p for _, _, p, d in outline
                   if (d.get("nameddest") or "").startswith("mcidx.")}
    pattern = r"^MATHCRAFT-INDEX-(TARGET|ROW|PAGE): (\w+)\.(\d+) (\d+) (\d+)$"
    positions = {}
    rows = []
    for role, kind, i, p, y in re.findall(pattern, texlog, re.M):
        if (role, kind, i) in positions:
            issues.append(f"{label}  索引跳转标记重复 {role} {kind}.{i}。")
        positions[role, kind, i] = (int(p), int(y)/65536*72/72.27)
        if role == "TARGET":
            rows.append((kind, i))
    if toc_pages or index_pages or positions:
        targets = {}
        for pg in doc:
            for link in pg.get_links():
                name = link.get("nameddest") or ""
                if name == "mc.contents" or name.startswith("mc.idx."):
                    targets.setdefault(name, []).append((pg.number+1, link))
        toc_targets = {a.get("page", -1)+1 for _, a in targets.get("mc.contents", [])}
        if (toc_pages or toc_targets) and (len(toc_pages) != 1 or toc_targets != set(toc_pages)):
            issues.append(label + "  返回目录链接缺失或指向错误的页码。")
        titles = {"examples": "例题索引", "theorems": "定理索引", "equations": "公式索引"}
        if set(index_pages) != {kind for kind, _ in rows}:
            issues.append(label + "  索引类别与书签不一致。")
        row_ids = set(rows)
        if any((kind, i) not in row_ids for role, kind, i in positions):
            issues.append(label + "  索引条目缺少正文目标。")
        for kind, p in index_pages.items():
            if not 1 <= p <= len(doc) or titles.get(kind, "") not in compact(doc[p-1].get_text()):
                issues.append(label + "  索引标题与书签位置不符。")
            numbers = [int(i) for item, i in rows if item == kind]
            if numbers != list(range(1, len(numbers)+1)):
                issues.append(label + "  索引出现重复、缺号或错序。")
        # A PGF box can translate its contents after XeTeX saves their positions.
        # Match the actual PDF destination and the two printed index links.
        named = doc.resolve_names() if hasattr(doc, "resolve_names") else {}
        for kind, i in rows:
            name = f"mc.idx.{kind}.{i}"
            page = positions["TARGET", kind, i][0]
            destination = named.get(name, {})
            point = destination.get("to")
            if destination and destination.get("page", -1)+1 != page:
                issues.append(f"{label}  {name} 的 PDF 目标页与排版记录不符。")
            target = (page, point[1] if point else None)
            if (len(targets.get(name, [])) < 2 or
                    not all(link_matches(doc, targets, name, positions.get((role, kind, i)), target)
                            for role in ("ROW", "PAGE"))):
                issues.append(f"{label}  {titles.get(kind, kind)}第 {i} 条没有跳回对应内容。")
        if rows:
            details.append(f"{label}  核对了 {len(index_pages)} 类索引、{len(rows)} 个条目。")
    return style != "color", (left, even if duplex else left), width, min(62, top-9), versos, duplex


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
        start = re.search(r"^MATHCRAFT-WORKBOOK: (\d+) (\d+)$", texlog, re.M)
        body_first = int(start[1]) + 1 if start else 1
        ptoc = re.search(r"^MATHCRAFT-PRACTICE-TOC: (\d+)$", texlog, re.M)
        student_bar = ()
        if record:
            if (record["fields"]["mode"] != mode
                    or (record["fields"]["mistakeBook"] == "yes") != mistake_book):
                issues.append(label + "  文档模式与编译记录不符。")
            if (record["fields"].get("practiceToc") == "yes") != bool(ptoc):
                issues.append(label + "  习题目录与导出设置不符，请检查是否调用了 maketitle。")
            student_bar = check_front(doc, record, label, issues, warnings, body_first)
        outline = doc.get_toc(simple=False)
        mono, margins, text_width, inset, versos, duplex = check_print(
            doc, outline, texlog, label, issues, details)
        if mono:
            answer_color = 0x000000
        remote = check_teaching(doc, outline, texlog, record, edition, issues, details)
        toc = [(level, title, page) for level, title, page, dest in outline
               if not (dest.get("nameddest") or "").startswith(
                   ("mcsol.batch.", "mcsol.key.", "mcidx.", "mcnav."))]
        if mode == "practice" and ptoc:
            check_practice_toc(doc, outline, base, int(ptoc[1]), body_first, label, issues, details)
        else:
            first = check_toc(doc, toc, base, texlog, issues) if toc or mode == "book" else 1
        pages = set(map(int, re.findall(r"^MATHCRAFT-MAP: (\d+)", texlog, re.M)))
        regions, heading_ends, stems = question_regions(doc, texlog)
        headings = [""] * len(stems)
        labels = re.findall(r"^MATHCRAFT-LABEL: (\w+) (\w+) (\S+)", texlog, re.M)
        width = re.search(r"^MATHCRAFT-CHOICE-WIDTH: ([\d.]+)", texlog, re.M)
        slot_width = float(width[1]) * 72 / 72.27 if width else 0
        # The outline level of a chapter depends on whether a part precedes it.
        # Hyperref destination names are stable in both layouts.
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
            # 习题册封面不参与题号检查。正文印刷页码可能从 1 重新开始。
            first = body_first
            offset = first - int(start[2]) if start else 0
            chapters = []
            # 即使没有纸面目录，也可用标题实际落页检查跨页后的书签。
            section_pages = {key: int(p) + offset for p, key in re.findall(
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
            if k in parts or k in versos:
                continue
            if duplex and k-1 in parts and not pg.get_text().strip() and not pg.get_drawings():
                continue
            left = margins[(k-1) % 2]
            loc = f"{label} PDF 第 {k} 页  "
            # Ignore running heads and folios, including the compact print preset.
            blocks = [b for b in pg.get_text("blocks") if inset < b[1] < pg.rect.height - inset]
            body = "\n".join(b[4] for b in blocks)
            if mode != "book" or k in regions or "例题" in body:
                lines = [line for block in pg.get_text("dict")["blocks"] for line in block.get("lines", [])]
                spans = [sp for line in lines for sp in line["spans"]
                         if inset < sp["bbox"][1] < pg.rect.height - inset]
                count, answer_ids = check_slots(pg, spans, edition == "blank", loc, issues,
                                                answer_color, slot_width, left + text_width)
                slots += count
                for index, lo, hi in regions.get(k, []):
                    heading_end = heading_ends.get(index, (0, 0))
                    for sp in spans:
                        y = (sp["bbox"][1] + sp["bbox"][3]) / 2
                        if id(sp) in answer_ids or not lo <= y < hi:
                            continue
                        text = sp["text"].replace(" ", "")
                        # Keep the number in the stem whether it precedes a header or the question.
                        if (k, y) < heading_end and (labels or stems[index] or not re.fullmatch(r"\d+[.．]", text)):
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
                if mode == "practice" and re.search(r"(?m)^(?:评注|解题思路|方法总结)", body):
                    warnings.append(loc + "习题学生版疑似包含提示。")
            if labels:
                continue
            if mode == "practice":
                # 题号独占版心左端的数字字形，避开解答中的缩进列表。
                for line in lines:
                    if not line["spans"]:
                        continue
                    sp = line["spans"][0]
                    if (abs(sp["bbox"][0] - left) < 1 and
                            re.fullmatch(r"\d+[.．]", sp["text"].strip())):
                        numbers.append(sp["text"].strip()[:-1])
                continue
            if mode == "handout":
                numbers.extend(re.findall(r"(?m)^例题\s*(\d+)", body))
                continue
            for num, ex in re.findall(r"例题\s*(\d+)\s*[.．]\s*(\d+)", body):
                if int(ex) != len(seq) + 1 or (seq and seq[0] != num):
                    issues.append(loc + f"核对例题编号 {num}.{ex}")
                seq.append(num)
                numbers.append((chapter, num, ex))
        if labels:
            numbers = check_labels(labels, headings, stems, heading_ends, record, mode, label, issues)
        if mode != "book":
            printed = re.findall(r"^MATHCRAFT-QUESTION:\s*(\S+)", texlog, re.M)
            expected_numbers = expected_question_numbers(record, texlog, len(printed))
            if numbers != printed or printed != expected_numbers:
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
                       f"{len(outline)} 个书签，{len(pages)} 幅导图，{node_count} 个节点，"
                       f"{summaries} 处方法总结。")
        if record:
            check_question_fields(stems, headings, record, label, issues, warnings)
            if not remote:
                check_solution_marks(doc, regions, record, label, warnings, inset)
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
