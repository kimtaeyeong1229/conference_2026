"""학회마다 엑셀 파일 하나(요약 + 연도별 탭)를 cache/sheets/ 에 만든다. 집계 칸은 모두 같은 탭의 논문별 행을 가리키는 수식이다."""
import csv, json
from collections import Counter
from pathlib import Path
from openpyxl import Workbook
from openpyxl.comments import Comment
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter as L
from sections import S as SEC
from aggregate import SUPP
from topics import T, OTHER
from venues import V, YEARS, load_rules

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "cache/sheets"
M = ["pages", "body_pages", "words", "sentences", "sections", "figures", "tables", "equations", "refs", "abstract_words"]
AM = ["app_pages", "app_sections", "app_words", "app_figures", "app_tables", "app_equations"]
AK = ["부록 쪽수", "부록 섹션", "부록 단어", "부록 도식", "부록 표", "부록 수식"]
KO = ["전체 쪽수", "본문 쪽수", "본문 단어", "본문 문장", "섹션", "도식", "표", "번호 붙은 수식", "참고문헌", "초록 단어"]
KA = [*KO, *AK]                     # D~M 본문, N~S 부록, T 원문, U~ 섹션별 단어
LK = 4 + len(KA); SW = LK + 1
WC = ["w_" + c for c, _ in SEC]
TK = {c: k for c, k, *_ in [*T, OTHER]}
F, H, B = "Arial", PatternFill("solid", fgColor="1D2330"), PatternFill("solid", fgColor="F3E9D2")


def put(ws, r, c, v, bold=False, fmt=None, head=False, link=None, wrap=False):
    x = ws.cell(r, c, v); x.font = Font(name=F, size=10, bold=bold or head, color="FFFFFF" if head else ("1155CC" if link else "000000"), underline="single" if link else None)
    if head: x.fill = H; x.alignment = Alignment(horizontal="center" if c > 1 else "left", vertical="center", wrap_text=True)
    if fmt: x.number_format = fmt
    if link: x.hyperlink = link
    if wrap: x.alignment = Alignment(wrap_text=True, vertical="top")
    return x


