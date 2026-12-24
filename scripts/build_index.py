"""학회·연도별 main 트랙 논문 목록을 공식 출처에서 모아 data/index/{venue}_{year}.json 으로 저장한다."""
import html, json, re, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

OUT = Path(__file__).resolve().parent.parent / "data/index"
UA = {"User-Agent": "Mozilla/5.0 (conference-format-stats; academic use)"}


def get(url, tries=4):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=90) as r:
                return r.read().decode("utf-8", "replace")
        except Exception:
            if i == tries - 1:
                raise
            time.sleep(2 * 2 ** i)


def clean(s):
    return re.sub(r"\s+", " ", html.unescape(html.unescape(re.sub(r"<[^>]+>", "", s)))).strip()


def pmlr(vol):
    out, h = [], get(f"https://proceedings.mlr.press/v{vol}/")
    for sec in re.split(r"(?=<h3)", h):
        m = re.match(r"<h3[^>]*>(.*?)</h3>", sec, re.S)
        name = clean(m.group(1)) if m else ""
        for p in sec.split('<div class="paper">')[1:]:
            t = clean(re.search(r'class="title">(.*?)</p>', p, re.S).group(1))
            pdf = re.search(r'href="([^"]+\.pdf)"[^>]*>Download PDF', p)
            u = re.search(r'href="([^"]+\.html)">abs', p)
            if not pdf or re.search(r"preface|open problem", t + name, re.I) or t.startswith("Position:"):
                continue
            out.append(dict(title=t, pdf=pdf.group(1), url=u and u.group(1), sub=name))
    return out


def nips_like(host, year):
    out, h = [], get(f"https://{host}/paper_files/paper/{year}")
    main = re.search(r'href="(/paper_files/paper/%d/vol\d+-main-conference)"' % year, h)
    if main:  # 2025년부터는 본 학회 목록이 별도 권(vol)으로 나뉜다
        h = get(f"https://{host}{main.group(1)}")
    for li in re.findall(r"<li[^>]*>.*?</li>", h, re.S):
        m = re.search(r'href="(/paper_files/paper/\d+/hash/([0-9a-f]+)-Abstract(-Conference)?\.html)"[^>]*>(.*?)</a>', li, re.S)
        if not m or re.search(r"Datasets_and_Benchmarks|Position|Creative", li[:400]):
            continue
        suf = "-Paper-Conference.pdf" if m.group(3) else "-Paper.pdf"
        out.append(dict(title=clean(m.group(4)), url=f"https://{host}{m.group(1)}",
                        pdf=f"https://{host}/paper_files/paper/{year}/file/{m.group(2)}{suf}"))
    return out


def cvf(name):
    h = get(f"https://openaccess.thecvf.com/{name}?day=all")
    if "ptitle" not in h:
        h = get(f"https://openaccess.thecvf.com/{name}")
    out = []
    for b in h.split('class="ptitle"')[1:]:
        a = re.search(r'<a href="([^"]+)">(.*?)</a>', b, re.S)
        p = re.search(r'href="(/content[^"]+/papers/[^"]+\.pdf)"', b)
        if a and p:
            out.append(dict(title=clean(a.group(2)), url="https://openaccess.thecvf.com" + a.group(1),
                            pdf="https://openaccess.thecvf.com" + p.group(1)))
    return out


def ecva(year):
    h = get("https://www.ecva.net/papers.php")
    out = []
    for b in h.split('class="ptitle"')[1:]:
        a = re.search(r"<a href=([^>]+)>(.*?)</a>", b, re.S)
        p = re.search(r"href='(papers/eccv_%d/[^']+?(?<!supp)\.pdf)'" % year, b)
        if a and p:
            out.append(dict(title=clean(a.group(2)), url="https://www.ecva.net/" + a.group(1).strip("\"'"),
                            pdf="https://www.ecva.net/" + p.group(1)))
    return out


def virtual(host, slug, want):
    """want: sourceurl 의 정규식(main 트랙만)."""
    seen, out = set(), []
    for x in json.loads(get(f"https://{host}/static/virtual/data/{slug}-orals-posters.json"))["results"]:
        k = x["name"].strip().lower()
        if x["eventtype"] != "Poster" or k in seen or not re.search(want, x.get("sourceurl") or ""):
            continue
        seen.add(k)
        kw = x.get("keywords") or []
        out.append(dict(title=clean(x["name"]), url=f"https://{host}{x.get('virtualsite_url') or '/virtual/%s/poster/%s' % (slug[-4:], x['id'])}",
                        pdf=x.get("paper_pdf_url") if str(x.get("paper_pdf_url")).endswith(".pdf") else None,
                        sub=x.get("topic") or (kw[0] if kw else None)))
    return out


