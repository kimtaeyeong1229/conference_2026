// 공통 도구: 데이터 불러오기, DOM, 차트, 지도
export const $ = (s, r = document) => r.querySelector(s);
export function el(tag, attrs = {}, ...kids) {
  const e = /^(svg|g|line|rect|circle|path|text)$/.test(tag) ? document.createElementNS('http://www.w3.org/2000/svg', tag) : document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) if (v != null && v !== false) k.startsWith('on') ? e.addEventListener(k.slice(2), v) : e.setAttribute(k, v);
  for (const c of kids.flat()) if (c != null) e.append(c);
  return e;
}
const getJSON = u => fetch(u).then(r => { if (!r.ok) throw Error(u + ' ' + r.status); return r.json(); });
/** 언어: 기본은 영어. 고른 언어는 이 브라우저에 기억한다. 각 쪽 머리말의 짧은 스크립트가 <html lang>을 먼저 정한다. */
export const KO = document.documentElement.lang === 'ko';
export const t = (en, ko) => KO ? ko : en;
const FREQ = { '매년': 'every year', '홀수 해': 'in odd years', '짝수 해': 'in even years' };
/** 집계 파일을 불러와 이름과 규칙을 고른 언어로 맞춘다 */
export const site = async () => {
  const S = await getJSON('data/site.json');
  S.fields = S.fields.map(([k, n]) => [k, KO ? n : S.field_en[k]]);
  S.topics.forEach(x => x.name = KO ? x.ko : x.en);
  S.sectypes = S.sectypes.map(([k, ko, en]) => [k, KO ? ko : en]);
  for (const c of Object.values(S.cycles)) c.freqName = KO ? c.freq : FREQ[c.freq] || 'irregularly (' + c.freq.match(/\d\d/g).map(y => '20' + y).join(', ') + ')';
  if (!KO) for (const r of Object.values(S.rules)) { r.status = r.status_en; r.summary = r.summary_en; for (const a of Object.values(r.fields)) a.forEach(x => x.text = x.text_en); }
  S.topic_check = S.topic_check?.[KO ? 'ko' : 'en'];
  return S;
};
export const MAPC = { CV: '#338ced', ML: '#e76624', NLP: '#00a888', SP: '#f2f2f2', RO: '#f5c84b' };
const NAMES = { pages: ['Total pages', '전체 쪽수'], body_pages: ['Main-text pages', '본문 쪽수'], words: ['Main-text words', '본문 단어'], sentences: ['Sentences', '본문 문장'], sections: ['Sections', '섹션'], figures: ['Figures', '도식'], tables: ['Tables', '표'], equations: ['Numbered equations', '번호 붙은 수식'], refs: ['References', '참고문헌'], abstract_words: ['Abstract words', '초록 단어'],
  app_pages: ['Appendix pages', '부록 쪽수'], app_sections: ['Appendix sections', '부록 섹션'], app_words: ['Appendix words', '부록 단어'], app_figures: ['Appendix figures', '부록 도식'], app_tables: ['Appendix tables', '부록 표'], app_equations: ['Appendix equations', '부록 수식'] };
export const ML = Object.fromEntries(Object.entries(NAMES).map(([k, [e, o]]) => [k, t(e, o)]));
/** 한 학회·연도의 지표 분포. 부록 지표는 부록이 있는 논문만의 값이고, 10편이 안 되면 비운다. */
export const dist = (st, k) => { const m = k.startsWith('app_') ? st?.app?.metrics?.[k] : st?.metrics[k]; return m && (!k.startsWith('app_') || m.n >= 10) ? m : null; };
export const fmt = v => v == null ? '–' : Number.isInteger(v) || Math.abs(v) >= 100 ? Math.round(v).toLocaleString('ko') : v.toFixed(1).replace(/\.0$/, '');
export const pct = v => v == null ? '–' : (v * 100).toFixed(1) + '%';
export const YRS = [2022, 2023, 2024, 2025, 2026];
export const MON = 'Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec'.split(' ');
export const month = m => t(MON[m - 1], `${m}월`);
export const md = s => s ? t(`${MON[s.slice(5, 7) - 1]} ${+s.slice(8, 10)}`, `${+s.slice(5, 7)}월 ${+s.slice(8, 10)}일`) : '–';
export const ymd = s => t(`${md(s)}, ${s.slice(0, 4)}`, `${s.slice(0, 4)}년 ${md(s)}`);
export const yr = y => t(String(y), y + '년');
export const papers = n => t(`${n.toLocaleString()} paper${n === 1 ? '' : 's'}`, `${n.toLocaleString()}편`);
export function range(a, b) { if (!KO) return a === b ? md(a) : a.slice(0, 7) === b.slice(0, 7) ? `${md(a)}–${+b.slice(8)}` : `${md(a)} – ${md(b)}`; return a.slice(0, 7) === b.slice(0, 7) ? `${md(a)}~${+b.slice(8)}일` : `${md(a)}~${md(b)}`; }

