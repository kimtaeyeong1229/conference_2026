"""저장소에 아직 없는 arXiv 최신 판(404)을 한 판 앞으로 돌린다. 이어서 download.py storage.googleapis 를 다시 실행한다."""
import json, re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
bad = {u for c, u in json.loads((ROOT / "cache/fail_storage.googleapis.com.json").read_text()) if c == 404}
n = 0
for f in (ROOT / "data/index").glob("*.json"):
    X, ch = json.loads(f.read_text()), False
    for x in X:
        m = re.search(r"v(\d+)\.pdf$", x.get("pdf") or "")
        if x.get("pdf") in bad and m and int(m[1]) > 1:
            x["pdf"] = x["pdf"][:m.start()] + f"v{int(m[1]) - 1}.pdf"; x["arxiv"] = re.sub(r"v\d+$", f"v{int(m[1]) - 1}", x["arxiv"]); n += 1; ch = True
    if ch: f.write_text(json.dumps(X, ensure_ascii=False, indent=0))
print("되돌린 논문", n); sys.exit(0 if n else 1)