def anthology(year, *vols):
    out = []
    for v in vols:
        h = get(f"https://aclanthology.org/volumes/{year}.{v}/")
        for m in re.finditer(r'<a class=align-middle href=/%d\.%s\.(\d+)/>(.*?)</a>' % (year, re.escape(v)), h, re.S):
            if m.group(1) != "0":
                i = f"{year}.{v}.{m.group(1)}"
                out.append(dict(title=clean(m.group(2)), url=f"https://aclanthology.org/{i}/",
                                pdf=f"https://aclanthology.org/{i}.pdf", sub=v.split("-")[-1]))
    return out


def isca(year):
    h, out = get(f"https://www.isca-archive.org/interspeech_{year}/"), []
    for sec in re.split(r"(?=<h4)", h)[1:]:
        s = clean(re.match(r"<h4[^>]*>(.*?)</h4>", sec, re.S).group(1))
        if re.search(r"keynote|show and tell|show & tell|survey talk|tutorial", s, re.I):
            continue
        for m in re.finditer(r'href="([a-z0-9_\-]+_interspeech)\.html">\s*<p>(.*?)(?:<br|</p>)', sec, re.S):
            b = f"https://www.isca-archive.org/interspeech_{year}/{m.group(1)}"
            out.append(dict(title=clean(m.group(2)), url=b + ".html", pdf=b + ".pdf", sub=s))
    return out


def miccai_pdf(year):
    b, out = f"https://papers.miccai.org/miccai-{year}/", []
    for it in get(b).split('class="posts-list-item"')[1:]:
        t, p = re.search(r"<b>(.*?)</b>", it, re.S), re.search(r'href="([^"]+_paper\.pdf)"', it)
        u = re.search(r'href="(/miccai-\d+/\d+-Paper\d+\.html)"', it)
        if t and p:
            out.append(dict(title=clean(t.group(1)), pdf=urllib.parse.urljoin(b, p.group(1)),
                            url=u and "https://papers.miccai.org" + u.group(1)))
    return out


def miccai_old(year):
    b = "https://conferences.miccai.org"
    h = get(f"{b}/{year}/papers/")
    seen = {}
    for u, t in re.findall(r'href="(/%d/papers/\d+-Paper\d+\.html)"[^>]*>(.*?)</a>' % year, h, re.S):
        if len(clean(t)) > 12 and u not in seen:
            seen[u] = dict(title=clean(t), url=b + u, pdf=None)
    return list(seen.values())


def crossref(filt, keep, path="works"):
    cur, out = "*", []
    while True:
        q = urllib.parse.urlencode(dict(filter=filt, rows=1000, cursor=cur, select="DOI,title,page,volume,issue"))
        m = json.loads(get(f"https://api.crossref.org/{path}?{q}"))["message"]
        for x in m["items"]:
            if x.get("title") and keep(x):
                pg = re.match(r"^(\d+)-(\d+)$", x.get("page") or "")
                out.append(dict(title=clean(x["title"][0]), url="https://doi.org/" + x["DOI"], pdf=None,
                                sub=x.get("issue"), pages=int(pg[2]) - int(pg[1]) + 1 if pg else None))
        if len(m["items"]) < 1000:
            return out
        cur = m["next-cursor"]
        time.sleep(1)


# 본 학회 기술 트랙이 실린 마지막 호. 그 뒤는 AISI·IAAI·EAAI 등 특별 트랙이다(누적 편수가 공식 채택 수와 맞는 지점).
MAIN_ISSUE = {2022: 10, 2023: 11, 2024: 18, 2025: 25, 2026: 43}


def aaai(year):
    vol = str(year - 1986)
    # 기술 트랙 본문 논문은 5쪽 이상이다. 초청·재수록·학생 초록(1~3쪽)을 거른다.
    def keep(x):
        t = x["title"][0]
        return x.get("volume") == vol and int(x.get("issue") or 99) <= MAIN_ISSUE[year] and not re.search(r"abstract reprint|student abstract|new faculty|emerging trends|journal track", t, re.I)
    r = crossref(f"from-pub-date:{year},until-pub-date:{year}-12-31", keep, "journals/2374-3468/works")
    return [x for x in r if (x["pages"] or 9) >= 6]