const PAGES = [['papers.html', t('Paper map', '논문 지도')], ['venues.html', t('Venues', '학회별')], ['format.html', t('Format', '포맷 비교')], ['calendar.html', t('Calendar', '일정')], ['rules.html', t('Rules', '투고 규칙')], ['about.html', t('Method', '만든 방법')]];
export const TITLE = t('AI Conferences 2026', 'AI 학회 2026');
function setLang(l) { try { localStorage.setItem('lang', l); } catch { } const u = new URL(location.href); u.searchParams.delete('lang'); try { if (localStorage.getItem('lang') !== l) throw 0; } catch { u.searchParams.set('lang', l); } history.replaceState(null, '', u); location.reload(); }
export function chrome(over) {
  if (KO) { // 속성에 든 글(제목, 자리표시, 이름표)을 한국어로 바꾼다
    const h = $('title'); if (h.dataset.ko) document.title = h.dataset.ko;
    for (const a of ['aria-label', 'placeholder']) document.querySelectorAll(`[data-ko-${a}]`).forEach(e => e.setAttribute(a, e.getAttribute('data-ko-' + a)));
  }
  const here = location.pathname.split('/').pop() || 'index.html';
  document.body.prepend(el('nav', { class: 'nav' + (over ? ' over' : ''), 'aria-label': t('Main menu', '주 메뉴') }, el('b', {}, el('a', { href: 'index.html' }, TITLE)),
    PAGES.map(([h, n]) => el('a', { href: h, 'aria-current': h === here ? 'page' : null }, n)),
    el('div', { class: 'lang', role: 'group', 'aria-label': 'Language / 언어' }, [['en', 'EN', 'English'], ['ko', 'KO', '한국어']].map(([l, n, f]) => el('button', { lang: l, title: f, 'aria-label': f, 'aria-pressed': String(KO === (l === 'ko')), onclick: () => KO !== (l === 'ko') && setLang(l) }, n)))));
  document.body.append(el('footer', {}, el('p', {}, t('These statistics come from reading public PDFs automatically, so individual papers can be off. Always check the official call before you submit. Rights to paper titles and texts belong to their authors.', '통계는 공개된 PDF를 자동으로 읽어 계산한 값이라 논문 한 편 단위로는 오차가 있습니다. 투고 전에는 반드시 학회의 공식 안내를 확인하세요. 논문 제목과 본문의 권리는 각 저자에게 있습니다.')),
    el('p', {}, el('a', { href: 'about.html' }, t('Method and limits', '만든 방법과 한계')), ' · ', el('a', { href: 'data/site.json' }, t('Data', '집계 데이터')), ' · ', el('a', { href: 'https://github.com/kimtaeyeong1229/conference_2026' }, 'GitHub'))));
  document.body.append(el('div', { id: 'tip', role: 'status' }));
  const fit = () => document.querySelectorAll('table:not([data-fit])').forEach(fitTable); fit(); new MutationObserver(fit).observe(document.body, { childList: true, subtree: true });
  document.addEventListener('click', () => tip(), true); addEventListener('scroll', () => tip(), { passive: true }); // 터치로 띄운 설명은 다른 곳을 누르거나 밀면 닫는다
}
// 툴팁: 제목은 외부 데이터이므로 텍스트 노드로만 넣는다
export function tip(ev, title, lines = []) {
  const t = $('#tip'); if (!title) { t.style.display = 'none'; return; }
  t.replaceChildren(el('b', {}, title), ...lines.map(l => el('div', {}, l))); t.style.display = 'block';
  const r = ev.target?.getBoundingClientRect?.(), x = ev.clientX ?? r.left + r.width / 2, y = ev.clientY ?? r.top;
  t.style.left = Math.max(8, Math.min(innerWidth - t.offsetWidth - 8, x + 14)) + 'px'; t.style.top = (y + 18 + t.offsetHeight > innerHeight ? y - t.offsetHeight - 12 : y + 18) + 'px';
}
export const hover = (n, title, lines) => { n.setAttribute('tabindex', 0); n.setAttribute('aria-label', [title, ...lines].join(', ')); for (const e of ['pointermove', 'focus', 'click']) n.addEventListener(e, v => tip(v, title, lines)); n.addEventListener('pointerleave', v => v.pointerType !== 'touch' && tip()); n.addEventListener('blur', () => tip()); return n; };

