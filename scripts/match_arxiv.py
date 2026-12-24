"""공식 PDF를 내려받을 수 없는 논문(pdf=null)을 arXiv 메타데이터 스냅샷과 제목으로 대조해 arXiv 공개본 주소를 채운다."""
import glob, json, re, sys, unicodedata
from pathlib import Path
import pyarrow.parquet as pq
from concurrent.futures import ProcessPoolExecutor

ROOT = Path(__file__).resolve().parent.parent


def norm(t):
    t = re.sub(r"\$|\\[a-zA-Z]+|[{}]", "", unicodedata.normalize("NFKD", t))
    return re.sub(r"[^a-z0-9]", "", t.lower())


def scan(a):
    f, want = a
    hit, pf = {}, pq.ParquetFile(f)
    for b in pf.iter_batches(batch_size=50000, columns=["id", "title", "versions"]):
        for i, t, v in zip(b.column(0).to_pylist(), b.column(1).to_pylist(), b.column(2)):
            k = norm(t)
            if k in want:
                hit.setdefault(k, []).append((str(i), len(v.as_py())))
    return hit


if __name__ == "__main__":
    files, want = {}, set()
    for f in sorted((ROOT / "data/index").glob("*.json")):
        if len(sys.argv) > 1 and f.stem.split("_")[0] not in sys.argv[1:]: continue   # 인자로 학회를 고를 수 있다
        r = json.loads(f.read_text())
        if any(not x["pdf"] or x.get("arxiv") for x in r):
            files[f] = r
            want |= {norm(x["title"]) for x in r if len(norm(x["title"])) > 14}
    hit = {}
    with ProcessPoolExecutor(6) as ex:
        for h in ex.map(scan, [(p, want) for p in sorted(glob.glob(str(ROOT / "cache/arxiv/*.parquet")))]):
            for k, v in h.items():
                hit.setdefault(k, []).extend(v)
    for f, r in files.items():
        yy, n = int(f.stem[-4:]) - 2000, 0
        for x in r:
            if x["pdf"] and not x.get("arxiv") or x["pdf"] and len(sys.argv) > 1: continue
            # 같은 제목이 여럿이면 학회 연도 이전에 올라온 것 중 가장 최근 것을 고른다
            c = [h for h in hit.get(norm(x["title"]), []) if re.match(r"\d{4}\.", h[0]) and int(h[0][:2]) <= yy]
            if c:
                i, v = max(c)
                i = i if len(i) == 10 or int(i[:4]) < 1500 else i.ljust(10, "0")
                x["arxiv"], n = i, n + 1
                x["pdf"] = f"https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/{i[:4]}/{i}v{v}.pdf"
        f.write_text(json.dumps(r, ensure_ascii=False, indent=0))
        print(f.stem, len(r), "새로 연결", n, "PDF 있음", sum(bool(x["pdf"]) for x in r))
