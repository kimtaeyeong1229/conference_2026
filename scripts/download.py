"""2026년 논문은 전부 papers/2026/{학회}/ 로, 2022~2025년은 통계용 무작위 표본(학회·연도별 300편)만 cache/sample/ 로 받는다.
환경변수 ONLY=학회,학회 로 학회를 고른다. 사용법: download.py [호스트 부분문자열 ...]   (이미 받은 파일은 건너뛰므로 다시 실행하면 이어받는다)"""
import asyncio, json, os, random, sys, time
from collections import defaultdict
from pathlib import Path
from urllib.parse import urlparse
import aiohttp

ROOT = Path(__file__).resolve().parent.parent
N_SAMPLE = 300
# 호스트별 동시 연결 수. 학회 서버에는 적게, 대용량 배포용 저장소에는 넉넉히 둔다.
LIMIT = defaultdict(lambda: 5, {"storage.googleapis.com": 4, "raw.githubusercontent.com": 3, "aclanthology.org": 4,
                                "openaccess.thecvf.com": 6, "media.eventhosts.cc": 6, "www.roboticsproceedings.org": 10})


def dest(x, venue, year):
    base = ROOT / ("papers/2026" if year == 2026 else "cache/sample") / (venue if year == 2026 else f"{venue}_{year}")
    return base / f"{x['id']}.pdf"


def plan():
    out = []
    for f in sorted((ROOT / "data/index").glob("*.json")):
        venue, year = f.stem.rsplit("_", 1)
        year = int(year)
        if os.environ.get("ONLY") and venue not in os.environ["ONLY"].split(","): continue
        r = [x for x in json.loads(f.read_text()) if x["pdf"] and not x.get("special")]
        if year != 2026 and len(r) > N_SAMPLE:
            a, b = [x for x in r if not x.get("added")], [x for x in r if x.get("added")]     # added: 나중에 보충한 논문은 같은 비율로 더 뽑는다
            rate = min(1, N_SAMPLE / len(a)); R = random.Random(f"{venue}{year}")
            r = R.sample(a, min(N_SAMPLE, len(a))) + R.sample(b, round(rate * len(b)))
        out += [(x["pdf"], dest(x, venue, year)) for x in r]
    random.Random(0).shuffle(out)  # 중간에 집계해도 한쪽으로 치우치지 않게 섞는다
    return out


async def fetch(s, sem, url, p, st):
    async with sem:
        for i in range(5):
            try:
                async with s.get(url) as r:
                    if r.status in (404, 410):
                        st["fail"].append((r.status, url)); return
                    if r.status != 200:
                        await asyncio.sleep(float(r.headers.get("Retry-After") or 5 * 2 ** i)); continue
                    tmp = p.with_suffix(".part")
                    with open(tmp, "wb") as f:
                        async for c in r.content.iter_chunked(1 << 18):
                            f.write(c)
                    if open(tmp, "rb").read(5) != b"%PDF-" or tmp.stat().st_size < 10000:
                        tmp.unlink(); st["fail"].append(("notpdf", url)); return
                    os.replace(tmp, p)
                    st["n"] += 1; st["b"] += p.stat().st_size
                    return
            except (aiohttp.ClientError, asyncio.TimeoutError, OSError):
                await asyncio.sleep(3 * 2 ** i)
        st["fail"].append(("retry", url))


async def host(h, items):
    st, t0 = dict(n=0, b=0, fail=[]), time.time()
    sem = asyncio.Semaphore(LIMIT[h])
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=None, connect=60, sock_read=90), connector=aiohttp.TCPConnector(limit=LIMIT[h]),
                                     headers={"User-Agent": "Mozilla/5.0 (conference-format-stats; academic use)"}) as s:
        ts = [asyncio.create_task(fetch(s, sem, u, p, st)) for u, p in items]
        while ts:
            done, pend = await asyncio.wait(ts, timeout=60)
            ts = list(pend)
            print(f"{time.strftime('%H:%M')} {h}: {st['n']}/{len(items)} {st['b'] / 1e9:.1f}GB {st['b'] / 1e6 / (time.time() - t0):.0f}MB/s fail {len(st['fail'])}", flush=True)
    (ROOT / f"cache/fail_{h}.json").write_text(json.dumps(st["fail"]))


async def main():
    g = defaultdict(list)
    for u, p in plan():
        p.parent.mkdir(parents=True, exist_ok=True)
        if not p.exists() and (len(sys.argv) < 2 or any(a in u for a in sys.argv[1:])):
            g[urlparse(u).netloc].append((u, p))
    print({k: len(v) for k, v in g.items()}, flush=True)
    await asyncio.gather(*(host(h, v) for h, v in g.items()))

asyncio.run(main())
