"""2026년에 열리지 않은 학회는 가장 최근 회차의 논문 전체를 학회별 지도에 쓴다. 지도에 필요한 초록만 공식 논문 페이지에서 읽어 cache/latest_abs/ 에 둔다."""
import asyncio, html, json, re, time
from pathlib import Path
import aiohttp

ROOT = Path(__file__).resolve().parent.parent
LATEST = {"ICCV": 2025, "NAACL": 2025, "COLING": 2025}
OUT = ROOT / "cache/latest_abs"
clean = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


async def get(s, u):
    for i in range(5):
        try:
            async with s.get(u) as r:
                if r.status == 404: return ""
                if r.status == 200: return await r.text(errors="replace")
        except (aiohttp.ClientError, asyncio.TimeoutError): pass
        await asyncio.sleep(3 * 2 ** i)
    return ""


async def cvf(s, v, y, idx, got):
    sem, t0 = asyncio.Semaphore(8), time.time()
    async def one(x):
        async with sem:
            m = re.search(r'<div id="abstract">(.*?)</div>', await get(s, x["url"]), re.S)
            if m: got[x["id"]] = clean(m[1])
            if len(got) % 200 == 0: print(v, len(got), f"{time.time() - t0:.0f}s", flush=True); save(v, y, got)
    await asyncio.gather(*(one(x) for x in idx if x["id"] not in got))


async def acl(s, v, y, idx, got):
    vols = {re.search(r"org/(\d{4}\.[a-z]+-[a-z0-9]+)\.", x["url"])[1] for x in idx}
    by = {x["url"].rstrip("/").split("/")[-1]: x["id"] for x in idx}
    for vol in vols:      # 권 목록 쪽 하나에 모든 초록이 들어 있다
        h = await get(s, f"https://aclanthology.org/volumes/{vol}/")
        for k, a in re.findall(r'id="?abstract-([\w-]+?)"?>\s*<div class="card-body[^>]*>(.*?)</div>', h, re.S):
            m = re.match(r"(\d{4})--(.+)--(\d+)$", k); i = by.get(f"{m[1]}.{m[2]}.{m[3]}") if m else None
            if i: got[i] = clean(a)


def save(v, y, got): (OUT / f"{v}_{y}.json").write_text(json.dumps(got, ensure_ascii=False))


async def main():
    OUT.mkdir(parents=True, exist_ok=True)
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60), headers={"User-Agent": "Mozilla/5.0 (conference-format-stats; academic use)"}) as s:
        async def run(v, y):
            idx, f = json.loads((ROOT / f"data/index/{v}_{y}.json").read_text()), OUT / f"{v}_{y}.json"
            got = json.loads(f.read_text()) if f.exists() else {}
            await (cvf if v == "ICCV" else acl)(s, v, y, idx, got); save(v, y, got)
            print(v, y, "논문", len(idx), "초록", len(got), "없음", [x["id"] for x in idx if x["id"] not in got][:8], flush=True)
        await asyncio.gather(*(run(v, y) for v, y in LATEST.items()))


if __name__ == "__main__": asyncio.run(main())
