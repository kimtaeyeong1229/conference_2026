"""PDF 한 편에서 포맷 통계를 뽑는다.  parse_pdf.py [--limit N] : 받은 PDF 중 아직 처리하지 않은 것을 모두 처리한다.

본문 = 첫 쪽부터 References 제목(그 앞에 Appendix 제목이 있으면 그 제목) 앞까지. 부록 = Appendix 제목이나 참고문헌 뒤의 새 제목부터 끝까지(체크리스트 제외). 단어·문장은 문단 글만 센다(표 안의 글자, 그림 속 글자, 캡션, 수식, 제목 줄은 뺀다)."""
import json, os, re, sys, time
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / os.environ.get("PARSED", "cache/parsed")
CAP = re.compile(r"^(Figure|FIGURE|Fig\.?|FIG\.?|Table|TABLE|Tab\.)\s*([A-Z]?\.?\d+)\s*[:.|]")
REF = re.compile(r"^(?:\d+\.?\s*|[IVX]+\.\s*|[A-Z]\.\s*)?((bibliographical )?references|bibliography|references and notes)$", re.I)
REF1 = re.compile(r"^(?:\d+\.?\s*|[IVX]+\.\s*)?reference$", re.I)  # 단수형은 표 머리글일 수 있어 다른 후보가 없을 때만, 굵거나 대문자인 줄만
CAPR = re.compile(r"^TABLE\s+([IVX]{1,5})\s*([:.]|$)")          # IEEE 양식의 표 번호: TABLE II
ROM = {n: i for i, n in enumerate("I II III IV V VI VII VIII IX X XI XII XIII XIV XV XVI XVII XVIII XIX XX".split(), 1)}
SKIP = re.compile(r"abstract|references|bibliography|acknowledg|appendix|appendices|ethic|impact|contributions?$|disclosure|limitations$|"
                  r"reproducib|generative ai|checklist|supplement|code availab|data availab", re.I)
APX = re.compile(r"^(?:\d+\.?\s+|[IVX]+\.\s+)?(?:Technical |Online |Supplementary )?(?:Appendix|Appendices|Supplementa(?:ry|l)|Supplement)\b(?!.*\b(?:is|are|for (?:more|details|further)|we|see)\b).{0,80}$", re.I)
CHK = re.compile(r"^(?:[A-Z]\.?\s+|\d+\.?\s+)?(?:\w+ ){0,3}checklist\b.{0,20}$", re.I)
ABBR = re.compile(r"\b(et al|i\.e|e\.g|Figs?|Eqs?|Eqn|Secs?|Tabs?|Refs?|Alg|Thm|Prop|Def|App|vs|cf|resp|w\.r\.t|etc|approx|Dr|Mr|Ms|Prof|No|St|a\.k\.a|i\.i\.d|"
                  r"[A-Z])\.(?=\s)")


CVF = re.compile(r"This \w+(?: \w+)? paper is the Open Access version.*?IEEE Xplore\.?\s*\d{0,6}\s*")
FOOT = re.compile(r"(?:\b1 )?Published as a conference paper at ICLR \d{4}(?: \d+)?|\d\d ?(?:th|st|nd|rd) Conference on Neural Information Processing Systems \(NeurIPS \d{4}\)[^.]{0,30}\.?(?: \d+\b)?|"
                  r"Correspondence to:?.*?Copyright \d{4} by the author\(s\)\.?|Proceedings of the \d\d ?(?:th|st|nd|rd) International Conference on Machine.*?Copyright \d{4} by the author\(s\)\.?")
NOTE = re.compile(r"\s[*∗†‡§¶]+\s?(?:Equal|Co-|Corresponding|Project lead|These authors|Work (?:done|was)|Joint|Both authors|Contributed)|\s1(?!D\b)(?=[A-Z][A-Za-z]+[ ,])")


