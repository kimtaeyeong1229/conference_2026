"""data/rules/*.json 을 사이트 자료(site.json)에만 다시 넣는다. 전체 집계를 다시 돌리지 않아도 된다."""
import json
from pathlib import Path
from venues import load_rules
ROOT = Path(__file__).resolve().parent.parent
f = ROOT / "docs/data/site.json"; S = json.loads(f.read_text())
S["rules"] = load_rules(); (ROOT / "data/rules.json").write_text(json.dumps(S["rules"], ensure_ascii=False, indent=1))
f.write_text(json.dumps(S, ensure_ascii=False, separators=(",", ":"))); print({v: sum(map(len, x["fields"].values())) for v, x in S["rules"].items()})