def year_tab(wb, v, y, st):
    ws = wb.create_sheet(str(y)); ws.sheet_view.showGridLines = False
    rows = list(csv.DictReader(open(ROOT / f"data/papers/{v}_{y}.csv")))
    tc = [t for t, _ in Counter(r["topic"] for r in rows).most_common()]
    t0 = 12; s0 = t0 + len(tc) + 2; r0 = s0 + len(SEC) + 4; r1 = r0 + len(rows) - 1
    put(ws, 1, 1, f"{v} {y} 논문 포맷 통계", bold=True).font = Font(name=F, size=14, bold=True)
    src = "arXiv 공개본" if st["source"] == "arXiv" else "공식 논문집"
    how = "내려받은 논문 전체" if y == 2026 or st["downloadable"] <= 300 else "무작위 표본"
    put(ws, 2, 1, f"채택 목록 {st['listed']:,}편 중 {len(rows):,}편 분석 ({src}, {how}). 본문은 참고문헌 앞까지이고, 부록은 따로 셌습니다."
        + (" 이 해의 부록은 별도 파일로 공개되어 부록 칸에 거의 잡히지 않습니다." if y in SUPP.get(v, []) and st["source"] != "arXiv" else ""))
    for i, h in enumerate(["전체 요약", "", "논문 수", *KA]): put(ws, 4, i + 1, h, head=True)
    for k, (n, f) in enumerate([("중앙값", "MEDIAN({})"), ("평균", "AVERAGE({})"), ("하위 25%", "QUARTILE({},1)"), ("상위 25%", "QUARTILE({},3)")]):
        put(ws, 5 + k, 1, n)
        if k == 0: put(ws, 5, 3, f"=COUNTA(A{r0}:A{r1})", fmt="#,##0")
        for j in range(len(KA)):
            c = L(j + 4); e = f.format(f"{c}{r0}:{c}{r1}")
            put(ws, 5 + k, j + 4, f'=IF(COUNT({c}{r0}:{c}{r1})=0,"",{e})' if j >= len(M) else "=" + e, fmt="#,##0.0")
    put(ws, 9, 1, "부록이 있는 논문"); put(ws, 9, 3, f"=COUNT(N{r0}:N{r1})", fmt="#,##0"); put(ws, 9, 4, "=C9/C5", fmt="0%"); put(ws, 9, 5, "부록 칸의 통계는 부록이 있는 논문만으로 계산")
    for i, h in enumerate(["세부 주제별 평균", "", "논문 수", *KA]): put(ws, t0 - 1, i + 1, h, head=True)
    for k, t in enumerate(tc):
        r = t0 + k; put(ws, r, 1, TK[t]); put(ws, r, 3, f"=COUNTIF($B${r0}:$B${r1},$A{r})", fmt="#,##0")
        for j in range(len(KA)):
            c = L(j + 4); rg, tg = f"{c}${r0}:{c}${r1}", f"$B${r0}:$B${r1}"
            put(ws, r, j + 4, f'=IF(COUNTIFS({tg},$A{r},{rg},">=0")=0,"",AVERAGEIFS({rg},{tg},$A{r}))', fmt="#,##0.0")
    for i, h in enumerate(["섹션 구성", "", "있는 논문", "논문 비율", "평균 단어", "중앙값 단어"]): put(ws, s0 - 1, i + 1, h, head=True)
    for k, (_, n) in enumerate(SEC):
        r, c = s0 + k, L(SW + k); rg = f"{c}${r0}:{c}${r1}"
        put(ws, r, 1, n); put(ws, r, 3, f"=COUNT({rg})", fmt="#,##0"); put(ws, r, 4, f"=C{r}/$C$5", fmt="0%")
        put(ws, r, 5, f'=IF(C{r}=0,"",AVERAGE({rg}))', fmt="#,##0"); put(ws, r, 6, f'=IF(C{r}=0,"",MEDIAN({rg}))', fmt="#,##0")
    for i, h in enumerate(["논문 제목", "세부 주제", "트랙", *KA, "원문", *[f"{n} 단어" for _, n in SEC]]): put(ws, r0 - 1, i + 1, h, head=True)
    ws.cell(r0 - 1, 1).comment = Comment(f"Source: {src} PDF를 자동 분석, {len(rows):,}편. 계산 코드: github.com/kimtaeyeong1229/conference_2026", "conference_2026")
    for k, x in enumerate(rows):
        r = r0 + k
        put(ws, r, 1, x["title"]).data_type = "s"; put(ws, r, 2, TK[x["topic"]]); put(ws, r, 3, x["track"])
        for j, m in enumerate([*M, *AM]):
            if x[m] != "": put(ws, r, j + 4, float(x[m]) if "." in x[m] else int(x[m]), fmt="#,##0")
        put(ws, r, LK, "열기", link=x["url"])
        for j, m in enumerate(WC):
            if x[m] != "": put(ws, r, SW + j, int(x[m]), fmt="#,##0")
    for c, w in {1: 62, 2: 24, 3: 10, LK: 8}.items(): ws.column_dimensions[L(c)].width = w
    for j in range(len(KA)): ws.column_dimensions[L(j + 4)].width = 12
    for j in range(len(SEC)): ws.column_dimensions[L(SW + j)].width = 14
    ws.auto_filter.ref = f"A{r0 - 1}:{L(LK + len(SEC))}{r1}"


RF = dict(page_limit="분량", template="양식과 부록", author_limits="저자와 투고 편수 제한", reviewer_duty="리뷰어 의무", anonymity="익명성과 사전 공개", dual_submission="중복 투고", llm_policy="AI 사용",
          required_sections="필수 항목과 체크리스트", dates="일정", process="심사 절차와 비용", presentation="발표와 등록", desk_reject="심사 없이 거절되는 경우", new_in_2027="이번에 달라진 점")
RULES = load_rules()


