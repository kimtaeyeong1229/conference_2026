"""섹션 제목을 유형으로 묶고 학회·연도별 구성을 계산한다."""
import re, unicodedata
from collections import Counter, defaultdict
import numpy as np

# (코드, 이름). 위에서부터 먼저 맞는 유형으로 정한다.
S = [("intro", "서론"), ("rel", "관련 연구"), ("pre", "배경·문제 정의"), ("meth", "방법·본론"), ("data", "데이터·벤치마크"), ("setup", "실험 설정"),
     ("exp", "실험·결과"), ("the", "이론 분석"), ("disc", "논의"), ("lim", "한계"), ("con", "결론")]
EN = dict(intro="Introduction", rel="Related work", pre="Background", meth="Method", data="Data & benchmark", setup="Experimental setup", exp="Experiments", the="Theory", disc="Discussion", lim="Limitations", con="Conclusion")
R = [("intro", r"^introduction|^intro$"), ("rel", r"related|prior work|previous work|literature"),
     ("lim", r"^limitations?\b(?!.*conclu)"), ("con", r"conclu|^summary|closing remarks|future (work|direction)|outlook"),
     ("setup", r"(experiment\w*|evaluation|simulation|implementation|training) (set-?ups?|settings?|design|details|protocols?|procedure)|^(experimental )?set-?ups?$|^implementation( details)?$|^evaluation (setup|metrics|protocol)"),
     ("exp", r"experiment|result(?!.*(lower|upper))|evaluat|ablation|empirical|numerical|simulation|case stud|user stud|(error|qualitative|quantitative|comparative) analysis|^observations|performance|^findings|benchmarking|^analys[ie]s( and discussion)?$|further analysis"),
     ("disc", r"discussion"), ("the", r"theor|convergence|lower bound|upper bound|guarantee|regret|proof|technical overview|sample complexity|generalization bound"),
     ("pre", r"background|preliminar|problem (form|set|stat|def|desc)|motivation|\bnotation|signal model|^(setting|model and prelim|system model|threat model|task (def|form))"),
     ("data", r"data ?sets?|benchmark|corpus|corpora|^data( |$)|data (collection|construction)|annotation")]
R = [(c, re.compile(p, re.I)) for c, p in R]
BACK = re.compile(r"generative ai|ai (use|usage|disclosure)|ethic|reproducib|disclosure|impact statement|broader impact|^appendi|acknowledg|(data|code) availab|author contribution|funding", re.I)


def clean(h): return re.sub(r"\s+", " ", re.sub(r"^\s*(\d+|[IVX]+)\.?\s+", "", unicodedata.normalize("NFKC", h))).strip()


def kind(h):
    h = clean(h)
    if re.search(r"main results?|main theorem", h, re.I): return "the"
    return next((c for c, p in R if p.search(h)), "meth")       # 고유한 제목은 방법·본론으로 본다


def attach(r, p):
    """파서 결과 p 에서 부속 항목을 뺀 섹션 목록을 r 에 붙인다."""
    hs, ws = p.get("heads") or [], p.get("sec_words") or []
    k = [(clean(h), w) for h, w in zip(hs, ws) if not BACK.search(clean(h))] if len(hs) == len(ws) else []
    if hs: r["sections"] = sum(not BACK.search(clean(h)) for h in hs)
    r["secs"] = [(h, kind(h), w) for h, w in k] if len(k) >= 2 and sum(w for _, w in k) >= .7 * ((r["words"] or 0) - (r["abstract_words"] or 200)) else None
    t = defaultdict(int)
    for _, c, w in r["secs"] or (): t[c] += w
    r["sw"] = dict(t)


def summary(rs):
    rs = [r for r in rs if r["secs"]]
    if not rs: return None
    n, names, cnt, words, pos, frac = len(rs), defaultdict(Counter), Counter(), defaultdict(list), defaultdict(list), defaultdict(float)
    order = Counter()
    for r in rs:
        s = r["secs"]; tot = sum(w for *_, w in s) or 1; seq = []
        for i, (h, c, w) in enumerate(s):
            names[c][h.lower()] += 1; cnt[c] += 1; pos[c].append(i / max(1, len(s) - 1))
            if not seq or seq[-1] != c: seq.append(c)
        for c, w in r["sw"].items(): words[c].append(w)
        for c in dict(S): frac[c] += r["sw"].get(c, 0) / tot
        order[" ".join(seq)] += 1
    allw = [w for r in rs for *_, w in r["secs"]]
    k = [len(r["secs"]) for r in rs]
    return dict(n=n, count_mean=round(float(np.mean(k)), 2), count_median=float(np.median(k)), per_section=round(float(np.mean(allw))), counts=dict(sorted(Counter(k).items())),
                types=[dict(id=c, share=round(len(words[c]) / n, 3), num=round(cnt[c] / len(words[c]), 2), mean=round(float(np.mean(words[c]))), median=round(float(np.median(words[c]))),
                            p25=round(float(np.percentile(words[c], 25))), p75=round(float(np.percentile(words[c], 75))), frac=round(frac[c] / n, 3), pos=round(float(np.mean(pos[c])), 2),
                            names=[h for h, _ in names[c].most_common(3)]) for c, _ in S if words[c]],
                orders=[[o.split(), round(m / n, 3)] for o, m in order.most_common(5)])
