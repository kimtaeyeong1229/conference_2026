"""분류한 주제를 ICML·ICLR·NeurIPS 2026이 직접 붙인 공식 주제와 비교한다. 한 공식 주제에 여러 세부 주제가 대응할 수 있다."""
import collections, json, sys, urllib.request
from pathlib import Path
from match_arxiv import norm
ROOT = Path(__file__).resolve().parent.parent
M = {"Applications->Computer Vision": "rec 3d vid low gen mm rep", "Applications->Robotics": "vla man leg nav ctl hw uav hri drv rl", "Applications->Time Series": "gts", "Applications->Health / Medicine": "med sci",
     "Applications->Chemistry, Physics, and Earth Sciences": "sci", "Applications->Language, Speech and Dialog": "llm agent asr tts spk aud mt dlg ie lin safe", "Reinforcement Learning": "rl vla man leg ctl agent the",
     "Theory": "the rl", "Optimization": "the llm rl", "Deep Learning->Large Language Models": "llm agent safe ie lin mt dlg rl mm", "Deep Learning->Graph Neural Networks": "gts sci",
     "Deep Learning->Generative Models and Autoencoders": "gen sci vid 3d low", "Social Aspects": "safe"}

def official(host, slug):
    f = ROOT / f"cache/virtual_{slug}.json"
    if not f.exists(): f.write_bytes(urllib.request.urlopen(urllib.request.Request(f"https://{host}/static/virtual/data/{slug}-orals-posters.json", headers={"User-Agent": "Mozilla/5.0"})).read())
    return {norm(x["name"]): x.get("topic") or "" for x in json.loads(f.read_text())["results"]}

def measure(rows, show=True):
    """분류를 마친 rows 로 공식 주제와의 일치율을 잰다. (비교한 논문 수, 일치율)"""
    ok, n, conf = collections.Counter(), collections.Counter(), collections.defaultdict(collections.Counter)
    for v, h in (("ICML", "icml.cc"), ("ICLR", "iclr.cc"), ("NeurIPS", "neurips.cc")):
        t = official(h, f"{v.lower()}-2026")
        for r in rows:
            if r["venue"] == v and str(r["year"]) == "2026":
                o = t.get(norm(r["title"]), "")
                k = next((k for k in M if o.startswith(k)), None)
                if k: n[k] += 1; ok[k] += r["topic"] in M[k].split(); conf[k][r["topic"]] += 1
    if show:
        for k in n: print(f"{k:55s}{n[k]:6d}{ok[k] / n[k]:6.0%}", conf[k].most_common(4))
    N = sum(n.values()); return N, sum(ok.values()) / N

if __name__ == "__main__":
    import csv
    rows = [dict(r, venue=f.stem[:-5], year=f.stem[-4:]) for f in sorted((ROOT / "data/papers").glob("*.csv")) for r in csv.DictReader(open(f))]   # aggregate.py 가 저장한 결과
    N, a = measure(rows); print("전체", N, f"{a:.1%}")
    c = collections.defaultdict(collections.Counter)
    for r in rows: c[r["venue"]][r["topic"]] += 1
    for v in c: print(v, c[v].most_common(7))