/** 휴대폰 폭이면 그래프를 좁은 규격으로 그린다 (가로로 밀지 않아도 다 보이게) */
const phone = matchMedia('(max-width:639px)'), narrow = () => phone.matches;
/** 화면을 돌려 휴대폰 폭을 넘나들면 그래프를 새 폭에 맞춰 다시 그린다 */
export const onTurn = go => phone.addEventListener('change', () => go());
/** 휴대폰에서 표가 옆으로 잘리지 않게, 칸마다 열 이름을 달아 둔다. 펼치는 표(fold)는 줄마다 여닫는 단추를 붙인다. 모양은 style.css가 정한다. */
function fitTable(tb) {
  if (tb.dataset.fit) return; tb.dataset.fit = 1;
  const H = [...tb.querySelectorAll('thead th')].map(h => h.textContent), fold = tb.classList.contains('fold'), key = +tb.dataset.key || 0;
  if (!fold && !tb.classList.contains('stack')) return void tb.classList.add('fit');
  tb.querySelectorAll('tbody tr').forEach((tr, i) => {
    [...tr.cells].forEach((c, j) => { if (j) c.dataset.l = H[j]; if (j && j === key) c.classList.add('key'); });
    if (!fold) return;
    const b = el('button', { class: 'tg', 'aria-label': t('Details for ', '자세히: ') + tr.cells[0].textContent }), set = o => { tr.classList.toggle('open', o); b.setAttribute('aria-expanded', String(o)); };
    tr.cells[0].append(b); set(!i); tr.addEventListener('click', e => { if (innerWidth < 960 && !e.target.closest('a')) set(!tr.classList.contains('open')); });
  });
}
export function ticks(max, n = 4) { const p = 10 ** Math.floor(Math.log10(max / n || 1)), s = [1, 2, 2.5, 5, 10].map(k => k * p).find(k => max / k <= n) || p * 10; const o = []; for (let v = 0; v < max + s * .999; v += s) o.push(+v.toFixed(6)); return o; }