def icassp(year):
    # container-title 필터는 쉼표가 든 학회명을 받지 못해, 관련도순 결과에서 DOI 접두어로 고른다.
    pre, out = None, {}
    for off in range(0, 9000, 1000):
        q = urllib.parse.urlencode({
            "query.container-title": f"ICASSP {year} - {year} IEEE International Conference on Acoustics, Speech and Signal Processing (ICASSP)",
            "filter": f"prefix:10.1109,type:proceedings-article,from-pub-date:{year}-03,until-pub-date:{year}-07",
            "rows": 1000, "offset": off, "select": "DOI,title,page"})
        items = json.loads(get("https://api.crossref.org/works?" + q))["message"]["items"]
        pre = pre or next(x["DOI"].lower().rsplit(".", 1)[0] for x in items if "/icassp" in x["DOI"].lower())
        hit = [x for x in items if x["DOI"].lower().startswith(pre) and x.get("title")]
        for x in hit:
            pg = re.match(r"^(\d+)-(\d+)$", x.get("page") or "")
            n = int(pg[2]) - int(pg[1]) + 1 if pg else None
            if (n or 5) >= 4:
                out[x["DOI"]] = dict(title=clean(x["title"][0]), url="https://doi.org/" + x["DOI"], pdf=None, pages=n)
        if not hit:
            break
        time.sleep(1)
    return list(out.values())


J = {}
for y, v in zip(range(2022, 2027), (162, 202, 235, 267, 306)): J["ICML", y] = lambda v=v: pmlr(v)
for y, v in zip(range(2022, 2027), (178, 195, 247, 291, 336)): J["COLT", y] = lambda v=v: pmlr(v)
for y in range(2022, 2026): J["NeurIPS", y] = lambda y=y: nips_like("proceedings.neurips.cc", y)
J["NeurIPS", 2026] = lambda: virtual("neurips.cc", "neurips-2026", r"NeurIPS\.cc/2026/Conference$")
for y in (2022, 2023): J["ICLR", y] = lambda y=y: virtual("iclr.cc", f"iclr-{y}", r"")
for y in (2024, 2025, 2026): J["ICLR", y] = lambda y=y: nips_like("proceedings.iclr.cc", y)
for y in range(2022, 2027):
    J["CVPR", y] = lambda y=y: cvf(f"CVPR{y}")
    J["WACV", y] = lambda y=y: cvf(f"WACV{y}")
    J["INTERSPEECH", y] = lambda y=y: isca(y)
for y in (2023, 2025): J["ICCV", y] = lambda y=y: cvf(f"ICCV{y}")
for y in (2022, 2024): J["ECCV", y] = lambda y=y: ecva(y)
J["ECCV", 2026] = lambda: virtual("eccv.ecva.net", "eccv-2026", r"ECCV/2026/Conference$")
for y in (2022, 2023): J["MICCAI", y] = lambda y=y: miccai_old(y)
for y in (2024, 2025, 2026): J["MICCAI", y] = lambda y=y: miccai_pdf(y)
for y in range(2022, 2027): J["ACL", y] = lambda y=y: anthology(y, "acl-long", "acl-short")
for y in range(2022, 2027): J["EMNLP", y] = lambda y=y: anthology(y, "emnlp-main")
J["NAACL", 2022] = lambda: anthology(2022, "naacl-main")
for y in (2024, 2025): J["NAACL", y] = lambda y=y: anthology(y, "naacl-long", "naacl-short")
J["EACL", 2023] = lambda: anthology(2023, "eacl-main")
for y in (2024, 2026): J["EACL", y] = lambda y=y: anthology(y, "eacl-long", "eacl-short")
J["COLING", 2022] = lambda: anthology(2022, "coling-1")
J["COLING", 2024] = lambda: anthology(2024, "lrec-main")
J["COLING", 2025] = lambda: anthology(2025, "coling-main")
SLOW = [("AAAI", y) for y in range(2022, 2027)] + [("ICASSP", y) for y in range(2022, 2027)]
for v, y in SLOW: J[v, y] = (lambda y=y: aaai(y)) if v == "AAAI" else (lambda y=y: icassp(y))


def run(k):
    f = OUT / f"{k[0]}_{k[1]}.json"
    if f.exists() and "--force" not in sys.argv:
        return
    try:
        r = J[k]()
        for i, x in enumerate(r):
            x["id"] = f"{k[0]}{k[1]}-{i + 1:05d}"
        if r:
            f.write_text(json.dumps(r, ensure_ascii=False, indent=0))
        print(k, len(r), "pdf", sum(bool(x["pdf"]) for x in r), r[0]["title"][:50] if r else "EMPTY", flush=True)
    except Exception as e:
        print(k, "FAIL", repr(e)[:200], flush=True)


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fast = [k for k in J if k not in SLOW]
    # Crossref 는 동시 요청을 제한하므로 한 줄로, 나머지는 병렬로 받는다.
    with ThreadPoolExecutor(9) as ex:
        ex.submit(lambda: [run(k) for k in SLOW])
        list(ex.map(run, fast))
