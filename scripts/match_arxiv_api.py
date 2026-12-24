"""스냅샷 이후 arXiv에 올라온 NeurIPS 2026 논문을 arXiv 공식 API로 보충한다(3초당 1회 요청 규정 준수). 결과는 cache/arxiv_api.json."""
import json, re, time, urllib.parse, urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path
from match_arxiv import norm

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "cache/arxiv_api.json"
NS = {"a": "http://www.w3.org/2005/Atom"}

if __name__ == "__main__":
    r = [x for x in json.loads((ROOT / "data/index/NeurIPS_2026.json").read_text()) if not x["pdf"]]
    got = json.loads(OUT.read_text()) if OUT.exists() else {"done": [], "hit": {}}
    todo = [x for x in r if x["id"] not in set(got["done"])]
    for s in range(0, len(todo), 12):
        b = todo[s:s + 12]
        want = {norm(x["title"]): x["id"] for x in b}
        q = " OR ".join('ti:"%s"' % re.sub(r"[^A-Za-z0-9 ]+", " ", x["title"]).strip() for x in b)
        u = "https://export.arxiv.org/api/query?" + urllib.parse.urlencode(dict(search_query=q, max_results=60))
        for t in range(4):
            try:
                root = ET.fromstring(urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "conference-format-stats"}), timeout=60).read())
                for e in root.findall("a:entry", NS):
                    k = norm(e.find("a:title", NS).text)
                    if k in want:
                        got["hit"][want[k]] = e.find("a:id", NS).text.rsplit("/", 1)[-1]
                got["done"] += [x["id"] for x in b]
                break
            except Exception as ex:
                print("retry", repr(ex)[:80], flush=True); time.sleep(60 * (t + 1))
        OUT.write_text(json.dumps(got))
        if s % 240 == 0: print(s, len(todo), len(got["hit"]), flush=True)
        time.sleep(6)
