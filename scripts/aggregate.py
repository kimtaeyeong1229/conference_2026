"""목록·파싱 결과·주기 자료를 합쳐 시트와 사이트가 쓰는 집계 파일을 만든다.
  data/papers/{학회}_{연도}.csv   논문별 수치      data/stats.json   학회·연도·주제별 통계
  data/cycles.json                투고·개최 주기   docs/data/*.json  사이트용"""
import csv, json, os, re, statistics as st, sys
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path
import numpy as np, yaml
import check_topics, sections
from topics import T, OTHER, classify, score
from venues import V, FIELDS, YEARS, load_rules, FIELD_EN

ROOT = Path(__file__).resolve().parent.parent
M = ["pages", "body_pages", "words", "sentences", "sections", "figures", "tables", "equations", "refs", "abstract_words"]
# arXiv 공개본 중 학회 양식이 아닌 확장판을 거르는 본문 쪽수 상한
# 부록 수치. 부록이 없는 논문은 비워 두고, 통계는 부록이 있는 논문만으로 낸다.
AM = ["app_pages", "app_sections", "app_words", "app_figures", "app_tables", "app_equations"]
CAP = {"ICASSP": 5, "IROS": 8, "AAAI": 10, "MICCAI": 11, "ICLR": 12, "NeurIPS": 12}
# 부록을 본문 PDF 와 따로 공개하는 학회(연도). 이때 부록 수치는 본문 PDF 에 남아 있는 것만 뜻한다.
SUPP = {"CVPR": [*YEARS], "ICCV": [*YEARS], "ECCV": [*YEARS], "WACV": [*YEARS], "MICCAI": [*YEARS], "NeurIPS": [2022]}
MON = {m: i + 1 for i, m in enumerate("Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split())}


def load():
    rows, meta = [], {}
    for v, fd, *_ in V:
        for y in YEARS:
            f = ROOT / f"data/index/{v}_{y}.json"
            if not f.exists(): continue
            idx = {x["id"]: x for x in json.loads(f.read_text())}
            m = meta[v, y] = dict(listed=len(idx), downloadable=sum(bool(x["pdf"]) for x in idx.values()), parsed=0, dropped=0,
                                  source="arXiv" if any(x.get("arxiv") for x in idx.values()) else "official")
            g = ROOT / os.environ.get("PARSED", "cache/parsed") / f"{v}{y}.jsonl"
            for l in open(g) if g.exists() else ():
                p = json.loads(l); x = idx.get(p["id"])
                if not x: continue
                m["parsed"] += 1
                r = dict(id=p["id"], venue=v, field=fd, year=y, title=x["title"], url=x.get("url") or x["pdf"], abstract=p.get("abstract") or "",
                         arxiv=x.get("arxiv") or "", track=x.get("sub") if fd == "NLP" else "")
                for k in M: r[k] = p.get(k)
                r["app"] = p.get("app") or 0
                for k in AM: r[k] = p.get(k) if r["app"] else None
                if r["app"] and (r["app_sections"] or 0) > min(26, 3 * r["app_pages"] + 3): r["app_sections"] = None      # 알고리즘 줄 번호 등을 제목으로 잘못 센 값(전체의 0.1% 미만)
                sections.attach(r, p)
                if not r["sections"] or r["sections"] < 2: r["sections"] = None
                if x.get("pages"): r["pages"] = x["pages"]           # Crossref 의 공식 쪽수
                bad = str(p.get("err", "")).startswith("broken") or (r["words"] or 0) < 700 or p.get("err") == "no-ref" \
                    or (v == "COLT" and (p.get("pages") or 0) <= 6) or (r["arxiv"] and (r["body_pages"] or 0) > CAP.get(v, 99))
                bad = bool(bad); r["ok"] = not bad
                m["dropped"] += bad
                rows.append(r)
    return rows, meta


def topics(rows):
    """규칙으로 확실한 논문을 골라 학습한 선형 분류기로 전체를 배정한다."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import SGDClassifier
    txt = [f"{r['title']} . {r['title']} . {r['abstract']}" for r in rows]
    vec = TfidfVectorizer(sublinear_tf=True, min_df=4, max_df=.4, ngram_range=(1, 2), stop_words="english", max_features=150000); X = vec.fit_transform(txt)
    lab, sure = [], []
    with ProcessPoolExecutor(int(os.environ.get("JOBS", 6))) as ex:      # 핵심어 규칙은 논문마다 독립이라 나눠서 계산한다
        sc = list(ex.map(score, [r[k] for r in rows for k in ("title", "abstract")], chunksize=400))
    for i, r in enumerate(rows):
        a, b = sc[2 * i], sc[2 * i + 1]
        s = sorted(((3 * a.get(c, 0) + b.get(c, 0), c) for c in {*a, *b}), reverse=True) + [(0, "etc"), (0, "etc")]
        lab.append(s[0][1]); sure.append(s[0][0] >= 3 and s[0][0] >= 1.5 * s[1][0])
    lab, sure = np.array(lab), np.array(sure)
    clf = SGDClassifier(loss="modified_huber", alpha=3e-5, class_weight="balanced", random_state=0, max_iter=30).fit(X[sure], lab[sure])
    pred = clf.predict(X)
    for r, p, l, s in zip(rows, pred, lab, sure): r["topic"] = str(l if s else p)
    print(f"topic: 규칙으로 확정 {sure.mean():.0%}, 나머지는 분류기")
    topics.model = vec, clf      # latest_map.py 가 같은 기준으로 배정할 때 쓴다
    return X


def summ(v):
    v = sorted(x for x in v if x is not None)
    if not v: return None
    q = lambda p: round(float(np.percentile(v, p)), 1)
    return dict(n=len(v), mean=round(st.mean(v), 1), median=q(50), p10=q(10), p25=q(25), p75=q(75), p90=q(90))


def appendix(rs):
    n = sum(r["app"] for r in rs)
    return dict(n=n, share=round(n / len(rs), 3), metrics={k: summ([r[k] for r in rs]) for k in AM} if n else {})


def stats(rows, meta):
    g = defaultdict(list)
    for r in rows:
        if r["ok"]: g[r["venue"], r["year"]].append(r)
    out = {}
    for (v, y), rs in g.items():
        t = defaultdict(list)
        for r in rs: t[r["topic"]].append(r)
        out.setdefault(v, {})[y] = dict(meta[v, y], used=len(rs), secs=sections.summary(rs), metrics={k: summ([r[k] for r in rs]) for k in M}, app=appendix(rs),
            hist={k: Counter(int(r[k]) for r in rs if r[k] is not None) for k in ("body_pages", "sections", "figures", "tables")},
            topics={c: dict(n=len(x), an=sum(r["app"] for r in x), **{k: (summ([r[k] for r in x]) or {}).get("median") for k in [*M, *AM]}) for c, x in sorted(t.items(), key=lambda i: -len(i[1]))})
    return out


def span(s, y):
    """'June 30 - July 3, 2026' → (시작, 끝). 부가 일정이 섞이면 첫 구간(본 학회)을 쓴다."""
    s = re.sub(r"\(.*?\)", "", s)
    m = re.search(r"([A-Z][a-z]{2})[a-z]*\.?\s*(\d+)(?:\s*[-–]\s*(?:([A-Z][a-z]{2})[a-z]*\.?\s*)?(\d+))?", s)
    a = date(y, MON[m[1]], int(m[2]))
    return a.isoformat(), (date(y, MON[m[3] or m[1]], int(m[4])) if m[4] else a).isoformat()


def cycles():
    out = {}
    for v, fd, f, full, sc, freq in V:
        rate = {x["year"]: x for x in yaml.safe_load(open(ROOT / f"data/cycles/rate_{f}.yml"))[0]["accept_rates"]}
        ed = []
        for c in yaml.safe_load(open(ROOT / f"data/cycles/{f}.yml"))[0]["confs"]:
            y = c["year"]
            if not 2022 <= y <= 2027: continue
            if v == "RSS" and y == 2022: c["timeline"] = [dict(deadline="2022-01-28", comment="")]      # 원자료가 비어 있어 논문 모집 안내의 날짜를 쓴다
            tl = [t for t in c["timeline"] if str(t.get("deadline")) != "TBD"]
            isc = lambda t: re.search("commit|fast track", t.get("comment", ""), re.I)
            sub = [t for t in tl if not isc(t)] or tl
            a, b = span(c["date"], y)
            r = rate.get(y, {})
            if "xiaohongshu" in str(r.get("source")): r = {}          # 공식 출처가 아닌 채택률은 쓰지 않는다
            ed.append(dict(year=y, start=a, end=b, date=c["date"], place=c["place"], link=c["link"], tz=c["timezone"],
                deadlines=[dict(date=str(t["deadline"])[:10], abstract=str(t.get("abstract_deadline") or "")[:10], note=t.get("comment", "")) for t in tl],
                submit=str(sub[-1]["deadline"])[:10], abstract=str(sub[-1].get("abstract_deadline") or "")[:10],
                rebuttal=str(tl[0].get("rebuttal_deadline") or "")[:10], decision=str(next((t["decision_deadline"] for t in tl if t.get("decision_deadline")), ""))[:10],
                submitted=r.get("submitted"), accepted=r.get("accepted"), rate=r.get("rate"), rate_source=r.get("source")))
        out[v] = dict(field=fd, full=full, score=sc, freq=freq, editions=ed)
    return out


def layout(rows, X):
    from sklearn.decomposition import TruncatedSVD
    from sklearn.preprocessing import normalize
    import umap
    Z = normalize(TruncatedSVD(80, random_state=0).fit_transform(X))
    # 최근접 이웃은 직접 정확히 구한다 (pynndescent 의 근사 탐색이 이 크기에서 numba 오류로 멈춘다)
    Z = Z.astype("float32"); k = 25; I, Q = [], []
    for a in range(0, len(Z), 1000):
        d = 1 - Z[a:a + 1000] @ Z.T
        d[np.arange(len(d)), np.arange(a, a + len(d))] = -1      # 자기 자신을 맨 앞에
        i = np.argpartition(d, k, axis=1)[:, :k]; e = np.take_along_axis(d, i, 1); o = np.argsort(e, axis=1)
        I.append(np.take_along_axis(i, o, 1)); Q.append(np.maximum(np.take_along_axis(e, o, 1), 0))
    knn = (np.vstack(I).astype("int32"), np.vstack(Q).astype("float32"))
    P = umap.UMAP(n_neighbors=k, min_dist=.12, metric="cosine", random_state=0, n_epochs=200, precomputed_knn=(*knn, None)).fit_transform(Z)
    lo, hi = np.percentile(P, .3, axis=0), np.percentile(P, 99.7, axis=0)
    return np.clip((P - lo) / (hi - lo), -.03, 1.03)


if __name__ == "__main__":
    rows, meta = load()
    X = topics(rows)
    S, C = stats(rows, meta), cycles()
    RU = load_rules(); (ROOT / "data/rules.json").write_text(json.dumps(RU, ensure_ascii=False, indent=1))
    (ROOT / "data/papers").mkdir(exist_ok=True)
    by = defaultdict(list)
    for r in rows:
        if r["ok"]: by[r["venue"], r["year"]].append(r)
    for (v, y), rs in by.items():
        with open(ROOT / f"data/papers/{v}_{y}.csv", "w", newline="") as f:
            w = csv.writer(f); w.writerow(["id", "title", "topic", "track", *M, *AM, *["w_" + c for c, _ in sections.S], "arxiv", "url"])
            for r in sorted(rs, key=lambda r: r["id"]): w.writerow([r["id"], r["title"], r["topic"], r["track"], *[r[k] for k in M], *[r[k] for k in AM], *[r["sw"].get(c) for c, _ in sections.S], r["arxiv"], r["url"]])
    (ROOT / "data/stats.json").write_text(json.dumps(S, ensure_ascii=False))
    (ROOT / "data/cycles.json").write_text(json.dumps(C, ensure_ascii=False, indent=1))
    D = ROOT / "docs/data"
    N, a = check_topics.measure(rows, False); a = round(a * 100)
    chk = dict(ko=f"ICML·ICLR·NeurIPS 2026 논문 {N:,}편을 학회가 붙인 공식 주제와 비교한 결과, 약 {a}%가 맞았습니다.",
               en=f"Checked against the official topics of {N:,} ICML, ICLR and NeurIPS 2026 papers, about {a}% matched.")
    tp = [dict(id=c, ko=k, en=e) for c, k, e, *_ in [*T, OTHER]]
    (D / "site.json").write_text(json.dumps(dict(fields=FIELDS, order=[v[0] for v in V], topics=tp, metrics=M, app_metrics=AM, supp=SUPP, field_en=FIELD_EN, cycles=C, stats=S, sectypes=[[c, k, sections.EN[c]] for c, k in sections.S], rules=RU,
        topic_check=chk, built=date.today().isoformat()), ensure_ascii=False, separators=(",", ":")))
    if "--no-map" not in sys.argv:
        i26 = [i for i, r in enumerate(rows) if r["year"] == 2026 and r["ok"]]
        R = [rows[i] for i in i26]; P = layout(R, X[i26])
        vi = {v[0]: i for i, v in enumerate(V)}; ti = {t["id"]: i for i, t in enumerate(tp)}
        order = np.random.RandomState(0).permutation(len(R))
        json.dump(dict(n=len(R), x=[int(P[i, 0] * 4095) for i in order], y=[int(P[i, 1] * 4095) for i in order],
                       v=[vi[R[i]["venue"]] for i in order], t=[ti[R[i]["topic"]] for i in order]), open(D / "map.json", "w"), separators=(",", ":"))
        json.dump([[R[i]["title"], R[i]["url"].replace("https://", ""), *[R[i][k] for k in M], *([R[i][k] for k in AM] if R[i]["app"] else [])] for i in order], open(D / "papers.json", "w"), ensure_ascii=False, separators=(",", ":"))
    for v in S: print(v, {y: (s["listed"], s["used"], s["dropped"]) for y, s in S[v].items()})