def rules_tab(wb, v, R):
    ws = wb.create_sheet("27년 투고 규칙"); ws.sheet_view.showGridLines = False
    put(ws, 1, 1, f"{v} 투고 규칙").font = Font(name=F, size=14, bold=True)
    put(ws, 2, 1, f"{R['status']}, {R['checked']} 확인. 투고 전에 출처의 최신 공지를 다시 확인하세요.")
    for i, h in enumerate(["구분", "내용", "기준", "출처"]): put(ws, 4, i + 1, h, head=True)
    r = 5
    rows = [("먼저 볼 것", t, "", None) for t in R["summary"]] + [(RF[k], x["text"], "ARR 공통" if x["edition"] == "ARR" else f"{x['edition']}년" if isinstance(x["edition"], int) else x["edition"], x.get("url")) for k in RF for x in R["fields"].get(k, [])]
    for a, t, e, u in rows:
        for i, x in enumerate([a, t, e]): put(ws, r, i + 1, x, wrap=True)
        if u: put(ws, r, 4, "열기", link=u).alignment = Alignment(vertical="top")
        r += 1
    for c, w in zip("ABCD", (24, 100, 12, 8)): ws.column_dimensions[c].width = w
    ws.freeze_panes = "A5"


def build(v, fd, full, freq, S, C):
    wb = Workbook(); ws = wb.active; ws.title = "요약"; ws.sheet_view.showGridLines = False
    ys = [y for y in YEARS if str(y) in S and (ROOT / f"data/papers/{v}_{y}.csv").exists()]
    put(ws, 1, 1, f"{v} 투고 주기와 논문 포맷").font = Font(name=F, size=14, bold=True)
    put(ws, 2, 1, f"{full} ({fd}). 개최: {freq}")
    put(ws, 4, 1, "투고와 개최 주기", bold=True)
    hd = ["회차", "초록 마감", "논문 마감", "투고 회차 전체", "개최 시작", "개최 종료", "장소", "투고 수", "채택 수", "채택률", "시간대", "공식 사이트"]
    for i, h in enumerate(hd): put(ws, 5, i + 1, h, head=True)
    ws["A5"].comment = Comment("Source: ccf-deadlines (aideadlines.org의 원본 자료), 2026-12-24, https://github.com/ccfddl/ccf-deadlines", "conference_2026")
    r = 6
    for e in C["editions"]:
        al = "\n".join(f"{d['date']}{' (' + d['note'] + ')' if d['note'] else ''}" for d in e["deadlines"])
        for i, x in enumerate([str(e["year"]), e["abstract"] or "없음", e["submit"], al, e["start"], e["end"], e["place"], e["submitted"], e["accepted"]]):
            put(ws, r, i + 1, x if x is not None else "자료 없음", fmt="#,##0" if i > 6 else None, wrap=i in (3, 6)).alignment = Alignment(vertical="top", wrap_text=i in (3, 6), horizontal="right" if i > 6 else "left")
        put(ws, r, 10, f"=I{r}/H{r}" if e["submitted"] and e["accepted"] else "자료 없음", fmt="0.0%").alignment = Alignment(vertical="top", horizontal="right")
        put(ws, r, 11, e["tz"]).alignment = Alignment(vertical="top"); put(ws, r, 12, "열기", link=e["link"]).alignment = Alignment(vertical="top"); r += 1
    r += 1; put(ws, r, 1, "연도별 포맷 중앙값", bold=True); r += 1
    for i, h in enumerate(["항목", *[f"{y}년" for y in ys]]): put(ws, r, i + 1, h, head=True)
    for n, col in [("분석한 논문 수", "C")] + [(k, L(j + 4)) for j, k in enumerate(KO)]:
        r += 1; put(ws, r, 1, n)
        for i, y in enumerate(ys): put(ws, r, i + 2, f"='{y}'!{col}5", fmt="#,##0" if col == "C" else "#,##0.0")
    r += 2; put(ws, r, 1, "부록 (있는 논문의 중앙값)", bold=True); r += 1
    for i, h in enumerate(["항목", *[f"{y}년" for y in ys]]): put(ws, r, i + 1, h, head=True)
    r += 1; put(ws, r, 1, "부록 있는 논문")
    for i, y in enumerate(ys): put(ws, r, i + 2, f"='{y}'!D9", fmt="0%")
    for j, k in enumerate(AK):
        r += 1; put(ws, r, 1, k)
        for i, y in enumerate(ys): put(ws, r, i + 2, f"='{y}'!{L(4 + len(KO) + j)}5", fmt="#,##0.0")
    r += 2; put(ws, r, 1, "섹션별 평균 단어 수", bold=True); r += 1
    for i, h in enumerate(["섹션", *[f"{y}년" for y in ys]]): put(ws, r, i + 1, h, head=True)
    r += 1; put(ws, r, 1, "섹션 수 평균")
    for i, y in enumerate(ys): put(ws, r, i + 2, f"='{y}'!H6", fmt="0.0")
    for k, (_, n) in enumerate(SEC):
        r += 1; put(ws, r, 1, n)
        for i, y in enumerate(ys):
            with open(ROOT / f"data/papers/{v}_{y}.csv") as f: nt = len({x["topic"] for x in csv.DictReader(f)})
            put(ws, r, i + 2, f"='{y}'!E{14 + nt + k}", fmt="#,##0")
    r += 2; put(ws, r, 1, "읽는 법", bold=True)
    miss = [str(y) for y in YEARS if y not in {e["year"] for e in C["editions"]}]
    notes = ["단어와 문장은 문단 글만 셌습니다. 표와 그림 안의 글자, 캡션, 수식, 제목은 뺐습니다.", "도식과 표는 본문에 나온 캡션 번호로 셌고, 섹션은 최상위 제목만 셌습니다.",
             "2022~2025년은 약 300편(AAAI는 400~500편)의 무작위 표본(논문이 그보다 적으면 전체), 2026년은 내려받은 논문 전체입니다."]
    notes.append("섹션은 제목의 낱말로 유형을 나눴습니다. 논문 고유의 제목은 '방법·본론'에 넣었고, 평균은 그 섹션이 있는 논문만으로 계산했습니다.")
    notes.append("부록은 참고문헌 뒤(또는 '부록' 제목 뒤)의 내용입니다. NeurIPS 체크리스트는 뺐고, 부록 도식과 표는 부록에 나온 캡션 번호로 셌습니다.")
    sp = [str(y) for y in ys if y in SUPP.get(v, []) and S[str(y)]["source"] != "arXiv"]
    if sp: notes.append(f"{', '.join(sp)}년은 부록(보충 자료)을 본문 PDF와 따로 공개해 부록 칸에 거의 잡히지 않습니다.")
    if v == "RSS": notes.append("2023~2025년 채택 수에는 시연(Demo) 논문이 들어 있습니다. 포맷 통계에서는 제목이 'Demonstrating'으로 시작하는 시연 논문을 뺐습니다.")
    if v == "IROS": notes.append("채택률은 공식 자료가 있는 연도만 적었습니다. 2022년에는 RA-L 연계 투고가 포함되어 있습니다.")
    if miss: notes.append(f"{', '.join(miss)}년은 학회가 열리지 않아 탭이 없습니다.")
    if any(S[str(y)]["source"] == "arXiv" for y in ys): notes.append("공식 PDF를 자동으로 받을 수 없는 연도는 제목이 같은 arXiv 공개본으로 계산해, 전체를 고르게 대표하지 않을 수 있습니다: " + ", ".join(str(y) for y in ys if S[str(y)]["source"] == "arXiv") + "년.")
    for n in notes: r += 1; put(ws, r, 1, n)
    for c, w in zip("ABCDEFGHIJKL", (18, 13, 13, 40, 13, 13, 34, 11, 11, 10, 10, 12)): ws.column_dimensions[c].width = w
    if v in RULES: rules_tab(wb, v, RULES[v])
    for y in ys: year_tab(wb, v, y, S[str(y)])
    wb.save(OUT / f"{v}.xlsx")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    S, C = json.loads((ROOT / "data/stats.json").read_text()), json.loads((ROOT / "data/cycles.json").read_text())
    for v, fd, _, full, _, freq in V:
        if v in S: build(v, {"ML": "머신러닝", "CV": "컴퓨터비전", "NLP": "자연어처리", "SP": "음성", "RO": "로봇"}[fd], full, freq, S[v], C[v]); print(v, (OUT / f"{v}.xlsx").stat().st_size // 1024, "KB")
