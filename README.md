# conference_2026

머신러닝·컴퓨터비전·자연어처리·음성·로봇 분야 19개 학회의 투고 주기(2022~2027), 논문 포맷 통계(2022~2026), 2026년 논문 지도.

Submission cycles (2022–2027), paper format statistics including appendices (2022–2026), submission rules, and a 2026 paper map for 19 conferences in machine learning, vision, NLP, speech and robotics.

사이트(영어 기본, 한국어 전환 가능): https://kimtaeyeong1229.github.io/conference_2026/

| 폴더 | 내용 |
|---|---|
| `docs/` | 사이트(GitHub Pages) |
| `data/index/` | 학회·연도별 채택 논문 목록 |
| `data/papers/` | 논문별 포맷 수치(CSV) |
| `data/stats.json` | 학회·연도·주제별 집계 |
| `data/cycles/` | 일정과 채택률 원본([ccf-deadlines](https://github.com/ccfddl/ccf-deadlines), MIT) |
| `data/rules.json` | 2027년 투고 규칙과 출처(한국어·영어) |
| `scripts/` | 수집, 분석, 집계 코드 |

논문 PDF(`papers/`)는 저장소에 올리지 않습니다. 다시 받으려면 아래 순서로 실행합니다.

```
python3 -m venv .venv && .venv/bin/pip install pymupdf aiohttp lxml pyyaml openpyxl numpy scikit-learn umap-learn pyarrow
.venv/bin/python scripts/build_index.py     # 논문 목록
.venv/bin/python scripts/match_arxiv.py     # 공식 PDF가 없는 논문을 arXiv와 연결
.venv/bin/python scripts/download.py        # PDF
.venv/bin/python scripts/parse_pdf.py       # 포맷 수치
.venv/bin/python scripts/aggregate.py       # 집계와 사이트 자료
.venv/bin/python scripts/latest_abstracts.py # 2026년에 열리지 않은 학회의 최근 회차 초록
.venv/bin/python scripts/latest_map.py      # 그 논문들을 2026년 지도 위에 배치 (aggregate.py 다음에)
.venv/bin/python scripts/build_sheets.py    # 학회별 엑셀
```

세는 방법과 한계는 사이트의 '만든 방법'에 있습니다.