const half = x => t(`Middle half ${fmt(x.p25)}–${fmt(x.p75)}`, `가운데 절반 ${fmt(x.p25)}~${fmt(x.p75)}`);
/** 연도별 분포: 가운데 절반(25~75%) 막대 + 중앙값 점. 한 지표에 한 장. */
export function yearChart(stats, metric) {
  const W = 300, H = 168, L = 38, B = 22, T = 14, d = YRS.map(y => dist(stats[y], metric));
  const tk = ticks(Math.max(...d.filter(Boolean).map(x => x.p75)) * 1.05 || 1, 3), top = tk.at(-1), Y = v => H - B - (H - B - T) * v / top, X = i => L + (W - L) * (i + .5) / 5;
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, role: 'group', 'aria-label': t(`${ML[metric]} by year`, `${ML[metric]} 연도별 분포`) });
  tk.forEach(v => s.append(el('line', { x1: L, x2: W, y1: Y(v), y2: Y(v), stroke: 'var(--grid)' }), el('text', { x: L - 6, y: Y(v) + 4, 'text-anchor': 'end' }, v.toLocaleString())));
  let path = '', prev = false;
  d.forEach((x, i) => { if (x) { path += `${prev ? 'L' : 'M'}${X(i)} ${Y(x.median)}`; } prev = !!x || prev; });
  d.forEach((x, i) => { s.append(el('text', { x: X(i), y: H - 5, 'text-anchor': 'middle' }, YRS[i])); if (x) s.append(el('rect', { x: X(i) - 9, width: 18, y: Y(x.p75), height: Math.max(3, Y(x.p25) - Y(x.p75)), rx: 4, fill: 'var(--s1w)' })); });
  s.append(el('path', { d: path, fill: 'none', stroke: 'var(--s1)', 'stroke-width': 2, 'stroke-linejoin': 'round' }));
  const last = d.findLastIndex(Boolean);
  d.forEach((x, i) => {
    if (!x) return;
    s.append(el('circle', { cx: X(i), cy: Y(x.median), r: 5, fill: 'var(--s1)', stroke: 'var(--card)', 'stroke-width': 2 }));
    if (i === last) s.append(el('text', { class: 'n', x: X(i), y: Y(x.p75) - 6, 'text-anchor': 'middle' }, fmt(x.median)));
    s.append(hover(el('rect', { class: 'hit', x: X(i) - 26, y: T, width: 52, height: H - B - T }), t(`${YRS[i]} median ${fmt(x.median)}`, `${YRS[i]}년 중앙값 ${fmt(x.median)}`), [half(x), t('Mean ', '평균 ') + fmt(x.mean), papers(x.n)]));
  });
  return s;
}
/** 학회 비교: 가로 범위 막대. rows=[{name,href,m}] */
export function rangeChart(rows, metric) {
  const N = narrow(), R = 30, L = N ? 104 : 112, W = N ? 340 : 860, T = 26, H = T + rows.length * R + 8, tk = ticks(Math.max(...rows.map(r => r.m?.p90 || 0)) || 1, N ? 3 : 6), top = tk.at(-1), X = v => L + (W - L - 46) * v / top;
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, style: N ? null : 'min-width:560px', role: 'group', 'aria-label': t(`${ML[metric]} by venue`, `${ML[metric]} 학회별 분포`) });
  tk.forEach(v => s.append(el('line', { x1: X(v), x2: X(v), y1: T - 6, y2: H - 6, stroke: 'var(--grid)' }), el('text', { x: X(v), y: 12, 'text-anchor': 'middle' }, v.toLocaleString())));
  rows.forEach((r, i) => {
    const y = T + i * R + R / 2, m = r.m;
    s.append(el('text', { class: 'n', x: 0, y: y + 5 }, r.name));
    if (!m) { s.append(el('text', { x: L, y: y + 4 }, r.why)); return; }
    s.append(el('line', { x1: X(m.p10), x2: X(m.p90), y1: y, y2: y, stroke: 'var(--s1)', 'stroke-width': 1.5, opacity: .55 }),
      el('rect', { x: X(m.p25), width: Math.max(3, X(m.p75) - X(m.p25)), y: y - 7, height: 14, rx: 4, fill: 'var(--s1w)' }),
      el('circle', { cx: X(m.median), cy: y, r: 5, fill: 'var(--s1)', stroke: 'var(--card)', 'stroke-width': 2 }),
      el('text', { class: 'val', x: X(m.p90) + 8, y: y + 4 }, fmt(m.median)),
      hover(el('rect', { class: 'hit', x: L, y: y - R / 2, width: W - L, height: R }), t(`${r.name} median ${fmt(m.median)}`, `${r.name} 중앙값 ${fmt(m.median)}`), [half(m), t(`10–90% ${fmt(m.p10)}–${fmt(m.p90)}`, `10~90% ${fmt(m.p10)}~${fmt(m.p90)}`), papers(m.n)]));
  });
  return s;
}
const words = n => t(`${n.toLocaleString()} words`, `${n.toLocaleString()}단어`);
/** 섹션 구성: 논문에 나오는 순서대로, 유형별 평균 단어 수 */
export function sectionChart(sc, names) {
  const A = [...sc.types].filter(x => x.share >= .03).sort((a, b) => a.pos - b.pos), N = narrow(), R = 32, L = N ? 112 : t(148, 128), W = N ? 340 : 700, H = A.length * R + 4, top = Math.max(...A.map(x => x.mean)), X = v => (W - L - (N ? 66 : 190)) * v / top;
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, style: N ? null : 'min-width:520px', role: 'group', 'aria-label': t('Mean words by section type', '섹션 유형별 평균 단어 수') });
  A.forEach((x, i) => {
    const y = i * R + R / 2;
    s.append(...[el('text', { class: 'n', x: 0, y: y + 5 }, names[x.id]), el('rect', { x: L, y: y - 9, width: Math.max(3, X(x.mean)), height: 18, rx: 4, fill: 'var(--s1)', opacity: x.share < .5 ? .45 : 1 }),
      el('text', { class: 'val', x: L + X(x.mean) + 8, y: y + 4 }, words(x.mean)), N ? null : el('text', { x: W, y: y + 4, 'text-anchor': 'end' }, t(`${Math.round(x.share * 100)}% of papers`, `논문의 ${Math.round(x.share * 100)}%`)),
      hover(el('rect', { class: 'hit', x: 0, y: y - R / 2, width: W, height: R }), t(`${names[x.id]}: mean ${words(x.mean)}`, `${names[x.id]} 평균 ${words(x.mean)}`), [half(x), t(`In ${Math.round(x.share * 100)}% of papers`, `이 섹션이 있는 논문 ${Math.round(x.share * 100)}%`), t('Common titles: ', '자주 쓰는 제목: ') + x.names.join(', ')])].filter(Boolean));
  });
  return s;
}
const RN = { page_limit: ['Page limit', '분량'], template: ['Template and appendix', '양식과 부록'], author_limits: ['Author and submission limits', '저자와 투고 편수 제한'], reviewer_duty: ['Reviewing duty', '리뷰어 의무'], anonymity: ['Anonymity and preprints', '익명성과 사전 공개'], dual_submission: ['Dual submission', '중복 투고'], llm_policy: ['AI use', 'AI 사용'], required_sections: ['Required sections and checklists', '필수 항목과 체크리스트'], dates: ['Dates', '일정'], process: ['Review process and fees', '심사 절차와 비용'], presentation: ['Presentation and registration', '발표와 등록'], desk_reject: ['Desk rejection', '심사 없이 거절되는 경우'], new_in_2027: ['What changed', '이번에 달라진 점'] };
export const RF = Object.fromEntries(Object.entries(RN).map(([k, [e, o]]) => [k, t(e, o)]));
const ED = { ARR: ['All ARR venues', 'ARR 공통'], 'ACL 공통': ['All ACL venues', 'ACL 공통'], 'ISCA 공통': ['All ISCA venues', 'ISCA 공통'], 'RAS 공통': ['All IEEE RAS venues', 'RAS 공통'] };
const edition = e => ED[e] ? t(...ED[e]) : t(`${e} rule`, `${e}년 기준`);
/** 규칙 목록. 27년판이 아닌 근거에는 연도를 붙인다. */
export const ruleList = a => el('ul', { class: 'rules' }, a.map(r => el('li', {}, r.text, ' ', +r.edition !== 2027 && r.url ? el('span', { class: 'tag' }, edition(r.edition)) : null, r.url ? el('a', { href: r.url, target: '_blank', rel: 'noopener', class: 'src' }, t('Source', '출처')) : null)));