def clean_abstract(a):
    """초록에 섞인 학회 안내문, 저자 소속, 각주를 뺀다. 안내문이 문장 중간에 끼었으면 앞뒤를 잇고, 문장이 끝난 뒤면 거기서 끊는다."""
    a = CVF.sub(" ", a)
    m = FOOT.search(a)
    if m:
        pre = a[:m.start()]
        n = next((x for x in NOTE.finditer(pre) if x.start() > 150), None)
        if n: pre = pre[:n.start()]
        pre = pre.rstrip()
        rest = a[m.end():].strip()
        a = pre if re.search(r"[.!?)\]”\"]\d*$|https?://\S+$", pre) or not re.match(r"[a-z(]", rest) else pre + " " + rest
    return re.sub(r"\s+", " ", a).strip()


def lines_of(page):
    """[(글, 글꼴, 크기, bbox, 블록번호)]"""
    import fitz
    for bi, b in enumerate(page.get_text("dict", flags=fitz.TEXT_PRESERVE_LIGATURES | fitz.TEXT_DEHYPHENATE)["blocks"]):
        for l in b.get("lines", ()):
            if abs(l["dir"][0] - 1) > .01:
                continue
            sp = [s for s in l["spans"] if s["text"].strip()]
            if sp:
                al = [s for s in sp if re.search(r"[A-Za-z]", s["text"])] or sp
                m = max(al, key=lambda s: s["size"])
                yield "".join(s["text"] for s in l["spans"]).strip(), m["font"], round(m["size"], 1), l["bbox"], bi


def squash(t):
    return re.sub(r"[\s.]", "", t).lower()


def prose_of(b, pi):
    """블록이 문단 글이면 한 줄로 이은 글, 표·수식·캡션·저자 정보면 None"""
    txt = "\n".join(l[0] for l in b)
    if CAP.match(txt.replace("\n", " ")) or CAPR.match(b[0][0]): return None
    ws = re.findall(r"[A-Za-z][A-Za-z'’\-]*", txt)
    rows = {round(l[3][1]) for l in b}
    alpha = sum(c.isalpha() or c.isspace() for c in txt) / max(1, len(txt))
    if len(ws) < 8 or len(ws) / len(rows) < 3.5 or alpha < .7: return None
    low = sum(w.islower() for w in ws) / len(ws)
    if low < .5 or (pi == 0 and re.search(r"Open Access version|@|Copyright|Correspondence|arXiv:|Proceedings of|Equal contribution|licensed under", txt) and len(ws) < 90): return None
    return re.sub(r"\s+", " ", txt)


