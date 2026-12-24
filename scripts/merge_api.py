"""arXiv API 로 찾은 NeurIPS 2026 논문을 색인에 합친다."""
import json
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
f = ROOT / "data/index/NeurIPS_2026.json"
X, H, n = json.loads(f.read_text()), json.loads((ROOT / "cache/arxiv_api.json").read_text())["hit"], 0
for x in X:
    a = H.get(x["id"])
    if a and not x.get("pdf") and a[:4].isdigit():
        x["arxiv"], x["pdf"] = a, f"https://storage.googleapis.com/arxiv-dataset/arxiv/arxiv/pdf/{a[:4]}/{a}.pdf"; n += 1
f.write_text(json.dumps(X, ensure_ascii=False, indent=0)); print("추가", n, "/ PDF 있음", sum(bool(x.get("pdf")) for x in X), "/ 전체", len(X))