const doy = s => { const d = new Date(s + 'T00:00Z'); return (d - Date.UTC(d.getUTCFullYear(), 0, 1)) / 864e5; };
/** 전형적인 1년: 22~26년 회차의 투고 마감과 개최를 한 해 위에 겹쳐 그린다 */
export function yearStrip(rows) {
  const N = narrow(), L = N ? 104 : 112, W = N ? 340 : 900, R = 34, T = 26, H = T + rows.length * R + 6, X = d => L + (W - L - 8) * d / 366;
  const s = el('svg', { viewBox: `0 0 ${W} ${H}`, style: N ? null : 'min-width:640px', role: 'group', 'aria-label': t('Submission deadlines and conference dates by month', '월별 투고 마감과 개최 시기') });
  for (let m = 0; m < 12; m++) { const a = X(doy(`2024-${String(m + 1).padStart(2, '0')}-01`)); s.append(el('line', { x1: a, x2: a, y1: 18, y2: H, stroke: 'var(--grid)' }), el('text', { x: a + (N ? 2 : 5), y: 12 }, N && m % 3 ? '' : month(m + 1))); }
  rows.forEach((r, i) => {
    const y = T + i * R + R / 2; s.append(el('text', { class: 'n', x: 0, y: y + 5 }, r.name));
    r.ed.forEach(e => {
      const o = .3 + .175 * (e.year - 2022), a = X(doy(e.start)), b = Math.max(X(doy(e.end)), a + (N ? 4 : 6)), c = X(doy(e.submit));
      s.append(hover(el('rect', { x: a, y: y - 7, width: b - a, height: 14, rx: 3, fill: 'var(--s1)', opacity: o }), t(`${r.name} ${e.year} conference`, `${r.name} ${e.year} 개최`), [t(`${range(e.start, e.end)}, ${e.start.slice(0, 4)}`, `${e.start.slice(0, 4)}년 ${range(e.start, e.end)}`), e.place]),
        hover(el('circle', { cx: c, cy: y, r: N ? 4.5 : 6, fill: 'var(--s2)', opacity: o, stroke: 'var(--card)', 'stroke-width': 1.5 }), t(`${r.name} ${e.year} deadline`, `${r.name} ${e.year} 투고 마감`), [ymd(e.submit)]));
    });
  });
  return s;
}
export const stripLegend = () => el('ul', { class: 'legend' }, el('li', {}, el('i', { style: 'background:var(--s2)' }), t('Submission deadline', '투고 마감')), el('li', {}, el('i', { style: 'background:var(--s1);border-radius:3px' }), t('Conference', '개최')), el('li', {}, t('Darker means more recent (2022→2026)', '색이 진할수록 최근 회차(2022→2026)')));