def appendix(pages, head, ref, pre, same, up):
    """부록의 쪽수, 최상위 섹션, 도식, 표, 번호 붙은 수식, 단어. 부록이 없으면 None."""
    hf, hs = head[0], head[1]
    bold = lambda l: bool(re.search(r"bold|Bd|Medi|CMBX|B$|Black|Heavy", l[1]))
    exact = lambda l: l[1] == hf and abs(l[2] - hs) <= .3 and (not same or (up(l[0]) and len(l[0]) < 90))
    strong = lambda l: exact(l) or (l[2] >= hs - 1.7 and (bold(l) or up(l[0])) and sum(c.isalpha() for c in l[0]) >= 1) or l[2] >= hs + 1.5
    def title(ls, i):      # '번호만 있는 줄 + 제목 줄'을 이어 붙인다
        t = ls[i][0].strip()
        if re.match(r"^(?:Appendix\s+)?[A-Z\d]{1,2}\.?$", t, re.I) and i + 1 < len(ls) and abs(ls[i + 1][3][1] - ls[i][3][1]) < 5: t += " " + ls[i + 1][0].strip()
        return re.sub(r"\s+", " ", t)
    state, reg, span = None, [], set()
    start = pre or ref
    for pi in range(start[0], len(pages)):
        ls = pages[pi]
        for i, l in enumerate(ls):
            if (pi, i) < (start[0], start[1]): continue
            t = l[0].strip()
            if pre and (pi, i) == (pre[0], pre[1]): state = "app"
            elif pre and ref and (pi, i) == (ref[0], ref[1]): state = None       # 참고문헌이 부록 뒤에 오는 양식
            elif (pi, i) == (ref[0], ref[1]) if ref else False: continue
            elif len(t) < 60 and CHK.match(t) and strong(l) and l[2] >= 9.5: state = "chk"
            elif state != "app":
                q = title(ls, i)
                if (APX.match(q) and strong(l)) or (re.match(r"^A[.:]?\s+[A-Z“\"][^,]{2,}", q) and strong(l) and len(q) < 100 and (exact(l) or bold(l))) \
                        or (exact(l) and not same and len(t) > 3 and len(re.findall(r"[A-Za-z]{3,}", t)) and not SKIP.search(t) and not REF.match(t) and not CHK.match(t)):
                    state = "app"
            if state == "app": reg.append((pi, i, l)); span.add(pi)
    if not reg: return None
    # 글자가 없는 그림 쪽도 센다: 부록이 시작한 쪽부터, 뒤이어 다른 부분이 없으면 마지막 쪽까지
    if state == "app": span |= set(range(max(reg[0][0], min(span)), len(pages)))
    figs, tabs, eqs, blocks, cand = set(), set(), set(), {}, []
    # 부록 첫 쪽의 제목보다 위에 놓인 그림·표도 부록의 것이다 (참고문헌 제목이 있는 쪽이면 그 뒤의 것만)
    p0, i0 = reg[0][:2]
    top = [] if pre else [(p0, i, l) for i, l in enumerate(pages[p0][:i0]) if not ref or (p0, i) > (ref[0], ref[1])]
    for pi, i, l in top + reg:
        ls, t = pages[pi], l[0]
        m = CAP.match(t)
        if not m and re.match(r"^(Figure|Fig\.?|Table|TABLE|Tab\.)\s*$", t) and i + 1 < len(ls): m = CAP.match(t + " " + ls[i + 1][0])
        if m: (figs if m.group(1)[0] in "Ff" else tabs).add(m.group(2))
        q = CAPR.match(t)
        if q and q.group(1) in ROM: tabs.add(str(ROM[q.group(1)]))
        if pi == p0 and i < i0: continue
        e = re.search(r"\(([A-Z]?\.?\d{1,3})\)\s*$", t)
        if e and l[3][2] > l[3][0] and len(re.findall(r"[A-Za-z]{4,}", t)) < 3: eqs.add(e.group(1))
        if strong(l): cand.append((pi, i, l, title(ls, i)))
        if not exact(l): blocks.setdefault((pi, l[4]), []).append(l)
    # 섹션: A, B, C … 순서로 이어지는 제목. 글자 번호가 없으면 이어지는 숫자 번호, 그것도 없으면 본문 섹션과 같은 글꼴의 제목 수
    n, exp = 0, "A"
    for pi, i, l, q in cand:
        m = re.match(r"^(?:(?:Supplementary\s+)?Appendix\s+)?([A-Z])(?:[.:]\s*|\s+|$)(?!\d)", q, re.I if q[:4].lower() in ("appe", "supp") else 0)
        if m and m.group(1).upper() == exp and len(q) < 160: n += 1; exp = chr(ord(exp) + 1)
    if not n:
        last = None
        for pi, i, l, q in cand:
            m = re.match(r"^(\d{1,2})\.?\s+[A-Z]", q)
            if m and exact(l) and (last is None or int(m[1]) == last + 1): last = int(m[1]); n += 1
    if n < 2:
        k, prev = 0, None
        for pi, i, l, q in cand:
            if not exact(l) or re.match(r"^[A-Z\d]{1,2}\.\d", q) or APX.match(q) and len(q) < 30: continue
            if not (prev and prev[0] == pi and 0 < l[3][1] - prev[1] < 1.6 * l[2]): k += 1
            prev = (pi, l[3][1])
        n = max(n, k, 1)
    if n == 1:      # IEEE 양식: 'APPENDIX' 아래의 기울임꼴 A. B. C. 소제목
        k = 0
        for pi, i, l in reg:
            m = re.match(r"^([A-Z])\.\s+[A-Z]", title(pages[pi], i))
            if m and ord(m[1]) == 65 + k and len(l[0]) < 90 and re.search(r"Ital|CMTI|Obli|Slan", l[1]): k += 1
        if k > 1: n = k
    words = 0
    for (pi, _), b in blocks.items():
        x = prose_of(b, pi)
        if x: words += len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", x))
    return dict(app_pages=len(span), app_sections=n, app_words=words, app_figures=len(figs), app_tables=len(tabs), app_equations=len(eqs))


