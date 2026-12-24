"""2026년에 열리지 않은 학회의 가장 최근 회차 논문을 2026년 지도 위에 놓아 docs/data/latest_{학회}.json 으로 저장한다. 2026년 지도(map.json) 자체는 바꾸지 않는다.
위치: 내용이 가장 비슷한 2026년 논문 15편이 모여 있는 곳."""
import csv, json
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
import aggregate as A
from latest_abstracts import LATEST, OUT
from topics import OTHER, T, score

D = A.ROOT / "docs/data"


def assign(rows, vec, clf):
    """aggregate.topics 와 같은 규칙: 핵심어로 확실하면 그 주제, 아니면 분류기."""
    X = vec.transform([f"{r['title']} . {r['title']} . {r['abstract']}" for r in rows]); out = []
    for r, p in zip(rows, clf.predict(X)):
        a, b = score(r["title"]), score(r["abstract"])
        s = sorted(((3 * a.get(c, 0) + b.get(c, 0), c) for c in {*a, *b}), reverse=True) + [(0, "etc"), (0, "etc")]
        out.append(s[0][1] if s[0][0] >= 3 and s[0][0] >= 1.5 * s[1][0] else str(p))
    return X, out


def place(Z, Zb, B, k=15):
    out, rng = [], np.random.RandomState(0)
    for a in range(0, len(Z), 500):
        s = Z[a:a + 500] @ Zb.T; I = np.argpartition(-s, k, axis=1)[:, :k]
        for i, w in zip(I, np.take_along_axis(s, I, 1)):
            p, w = B[i], np.maximum(w, .01) ** 2
            d = np.hypot(*(p[:, None] - p[None]).transpose(2, 0, 1)); c = (d * w).sum(1).argmin()      # 이웃들의 한가운데에 있는 논문
            near = d[c] <= max(120, np.sort(d[c])[k // 3])                                              # 멀리 떨어진 이웃은 빼고 평균한다
            out.append(np.average(p[near], axis=0, weights=w[near]) + rng.normal(0, 14, 2))
    return np.array(out)


if __name__ == "__main__":
    rows, _ = A.load(); X = A.topics(rows); vec, clf = A.topics.model
    i26 = [i for i, r in enumerate(rows) if r["year"] == 2026 and r["ok"]]
    m, P = json.load(open(D / "map.json")), json.load(open(D / "papers.json"))
    order = np.random.RandomState(0).permutation(len(i26)); assert len(order) == m["n"]
    B = np.empty((m["n"], 2)); B[order] = np.c_[m["x"], m["y"]]
    assert all(rows[i26[o]]["title"] == p[0] for o, p in zip(order, P)), "map.json 과 논문 순서가 다르다"
    svd = TruncatedSVD(80, random_state=0); Zb = normalize(svd.fit_transform(X[i26])).astype("float32")
    # 검증: 2026년 논문 1,000편을 같은 방법으로 놓아 원래 자리와 비교한다(자기 자신은 뺀다)
    t = np.random.RandomState(1).choice(len(i26), 1000, replace=False); keep = np.setdiff1d(np.arange(len(i26)), t)
    e = np.hypot(*(place(Zb[t], Zb[keep], B[keep]) - B[t]).T); print("위치 오차(지도 폭 대비) 중앙값 %.1f%%, 75%% 지점 %.1f%%" % (np.median(e) / 40.96, np.percentile(e, 75) / 40.96))
    ti = {c: i for i, c in enumerate([*[x[0] for x in T], OTHER[0]])}
    for v, y in LATEST.items():
        idx, ab = json.loads((A.ROOT / f"data/index/{v}_{y}.json").read_text()), json.loads((OUT / f"{v}_{y}.json").read_text())
        done = {r["id"]: r for r in csv.DictReader(open(A.ROOT / f"data/papers/{v}_{y}.csv"))}      # 이미 분석한 표본
        R = [dict(title=x["title"], abstract=ab.get(x["id"], "")) for x in idx]; Xn, tp = assign(R, vec, clf)
        same = [tp[i] == done[x["id"]]["topic"] for i, x in enumerate(idx) if x["id"] in done]
        tp = [done[x["id"]]["topic"] if x["id"] in done else c for x, c in zip(idx, tp)]
        Q = place(normalize(svd.transform(Xn)).astype("float32"), Zb, B).round().astype(int)
        num = lambda s: float(s) if s and "." in s else int(s) if s else None
        json.dump(dict(year=y, x=Q[:, 0].tolist(), y=Q[:, 1].tolist(), t=[ti[c] for c in tp],
                       p=[[x["title"], (x.get("url") or x["pdf"]).replace("https://", ""), *([num(done[x["id"]][k]) for k in ("body_pages", "words")] if x["id"] in done else [])] for x in idx]),
                  open(D / f"latest_{v}.json", "w"), ensure_ascii=False, separators=(",", ":"))
        print(v, y, len(idx), "편, 초록 없음", sum(not r["abstract"] for r in R), f"/ 표본과 주제 일치 {np.mean(same):.0%} ({len(same)}편)")