/** 논문 지도. 바탕은 항상 어둡고, 분야별 색 다섯 가지만 쓴다. */
export class PaperMap {
  constructor(cv, data, site, { interactive = false, embed = false, onPick, onHover } = {}) {
    Object.assign(this, { cv, d: data, site, k: 1, cx: .5, cy: .5, on: null, sel: -1 });
    this.f = site.order.map(v => MAPC[site.cycles[v].field]); this.ctx = cv.getContext('2d');
    new ResizeObserver(() => this.draw()).observe(cv);
    if (!interactive) return;
    const pt = new Map(); let moved = 0, pinch = 0;
    cv.addEventListener('wheel', e => { if (embed && !e.ctrlKey && !e.metaKey) return; e.preventDefault(); // 본문 속 지도는 쪽 스크롤을 막지 않는다
      this.zoom(Math.exp(-e.deltaY * .0015), e.offsetX, e.offsetY); }, { passive: false });
    cv.addEventListener('pointerdown', e => { cv.setPointerCapture(e.pointerId); pt.set(e.pointerId, [e.offsetX, e.offsetY]); moved = 0; pinch = 0; });
    cv.addEventListener('pointermove', e => {
      const p = pt.get(e.pointerId);
      if (!p) { const i = this.near(e.offsetX, e.offsetY); cv.style.cursor = i < 0 ? 'grab' : 'pointer'; onHover?.(e, i); return; }
      const dx = e.offsetX - p[0], dy = e.offsetY - p[1]; pt.set(e.pointerId, [e.offsetX, e.offsetY]); moved += Math.abs(dx) + Math.abs(dy);
      if (pt.size === 2) { const [a, b] = [...pt.values()], q = Math.hypot(a[0] - b[0], a[1] - b[1]); if (pinch) this.zoom(q / pinch, (a[0] + b[0]) / 2, (a[1] + b[1]) / 2); pinch = q; }
      else { const s = this.s(); this.cx -= dx / s; this.cy -= dy / s; this.draw(); }
    });
    for (const n of ['pointerup', 'pointercancel']) cv.addEventListener(n, e => { if (n === 'pointerup' && moved < 6 && pt.size === 1) { const i = this.near(e.offsetX, e.offsetY, 14); if (i >= 0) onPick?.(i); } pt.delete(e.pointerId); pinch = 0; });
    cv.addEventListener('pointerleave', e => onHover?.(e, -1));
  }
  s() { return Math.min(this.cv.clientWidth, this.cv.clientHeight) * .96 * this.k; }
  xy(i) { const s = this.s(); return [(this.d.x[i] / 4095 - this.cx) * s + this.cv.clientWidth * (this.ox ?? .5), (this.d.y[i] / 4095 - this.cy) * s + this.cv.clientHeight / 2]; }
  zoom(f, px, py) { const s = this.s(), k = Math.max(.8, Math.min(40, this.k * f)), W = this.cv.clientWidth * (this.ox ?? .5), H = this.cv.clientHeight / 2; const ux = this.cx + ((px ?? W) - W) / s, uy = this.cy + ((py ?? H) - H) / s; this.k = k; const t = this.s(); this.cx = ux - ((px ?? W) - W) / t; this.cy = uy - ((py ?? H) - H) / t; this.draw(); }
  near(x, y, r = 10) { let b = -1, bd = r * r; for (let i = 0; i < this.d.n; i++) { if (this.on && !this.on[i]) continue; const [a, c] = this.xy(i), q = (a - x) ** 2 + (c - y) ** 2; if (q < bd) { bd = q; b = i; } } return b; }
  draw() { if (!this.raf) this.raf = requestAnimationFrame(() => { this.raf = 0; this.paint(); }); }
  paint() {
    const { cv, ctx, d } = this, D = Math.min(devicePixelRatio || 1, 2), W = cv.clientWidth, H = cv.clientHeight; if (!W) return;
    if (cv.width !== W * D | 0 || cv.height !== H * D | 0) { cv.width = W * D | 0; cv.height = H * D | 0; }
    ctx.setTransform(D, 0, 0, D, 0, 0); ctx.clearRect(0, 0, W, H);
    const r = Math.min(5, (d.n > 8000 ? .85 : 1.5) * Math.sqrt(this.k) * Math.max(.8, Math.min(W, H) / 600));
    const pass = (test, col, a, q) => { ctx.globalAlpha = a; const g = new Map(); for (let i = 0; i < d.n; i++) if (test(i)) { const [x, y] = this.xy(i); if (x < -5 || y < -5 || x > W + 5 || y > H + 5) continue; const c = col || (this.ft ? this.ft[d.t[i]] : this.f[d.v[i]]); if (!g.has(c)) g.set(c, new Path2D()); const p = g.get(c); p.moveTo(x + q, y); p.arc(x, y, q, 0, 6.3); } for (const [c, p] of g) { ctx.fillStyle = c; ctx.fill(p); } };
    if (this.on) { pass(i => !this.on[i], '#5b6478', .35, r * .8); pass(i => this.on[i], null, .95, r * (this.big || 1.25)); } else pass(() => true, null, .72, r);
    ctx.globalAlpha = 1;
    if (this.sel >= 0) { const [x, y] = this.xy(this.sel); ctx.beginPath(); ctx.arc(x, y, r + 6, 0, 6.3); ctx.strokeStyle = '#fff'; ctx.lineWidth = 2.5; ctx.stroke(); }
    if (this.labels) {
      ctx.font = '600 13px -apple-system,"Apple SD Gothic Neo",sans-serif'; ctx.textAlign = 'center'; const used = [];
      for (const l of this.labels) { const s = this.s(), x = (l.x / 4095 - this.cx) * s + W * (this.ox ?? .5), y = (l.y / 4095 - this.cy) * s + H / 2, w = ctx.measureText(l.t).width / 2 + 6; if (x < w || x > W - w || y < 14 || y > H - 44 || used.some(u => Math.abs(u[0] - x) < u[2] + w && Math.abs(u[1] - y) < 20)) continue; used.push([x, y, w]); ctx.lineWidth = 4; ctx.strokeStyle = 'rgba(11,14,21,.85)'; ctx.lineJoin = 'round'; ctx.strokeText(l.t, x, y); ctx.fillStyle = '#fff'; ctx.fillText(l.t, x, y); }
    }
  }
}
export const loadMap = () => getJSON('data/map.json');
export const loadPapers = () => getJSON('data/papers.json');
/** 2026년에 열리지 않은 학회의 가장 최근 회차. 좌표는 2026년 지도에 맞춰 두었다 */
export const loadLatest = v => getJSON(`data/latest_${v}.json`);
/** 주제 이름표 위치 = 그 주제 논문 좌표의 중앙값 */
export function topicLabels(d, site) { const g = new Map(); for (let i = 0; i < d.n; i++) { const t = d.t[i]; if (!g.has(t)) g.set(t, [[], []]); g.get(t)[0].push(d.x[i]); g.get(t)[1].push(d.y[i]); } const med = a => a.sort((p, q) => p - q)[a.length >> 1]; return [...g].filter(([t]) => site.topics[t].id !== 'etc').sort((a, b) => b[1][0].length - a[1][0].length).map(([t, [x, y]]) => ({ t: site.topics[t].name, x: med(x), y: med(y), n: x.length, id: t })); }
export const mapLegend = site => el('ul', { class: 'legend' }, site.fields.map(([k, n]) => el('li', {}, el('i', { style: `background:${MAPC[k]}` }), n)));