def parse(path):
    import fitz
    fitz.TOOLS.mupdf_display_errors(False)
    d = fitz.open(path)
    pages = [list(lines_of(p)) for p in d]
    W = d[0].rect.width
    r = dict(pages=len(d))
    # 1) Introduction 제목 → 섹션 제목의 글꼴·크기·번호 유무
    head = None
    for pi, ls in enumerate(pages[:4]):
        for i, (t, f, s, bb, bi) in enumerate(ls):
            q = re.sub(r"^(\d+|i(?=i))", "", squash(t))
            if re.match(r"introduction($|and|to|:)", q) and len(t) < 60 and s >= 8:
                num = bool(re.match(r"^\s*(\d|I\b)", t)) or bool(i and re.match(r"^\s*(\d|I)\.?\s*$", ls[i - 1][0]) and abs(ls[i - 1][3][1] - bb[1]) < 4)
                head = (f, s, num, pi, i); break
        if head: break
    if not head:  # 첫 섹션 제목이 Introduction 이 아닌 논문(COLT 등): 굵거나 큰 '1. ...' 줄
        for pi, ls in enumerate(pages[:3]):
            for i, (t, f, s, bb, bi) in enumerate(ls):
                if re.match(r"^1\.?\s+[A-Z][A-Za-z].{2,70}$", t) and not t.endswith(".") and (s >= 11.5 or re.search(r"bold|Bd|Medi|CMBX|B$", f)):
                    head = (f, s, True, pi, i); break
            if head: break
    # 2) References 제목(두 번째 쪽 이후 첫 번째)
    ref = None
    for low in (8.5, 7.5):       # 작은 글자는 표 안의 말일 수 있어, 다른 후보가 없을 때만 굵거나 대문자인 줄을 인정한다
        for pi in range(1 if len(pages) > 2 else 0, len(pages)):
            for i, (t, f, s, bb, bi) in enumerate(pages[pi]):
                if len(t) < 30 and s >= low and (REF.match(t.strip()) or squash(re.sub(r"^\d+", "", t)) == "references") \
                        and (low > 8 or "REFERENCES" in t.replace(" ", "") or re.search(r"bold|Bd|Medi|CMBX|Black", f)):
                    ref = (pi, i, bb); break
            if ref: break
        if ref: break
    if not ref:
        for pi in range(1 if len(pages) > 2 else 0, len(pages)):
            for i, (t, f, s, bb, bi) in enumerate(pages[pi]):
                if REF1.match(t.strip()) and s >= 9 and (t.isupper() or re.search(r"bold|Bd|Medi|CMBX|B$", f)):
                    ref = (pi, i, bb); break
            if ref: break
    if not ref or not head:
        r["err"] = "no-ref" if not ref else "no-intro"
    up = lambda t: sum(c.isupper() for c in t) > .8 * max(1, sum(c.isalpha() for c in t))
    pre = None       # 참고문헌보다 앞에 오는 부록 제목
    if ref and head:
        for pi in range(max(2, head[3]), ref[0] + 1):
            for i, l in enumerate(pages[pi]):
                if pi == ref[0] and i >= ref[1]: break
                t = l[0].strip()
                if re.match(r"^(?:\d+\.?\s+|[IVX]+\.\s+)?(?:appendix|appendices)\b", t, re.I) and APX.match(t) and len(t) < 80 and l[1] == head[0] and abs(l[2] - head[1]) <= .3 and (up(t) or t[0].isupper() and len(t.split()) < 9 and not t.endswith((".", ","))):
                    pre = (pi, i, l[3]); break
            if pre: break
    end = pre or ref
    rp, ri = (end[0], end[1]) if end else (len(pages) - 1, 10 ** 6)
    top = end and not any(len(l[0].split()) > 5 for l in pages[rp][:ri])
    r["body_pages"] = rp + (0 if top else 1)
    # 3) 섹션·캡션·문단
    secs, figs, tabs, prose, eqs, afig, atab = [], set(), set(), [], set(), set(), set()
    cur = -1          # 지금 읽는 줄이 속한 섹션(secs 의 번호). -1 = 첫 섹션 앞(초록), None = 감사의 글 같은 부속 항목
    # IEEE 양식처럼 제목과 본문의 글꼴·크기가 같으면(작은 대문자 제목) 글꼴만으로 제목을 가를 수 없다 → 대문자 줄만 제목으로 본다
    same = False
    if head:
        nb_ = [len(l[0]) for ls in pages[:rp + 1] for l in ls if l[1] == head[0] and abs(l[2] - head[1]) <= .25]
        same = sum(nb_) > .3 * sum(len(l[0]) for ls in pages[:rp + 1] for l in ls)
    ishead = lambda l: bool(head) and l[1] == head[0] and abs(l[2] - head[1]) <= .25 and (not same or (up(l[0]) and len(l[0]) < 90))
    for pi, ls in enumerate(pages):
        body = pi < rp or pi == rp
        blocks = {}
        for i, l in enumerate(ls):
            t, f, s, bb, bi = l
            m = CAP.match(t)
            if not m and re.match(r"^(Figure|Fig\.?|Table|TABLE|Tab\.)\s*$", t) and i + 1 < len(ls):
                m = CAP.match(t + " " + ls[i + 1][0])
            if m:
                k = m.group(2)
                isf = m.group(1)[0] in "Ff"
                (afig if isf else atab).add(k)
                if body and k.isdigit(): (figs if isf else tabs).add(int(k))
            q = CAPR.match(t)
            if q and q.group(1) in ROM:
                atab.add(str(ROM[q.group(1)])); body and tabs.add(ROM[q.group(1)])
            if pi > rp or (pi == rp and i >= ri):
                continue
            if head and (pi, i) >= (head[3], head[4]) and ishead(l):
                tt = t
                if head[2] and not re.match(r"^\s*(\d+|[IVX]+)\b", t) and i and re.match(r"^\s*(\d+|[IVX]+)\.?\s*$", ls[i - 1][0]) and abs(ls[i - 1][3][1] - bb[1]) < 5:
                    tt = ls[i - 1][0].strip() + " " + t
                if head[2]:
                    if re.match(r"^\s*(\d{1,2}|[IVX]{1,4})\.?\s+[A-Z\d“\"'(]", tt) and not re.match(r"^\s*\d+\.\d", tt):
                        secs.append(re.sub(r"\s+", " ", tt)); cur = len(secs) - 1
                    elif SKIP.search(t): cur = None
                elif len(t) > 3 and not SKIP.search(t):
                    # 여러 줄 제목은 바로 이어지는 줄을 하나로 합친다
                    if secs and i and ls[i - 1][1] == f and abs(ls[i - 1][2] - s) < .25 and 0 < bb[1] - ls[i - 1][3][1] < 1.6 * s:
                        secs[-1] += " " + t
                    else:
                        secs.append(t); cur = len(secs) - 1
                elif SKIP.search(t): cur = None
            blocks.setdefault((bi, cur), []).append(l)
            e = re.search(r"\((\d{1,3})\)\s*$", t)
            if e and bb[2] > W * .4 and (len(re.findall(r"[A-Za-z]{4,}", t)) < 3 or "\\" in t):
                eqs.add(int(e.group(1)))
        for (_, sec), b in blocks.items():
            b = [l for l in b if not ishead(l)]
            if not b: continue
            txt = prose_of(b, pi)
            if txt: prose.append((sec, txt))
    # 번호가 있는 학회는 1부터 이어지는 번호만 인정한다
    if head and head[2]:
        exp, ok, own, last = 1, [], {}, -1     # own: 제목 후보 번호 → 인정한 섹션 번호
        for j, s in enumerate(secs):
            n = re.match(r"\s*(\d+|[IVX]+)", s).group(1)
            n = int(n) if n.isdigit() else {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7, "VIII": 8, "IX": 9, "X": 10}.get(n, 0)
            if n == exp:
                exp += 1
                if re.search(r"acknowledg|references", s, re.I): last = None
                else: ok.append(s); last = len(ok) - 1
            own[j] = last                       # 번호가 맞지 않는 후보의 글은 앞 섹션에 붙인다
        r["sections"] = len(ok); r["heads"] = ok
    elif head:
        r["sections"] = len(secs); r["heads"] = secs; own = {j: j for j in range(len(secs))}
    if head:
        sw = [0] * len(r["heads"])
        for sec, t in prose:
            k = own.get(sec, sec)
            if k is not None and k >= 0: sw[k] += len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", t))
        r["sec_words"] = sw
    text = ""
    for _, p in prose:
        text += (" " if text[-1:] not in ".?!:" else "\n") + p if text else p
    r["words"] = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", text))
    prot = ABBR.sub(lambda m: m.group(0)[:-1] + "∯", text.replace("\n", " ¶ "))
    sent = [x for x in re.split(r"(?<=[.?!])(?:[\])”\"’]*\d{0,2})\s+(?:¶\s+)?(?=[A-Z0-9“\"(\[•])", prot) if len(re.findall(r"[A-Za-z]{2,}", x)) >= 3]
    r["sentences"] = len(sent)
    # 실제로 나온 번호 k 가운데, 1~k 의 일정 비율 이상이 함께 나온 가장 큰 값
    cont = lambda s, q=.7: max((k for k in s if 0 < k < 400 and len(s & set(range(1, k + 1))) >= q * k), default=0)
    r["figures"], r["tables"], r["equations"] = cont(figs), cont(tabs), cont(eqs, .5)
    r["figures_all"], r["tables_all"] = max(len(afig), r["figures"]), max(len(atab), r["tables"])
    # 4) 초록
    if head:
        first = []
        for pi in range(head[3] + 1):
            for i, l in enumerate(pages[pi]):
                if (pi, i) >= (head[3], head[4]): break
                first.append(l[0])
        j = next((i for i, t in enumerate(first) if re.match(r"^abstract\b", squash(t)) or squash(t).startswith("abstract")), None)
        if j is not None:
            a = re.sub(r"^\s*A\s*B\s*S\s*T\s*R\s*A\s*C\s*T\s*[.:—\-]?", "", " ".join(first[j:]), flags=re.I)
            a = re.split(r"\b(?:Index Terms|Keywords?|CCS Concepts|Code\s*[—:-])", a)[0]
            a = clean_abstract(a)
            n = len(re.findall(r"[A-Za-z0-9][A-Za-z0-9'’\-]*", a))
            if 40 <= n <= 450: r["abstract_words"], r["abstract"] = n, a.strip()[:2500]
    # 5) 참고문헌 수: [n] 번호, 'n.' 번호, 없으면 내어쓰기(hanging indent) 줄 수
    if ref:
        rp, ri = ref[0], ref[1]
        rl, nb, nd = [], set(), set()
        for pi in range(rp, len(pages)):
            stop = False
            for i, l in enumerate(pages[pi]):
                if pi == rp and i <= ri: continue
                if re.match(r"^\s*(A|A\.|A\.?\s+[A-Z].*|Appendix.*|APPENDIX.*)$", l[0]) and len(l[0]) < 80 and head and l[2] >= head[1] - .3 \
                        and (l[1] == head[1 - 1] or l[2] >= 11.5):
                    stop = True; break
                if pi > rp and re.match(r"^\s*([A-Z]\.?\d?\s+[A-Z]|Appendix|APPENDIX|Supplement|NeurIPS Paper Checklist|Checklist)", l[0]) and l[2] >= (head[1] if head else 11) - .3:
                    stop = True; break
                rl.append((pi, l))
                m = re.match(r"^\s*\[(\d{1,3})\]", l[0]); m and nb.add(int(m[1]))
                m = re.match(r"^\s*(\d{1,3})\.(\s|$)", l[0]); m and nd.add(int(m[1]))
            if stop: break
        n = max(cont(nb), cont(nd))
        if n < 5:
            # 내어쓰기로 센 항목 수와 연도 표기로 센 항목 수. 내어쓰기가 없는 양식(AAAI)은 연도로 센다.
            cols = {}
            for pi, l in rl: cols.setdefault((pi, l[3][0] > W * .48), []).append(l)
            n = tot = 0
            for c in cols.values():
                x0 = sorted(l[3][0] for l in c)[len(c) // 20]
                n += sum(l[3][0] < x0 + 3 and len(l[0]) > 12 for l in c)
                tot += sum(len(l[0]) > 12 for l in c)
            txt = " ".join(l[0] for _, l in rl)
            yr = len(re.findall(r"[.,;)]\s\(?(?:19|20)\d\d[a-z]?\)?\.\s+[A-Z“\"0-9]", txt))
            if n > .6 * max(tot, 1) and yr >= 5: n = yr
        r["refs"] = n
        rl0 = pages[ref[0]][ref[1]]          # 서론 제목을 못 찾은 논문은 참고문헌 제목의 글꼴을 기준으로 삼는다
        if head or rl0[2] >= 9:
            a = appendix(pages, head or (rl0[1], rl0[2]), ref, pre, same, up)
            r["app"] = 1 if a else 0
            if a: r.update(a)
            if pre: r["app_first"] = 1
    return r


def job(a):
    out = []
    for p in a:
        try: x = parse(p)
        except Exception as e: x = dict(err="broken:" + repr(e)[:60])
        x["id"] = Path(p).stem
        out.append(x)
    return out


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    lim = int(sys.argv[sys.argv.index("--limit") + 1]) if "--limit" in sys.argv else 10 ** 9
    done = {json.loads(l)["id"] for f in OUT.glob("*.jsonl") for l in open(f)}
    done |= {"ACL2024-00843"}      # MuPDF 가 죽는 파일
    todo = [str(p) for b in ("papers/2026", "cache/sample") for p in (ROOT / b).glob("*/*.pdf") if p.stem not in done and (not os.environ.get("ONLY") or p.stem.startswith(tuple(os.environ["ONLY"].split(","))))][:lim]
    if "--per" in sys.argv:  # 점검용: 폴더마다 N편만
        k, seen = int(sys.argv[sys.argv.index("--per") + 1]), {}
        todo = [p for p in todo if seen.setdefault(Path(p).parent, []).append(p) or len(seen[Path(p).parent]) <= k]
    t0, n = time.time(), 0
    if "--isolate" in sys.argv:  # MuPDF가 죽는 파일이 있으면 파일마다 새 프로세스로 돌려 나머지를 살린다
        import subprocess
        from concurrent.futures import ThreadPoolExecutor
        code = "import sys,json;sys.path.insert(0,sys.argv[1]);import parse_pdf as m;print('\\n@@'+json.dumps(m.job([sys.argv[2]])[0],ensure_ascii=False))"
        def one(p):
            try:
                q = subprocess.run([sys.executable, "-c", code, str(ROOT / "scripts"), p], capture_output=True, text=True, timeout=180)
                if "\n@@" in q.stdout: return json.loads(q.stdout.rsplit("\n@@", 1)[1])
                return dict(err=f"crash:{q.returncode}", id=Path(p).stem, path=p)
            except subprocess.TimeoutExpired: return dict(err="timeout", id=Path(p).stem, path=p)
        with ThreadPoolExecutor(int(os.environ.get("JOBS", 5))) as ex:
            for x in ex.map(one, todo):
                n += 1
                if x.get("err"): print(x)
                if x.get("err", "").startswith(("crash", "timeout")): continue
                with open(OUT / (x["id"].rsplit("-", 1)[0] + ".jsonl"), "a") as f:
                    f.write(json.dumps(x, ensure_ascii=False) + "\n")
        print(f"parsed {n} in {time.time() - t0:.0f}s"); sys.exit()
    chunks = [todo[i:i + 8] for i in range(0, len(todo), 8)]
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 5))) as ex:
        for fu in as_completed([ex.submit(job, c) for c in chunks]):
            for x in fu.result():
                n += 1
                with open(OUT / (x["id"].rsplit("-", 1)[0] + ".jsonl"), "a") as f:
                    f.write(json.dumps(x, ensure_ascii=False) + "\n")
    print(f"parsed {n} in {time.time() - t0:.0f}s")
