/* AI 손님 메뉴판 빌더 — front-end controller (vanilla JS, no build step). */
(() => {
  'use strict';

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const state = {
    meta: null,
    presets: [],
    menuCategories: [],
    store: null,
    items: [],
    presetId: null,
    analysis: null,
    selectedItemId: null,
    quadrantFilter: 'all',
    popFormat: 'a4',
    copyTab: 'naver_place',
    analyzeSeq: 0,
    analyzeTimer: null,
    lastAnalysedHash: '',
  };

  // ------------------------------------------------------------- helpers
  const esc = (value) => String(value ?? '')
    .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
  const krw = (n) => Number(n || 0).toLocaleString('ko-KR');
  const pct = (n, digits = 1) => `${Number(n || 0).toFixed(digits)}%`;
  const clamp = (v, lo, hi) => Math.max(lo, Math.min(hi, v));
  const round1 = (v) => Math.round(v * 10) / 10;

  function toast(message) {
    const el = $('#toast');
    el.textContent = message;
    el.classList.add('show');
    clearTimeout(toast._timer);
    toast._timer = setTimeout(() => el.classList.remove('show'), 2200);
  }

  async function copyText(text) {
    try {
      if (navigator.clipboard && window.isSecureContext) {
        await navigator.clipboard.writeText(text);
        return true;
      }
    } catch (err) { /* fall through to legacy copy */ }
    try {
      const ta = document.createElement('textarea');
      ta.value = text;
      ta.style.position = 'fixed';
      ta.style.opacity = '0';
      document.body.appendChild(ta);
      ta.focus();
      ta.select();
      const ok = document.execCommand('copy');
      document.body.removeChild(ta);
      return ok;
    } catch (err) { return false; }
  }

  function encodeState(obj) {
    const bytes = new TextEncoder().encode(JSON.stringify(obj));
    let bin = '';
    bytes.forEach((b) => { bin += String.fromCharCode(b); });
    return btoa(bin).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
  }

  function decodeState(token) {
    try {
      const b64 = token.replace(/-/g, '+').replace(/_/g, '/');
      const bin = atob(b64 + '='.repeat((4 - (b64.length % 4)) % 4));
      const bytes = Uint8Array.from(bin, (c) => c.charCodeAt(0));
      return JSON.parse(new TextDecoder().decode(bytes));
    } catch (err) { return null; }
  }

  // ------------------------------------------------------------ init
  document.addEventListener('DOMContentLoaded', init);

  async function init() {
    bindStaticEvents();
    try {
      const res = await fetch('/api/meta');
      if (!res.ok) throw new Error('meta ' + res.status);
      state.meta = await res.json();
    } catch (err) {
      $('#status-chips').innerHTML = '<span class="chip">서버에 연결하지 못했습니다</span>';
      return;
    }
    state.presets = state.meta.presets || [];
    state.menuCategories = state.meta.menu_categories || [];
    renderStatusChips(state.meta.genrank);
    renderPresets();

    const fromHash = loadFromHash();
    if (fromHash) {
      renderStoreFields();
      renderMenu();
      updateMenuSummary();
      renderPresets();
      analyze({ force: true });
    } else if (state.presets.length) {
      applyPreset(state.presets[0]);
    }
  }

  function bindStaticEvents() {
    $('#store-name').addEventListener('input', (e) => { state.store.name = e.target.value; scheduleAnalyze(); });
    $('#store-tagline').addEventListener('input', (e) => { state.store.tagline = e.target.value; scheduleAnalyze(); });
    $('#store-type').addEventListener('input', (e) => { state.store.type_label = e.target.value; scheduleAnalyze(); });
    $('#store-region').addEventListener('input', (e) => { state.store.region = e.target.value; scheduleAnalyze(); });
    $('#store-target').addEventListener('input', (e) => {
      const v = Number(e.target.value);
      state.store.target_margin_rate = Number.isFinite(v) && v > 0 ? v : null;
      scheduleAnalyze();
    });
    $('#menu-list').addEventListener('input', onMenuInput);
    $('#menu-list').addEventListener('change', onMenuInput);
    $('#menu-list').addEventListener('click', onMenuClick);
    $('#add-item').addEventListener('click', addItem);
    $('#analyze-btn').addEventListener('click', () => analyze({ force: true }));
    $('#quadrant-filters').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-quad]');
      if (!btn) return;
      state.quadrantFilter = btn.dataset.quad;
      renderAnalysis();
    });
    $('#matrix-index').addEventListener('click', (e) => {
      const btn = e.target.closest('[data-id]');
      if (btn) selectItem(btn.dataset.id, true);
    });
    $('#item-cards').addEventListener('click', (e) => {
      const card = e.target.closest('[data-id]');
      if (card) selectItem(card.dataset.id, false);
    });
    $('#output-tabs').addEventListener('click', (e) => {
      const tab = e.target.closest('.tab');
      if (!tab) return;
      switchOutputTab(tab.dataset.tab);
    });
    $$('#tab-pop .seg').forEach((seg) => seg.addEventListener('click', () => {
      state.popFormat = seg.dataset.format;
      $$('#tab-pop .seg').forEach((s) => s.classList.toggle('active', s === seg));
      renderPop();
    }));
    $('#print-btn').addEventListener('click', printPop);
    $('#copy-tabs').addEventListener('click', (e) => {
      const tab = e.target.closest('.tab');
      if (!tab) return;
      state.copyTab = tab.dataset.copy;
      $$('#copy-tabs .tab').forEach((t) => {
        const on = t === tab;
        t.classList.toggle('active', on);
        t.setAttribute('aria-selected', on ? 'true' : 'false');
      });
      renderCopyTab();
    });
    $('#copy-btn').addEventListener('click', async () => {
      const text = $('#copy-text').value || '';
      if (!text) return;
      const ok = await copyText(text);
      toast(ok ? '소개 문구를 복사했어요' : '복사에 실패했어요 — 직접 선택해 복사해 주세요');
    });
    $('#save-png-btn').addEventListener('click', saveSharePng);
    $('#share-link-btn').addEventListener('click', copyShareLink);
    $('#web-share-btn').addEventListener('click', webShare);
    $('#status-detail-btn').addEventListener('click', toggleStatusDetail);
    window.addEventListener('resize', () => { scalePop(); });
    window.addEventListener('hashchange', () => {
      if (loadFromHash()) {
        renderStoreFields(); renderMenu(); updateMenuSummary(); renderPresets(); analyze({ force: true });
      }
    });
    if (navigator.share) $('#web-share-btn').classList.remove('hidden');
  }

  // ------------------------------------------------------------ status
  function renderStatusChips(genrank) {
    if (!genrank) return;
    const sourceMap = { live: '실시간 연동', cache: '실시간 연동(캐시)', stale: '저장 데이터', snapshot: '저장된 스냅샷' };
    const isLive = ['live', 'cache'].includes(genrank.source);
    const chips = [
      `<span class="chip">📅 ${esc(genrank.week_label || '측정 주')}${genrank.edition ? ' · ' + esc(genrank.edition) : ''}</span>`,
      `<span class="chip">🧪 방법론 v${esc(genrank.methodology_version || '-')}</span>`,
      `<span class="chip chip-source ${isLive ? 'live' : 'snapshot'}" title="${genrank.key_present ? 'GENRANK_API_KEY가 서버에 설정되어 있습니다' : 'GENRANK_API_KEY 없이 저장된 스냅샷으로 동작합니다'}">${isLive ? '●' : '○'} ${esc(sourceMap[genrank.source] || genrank.source)}</span>`,
      '<span class="chip chip-src-credit">출처: GenRank.com</span>',
    ];
    $('#status-chips').innerHTML = chips.join('');
    $('#footer-week').textContent = `${genrank.week_label || ''}${genrank.edition ? ' (' + genrank.edition + ')' : ''}`;
    $('#footer-method').textContent = `방법론 v${genrank.methodology_version || '-'}`;
    $('#footer-source').textContent = '출처: GenRank.com';
  }

  function updateMetaFromAnalysis(meta) {
    if (!meta || !state.meta) return;
    const g = { ...state.meta.genrank, ...meta };
    state.meta.genrank = g;
    renderStatusChips(g);
  }

  async function toggleStatusDetail() {
    const box = $('#status-detail');
    if (!box.classList.contains('hidden')) { box.classList.add('hidden'); return; }
    box.classList.remove('hidden');
    box.innerHTML = '상태를 불러오는 중…';
    try {
      const res = await fetch('/api/genrank/status');
      const s = await res.json();
      const q = s.quota || {};
      box.innerHTML = `
        <div><b>모드</b> ${s.key_present ? '실시간 API 사용 가능 (서버에 키 설정됨)' : '저장된 스냅샷 모드 (키 없음)'} · API v${esc(s.api_version)} · ${esc(s.language)}</div>
        <div><b>한도</b> 분당 ${q.minute_remaining ?? '-'}/${q.minute_limit ?? '-'} · 오늘 ${q.day_remaining ?? '-'}/${q.day_limit ?? '-'} · 이번 달 ${q.month_remaining ?? '-'}/${q.month_limit ?? '-'}</div>
        <div><b>이번 서버 세션</b> 실시간 호출 ${s.stats.live_calls}회(성공 ${s.stats.live_ok}) · 캐시 적중 ${s.stats.cache_hits}회 · 스냅샷 대체 ${s.stats.snapshot_fallbacks}회</div>
        <div><b>스냅샷</b> ${esc(s.snapshot.week_start || '-')} · 생성 ${esc(s.snapshot.generated_at || '-')} · 항목 ${s.snapshot.entries}개</div>
        <div><b>캐시</b> TTL ${Math.round((s.cache.ttl_seconds || 0) / 3600)}시간 · 요청 간격 ${s.cache.rate_interval_seconds}초 · 메모리 ${s.cache.entries_in_memory}건</div>
        <div class="hint">키 원문은 서버에서만 쓰이며 브라우저로 전송되지 않습니다. GenRank.com API v2 · ${esc(s.base_url)}</div>`;
    } catch (err) {
      box.textContent = '상태를 불러오지 못했습니다.';
    }
  }

  // ----------------------------------------------------------- presets
  function renderPresets() {
    $('#preset-grid').innerHTML = state.presets.map((p) => `
      <button type="button" class="preset-card ${state.presetId === p.id ? 'active' : ''}" data-preset="${esc(p.id)}" aria-pressed="${state.presetId === p.id}">
        <span class="preset-emoji" aria-hidden="true">${esc(p.emoji)}</span>
        <span><span class="preset-title">${esc(p.title)}</span><span class="preset-sub">${esc(p.subtitle)} · ${p.items.length}개 메뉴</span></span>
      </button>`).join('');
    $$('#preset-grid .preset-card').forEach((btn) => btn.addEventListener('click', () => {
      const preset = state.presets.find((p) => p.id === btn.dataset.preset);
      if (preset) applyPreset(JSON.parse(JSON.stringify(preset)));
    }));
  }

  function applyPreset(preset) {
    state.presetId = preset.id;
    state.store = { ...preset.store };
    state.items = preset.items.map((it) => ({ ...it }));
    state.selectedItemId = null;
    state.quadrantFilter = 'all';
    history.replaceState(null, '', location.pathname + location.search);
    renderPresets();
    renderStoreFields();
    renderMenu();
    updateMenuSummary();
    analyze({ force: true });
  }

  function renderStoreFields() {
    const s = state.store || {};
    $('#store-name').value = s.name || '';
    $('#store-tagline').value = s.tagline || '';
    $('#store-type').value = s.type_label || '';
    $('#store-region').value = s.region || '';
    $('#store-target').value = s.target_margin_rate || '';
  }

  // -------------------------------------------------------- menu editor
  function categoryOptions(selected) {
    return state.menuCategories.map((c) =>
      `<option value="${esc(c.id)}" ${c.id === selected ? 'selected' : ''}>${esc(c.label)}</option>`).join('');
  }

  function renderMenu() {
    const rows = state.items.map((it) => {
      const rate = it.price > 0 ? round1((it.cost / it.price) * 100) : 0;
      return `
      <div class="menu-row ${it.signature ? 'is-sig' : ''}" data-id="${esc(it.id)}">
        <div class="cell cell-name"><input type="text" data-field="name" value="${esc(it.name)}" maxlength="40" aria-label="메뉴명" placeholder="메뉴명"></div>
        <div class="cell cell-cat"><select data-field="category" aria-label="분류">${categoryOptions(it.category)}</select></div>
        <div class="cell" data-label="판매가(원)"><input type="number" data-field="price" value="${Number(it.price) || 0}" min="0" step="500" inputmode="numeric" aria-label="판매가"></div>
        <div class="cell" data-label="원가(원)"><input type="number" data-field="cost" value="${Number(it.cost) || 0}" min="0" step="100" inputmode="numeric" aria-label="원가"></div>
        <div class="cell" data-label="원가율(%)"><input type="number" data-field="cost_rate" value="${rate}" min="0" max="100" step="0.1" inputmode="decimal" aria-label="원가율"></div>
        <div class="cell cell-sig">
          <label class="sig-toggle ${it.signature ? 'on' : ''}">
            <input type="checkbox" data-field="signature" ${it.signature ? 'checked' : ''} aria-label="시그니처 여부">
            <span>⭐ 시그니처</span>
          </label>
        </div>
        <div class="cell cell-del"><button type="button" class="row-del" data-action="delete" aria-label="메뉴 삭제" title="삭제">✕</button></div>
      </div>`;
    }).join('');
    $('#menu-list').innerHTML = rows || '<p class="empty-note">메뉴가 없습니다. “＋ 메뉴 추가”로 시작해 보세요.</p>';
  }

  function findItem(id) {
    return state.items.find((it) => it.id === id);
  }

  function onMenuInput(e) {
    const row = e.target.closest('.menu-row');
    if (!row) return;
    const item = findItem(row.dataset.id);
    if (!item) return;
    const field = e.target.dataset.field;
    if (!field) return;
    if (field === 'name') item.name = e.target.value;
    else if (field === 'category') item.category = e.target.value;
    else if (field === 'price') item.price = Math.max(0, Number(e.target.value) || 0);
    else if (field === 'cost') item.cost = Math.max(0, Number(e.target.value) || 0);
    else if (field === 'cost_rate') {
      const rate = clamp(Number(e.target.value) || 0, 0, 100);
      item.cost = Math.round((Number(item.price) || 0) * rate / 100);
      const costInput = row.querySelector('[data-field="cost"]');
      if (costInput) costInput.value = item.cost;
    } else if (field === 'signature') {
      item.signature = e.target.checked;
      row.classList.toggle('is-sig', item.signature);
      e.target.closest('.sig-toggle').classList.toggle('on', item.signature);
    }
    // keep price / cost / cost_rate in sync
    if (field === 'price' || field === 'cost') {
      const rateInput = row.querySelector('[data-field="cost_rate"]');
      if (rateInput) rateInput.value = item.price > 0 ? round1(item.cost / item.price * 100) : 0;
    }
    updateMenuSummary();
    scheduleAnalyze();
  }

  function onMenuClick(e) {
    const btn = e.target.closest('[data-action="delete"]');
    if (!btn) return;
    const row = btn.closest('.menu-row');
    const id = row && row.dataset.id;
    if (!id) return;
    state.items = state.items.filter((it) => it.id !== id);
    if (state.selectedItemId === id) state.selectedItemId = null;
    renderMenu();
    updateMenuSummary();
    analyze({ force: true });
  }

  function addItem() {
    const id = 'm' + Date.now().toString(36);
    state.items.push({ id, name: '', category: 'dining', price: 0, cost: 0, signature: false });
    renderMenu();
    updateMenuSummary();
    const row = $(`.menu-row[data-id="${id}"]`);
    if (row) row.querySelector('[data-field="name"]').focus();
    scheduleAnalyze();
  }

  function updateMenuSummary() {
    const n = state.items.length;
    const priced = state.items.filter((it) => Number(it.price) > 0);
    const avg = priced.length ? priced.reduce((acc, it) => acc + (1 - (Number(it.cost) || 0) / Number(it.price)) * 100, 0) / priced.length : 0;
    const sig = state.items.filter((it) => it.signature).length;
    $('#menu-summary').textContent = `메뉴 ${n}개 · 평균 마진율 ${pct(avg)} · 시그니처 ${sig}개`;
  }

  // ------------------------------------------------------------ analyze
  function scheduleAnalyze() {
    clearTimeout(state.analyzeTimer);
    state.analyzeTimer = setTimeout(() => analyze({ force: false }), 650);
  }

  function payload() {
    const s = state.store || {};
    return {
      store: {
        name: s.name || '',
        tagline: s.tagline || '',
        type_label: s.type_label || '',
        region: s.region || '',
        preset_id: s.preset_id || null,
        target_margin_rate: s.target_margin_rate == null || s.target_margin_rate === '' ? null : Number(s.target_margin_rate),
      },
      items: state.items.map((it) => ({
        id: it.id,
        name: it.name || '메뉴',
        category: it.category || 'dining',
        price: Number(it.price) || 0,
        cost: Number(it.cost) || 0,
        signature: !!it.signature,
      })),
    };
  }

  async function analyze({ force = false } = {}) {
    if (!state.store) return;
    if (!force && !state.items.length) return;
    clearTimeout(state.analyzeTimer);
    const seq = ++state.analyzeSeq;
    const btn = $('#analyze-btn');
    btn.disabled = true;
    btn.textContent = 'GenRank 데이터 분석 중…';
    try {
      const res = await fetch('/api/analyze', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(payload()),
      });
      if (!res.ok) throw new Error('analyze ' + res.status);
      const data = await res.json();
      if (seq !== state.analyzeSeq) return;
      state.analysis = data;
      if (state.selectedItemId && !data.analysis.items.some((i) => i.id === state.selectedItemId)) state.selectedItemId = null;
      updateMetaFromAnalysis(data.meta);
      renderAnalysis();
      renderOutputs();
    } catch (err) {
      toast('분석에 실패했어요. 잠시 뒤 다시 시도해 주세요.');
    } finally {
      if (seq === state.analyzeSeq) {
        btn.disabled = false;
        btn.textContent = 'GenRank 데이터로 분석하기';
      }
    }
  }

  // ----------------------------------------------------------- analysis
  function orderedItems() {
    const items = (state.analysis && state.analysis.analysis.items) || [];
    return [...items].sort((a, b) => (b.fit_score ?? -1) - (a.fit_score ?? -1));
  }

  function renderAnalysis() {
    if (!state.analysis) return;
    const a = state.analysis.analysis;
    const warnings = state.analysis.warnings || [];

    const notice = $('#analysis-notice');
    if (warnings.length) {
      notice.classList.remove('hidden');
      notice.textContent = `일부 GenRank 데이터를 불러오지 못했습니다: ${warnings.join(' / ')}`;
    } else {
      notice.classList.add('hidden');
    }

    renderKpis(a);
    renderMatrix(a);
    renderPriority(a);
    renderQuadrantFilters(a);
    renderItemCards(a);
    renderTrendPanel(state.analysis.trends, a.summary.used_categories || []);
  }

  function renderKpis(a) {
    const s = a.summary;
    const q = s.quadrant_counts || {};
    const target = a.target_margin_rate;
    const diff = round1(s.avg_margin_rate - target);
    $('#kpi-row').innerHTML = `
      <div class="kpi"><div class="kpi-label">분석 메뉴</div><div class="kpi-value">${s.item_count}<small>개</small></div><div class="kpi-sub">시그니처 ${s.signature_count}개</div></div>
      <div class="kpi"><div class="kpi-label">평균 마진율</div><div class="kpi-value">${pct(s.avg_margin_rate)}</div><div class="kpi-sub">목표 ${pct(target, 0)} 대비 ${diff >= 0 ? '+' : ''}${diff}%p</div></div>
      <div class="kpi"><div class="kpi-label">평균 AI 적합도</div><div class="kpi-value">${s.avg_fit_score}<small>/100</small></div><div class="kpi-sub">기준선 ${a.fit_threshold} · ${a.margin_source === 'median' ? '마진 기준선=중앙값' : '마진 기준선=목표 마진율'}</div></div>
      <div class="kpi"><div class="kpi-label">4분면 분포</div>
        <div class="kpi-quads">
          <span><i class="legend-dot" style="background:#c2410c"></i>⭐ 스타 ${q.star || 0}</span>
          <span><i class="legend-dot" style="background:#15803d"></i>💰 마진 효자 ${q.margin_hero || 0}</span>
          <span><i class="legend-dot" style="background:#1d4ed8"></i>🤖 AI 유입 ${q.ai_driver || 0}</span>
          <span><i class="legend-dot" style="background:#6b7280"></i>🔧 개선 ${q.fix || 0}</span>
        </div>
      </div>`;
  }

  // ----------------------------------------------------------- matrix
  function renderMatrix(a) {
    const items = orderedItems();
    const numMap = new Map(items.map((it, i) => [it.id, i + 1]));
    const W = 680, H = 500, M = { l: 58, r: 20, t: 20, b: 48 };
    const pw = W - M.l - M.r, ph = H - M.t - M.b;
    const xMax = 100, yMax = 100;
    const tm = clamp(a.target_margin_rate, 5, 95);
    const ft = a.fit_threshold;
    const X = (r) => M.l + (clamp(r, 0, xMax) / xMax) * pw;
    const Y = (f) => M.t + (1 - clamp(f, 0, yMax) / yMax) * ph;

    const xT = X(tm), yT = Y(ft);
    const quads = [
      { key: 'ai_driver', x: M.l, y: M.t, w: xT - M.l, h: yT - M.t, fill: '#eaf0fc', label: '🤖 AI 유입 메뉴', anchor: 'start' },
      { key: 'star', x: xT, y: M.t, w: M.l + pw - xT, h: yT - M.t, fill: '#fdf0e2', label: '⭐ 스타 시그니처', anchor: 'end' },
      { key: 'fix', x: M.l, y: yT, w: xT - M.l, h: M.t + ph - yT, fill: '#f1efec', label: '🔧 개선 필요', anchor: 'start' },
      { key: 'margin_hero', x: xT, y: yT, w: M.l + pw - xT, h: M.t + ph - yT, fill: '#eaf5ec', label: '💰 마진 효자', anchor: 'end' },
    ];

    // bubbles with simple collision relaxation
    const pts = items.filter((it) => it.fit_score != null).map((it) => {
      const r = 12 + Math.min(9, Math.sqrt(Math.max(0, it.margin_krw)) / 52);
      return { id: it.id, num: numMap.get(it.id), name: it.name, x: X(it.margin_rate), y: Y(it.fit_score), r, color: it.quadrant_color || '#6b7280', quad: it.quadrant };
    });
    for (let iter = 0; iter < 60; iter++) {
      for (let i = 0; i < pts.length; i++) {
        for (let j = i + 1; j < pts.length; j++) {
          const p = pts[i], q = pts[j];
          let dx = q.x - p.x, dy = q.y - p.y;
          let dist = Math.sqrt(dx * dx + dy * dy) || 0.01;
          const min = p.r + q.r + 3;
          if (dist < min) {
            const push = (min - dist) / 2;
            dx /= dist; dy /= dist;
            p.x -= dx * push; p.y -= dy * push;
            q.x += dx * push; q.y += dy * push;
          }
        }
      }
      pts.forEach((p) => {
        p.x = clamp(p.x, M.l + p.r + 2, M.l + pw - p.r - 2);
        p.y = clamp(p.y, M.t + p.r + 2, M.t + ph - p.r - 2);
      });
    }

    const ticks = [0, 25, 50, 75, 100];
    const gridLines = ticks.map((t) => `
      <line x1="${X(t)}" y1="${M.t}" x2="${X(t)}" y2="${M.t + ph}" stroke="#e8ddcb" stroke-width="1"/>
      <text x="${X(t)}" y="${M.t + ph + 18}" text-anchor="middle" font-size="11" fill="#8b8073">${t}%</text>
      <line x1="${M.l}" y1="${Y(t)}" x2="${M.l + pw}" y2="${Y(t)}" stroke="#e8ddcb" stroke-width="1"/>
      <text x="${M.l - 8}" y="${Y(t) + 4}" text-anchor="end" font-size="11" fill="#8b8073">${t}</text>`).join('');

    const svg = `
    <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="마진율과 AI 트렌드 적합도 4분면 매트릭스">
      <rect x="${M.l}" y="${M.t}" width="${pw}" height="${ph}" rx="14" fill="#fffdf9" stroke="#e2d6c3"/>
      ${quads.map((q) => `<rect x="${q.x}" y="${q.y}" width="${Math.max(0, q.w)}" height="${Math.max(0, q.h)}" fill="${q.fill}" opacity="0.85"/>`).join('')}
      ${gridLines}
      <line x1="${xT}" y1="${M.t}" x2="${xT}" y2="${M.t + ph}" stroke="#7a2e3d" stroke-width="1.6" stroke-dasharray="6 5"/>
      <line x1="${M.l}" y1="${yT}" x2="${M.l + pw}" y2="${yT}" stroke="#7a2e3d" stroke-width="1.6" stroke-dasharray="6 5"/>
      <text x="${xT + 5}" y="${M.t + ph - 7}" font-size="11" font-weight="700" fill="#7a2e3d">목표 마진율 ${tm}%</text>
      <text x="${M.l + pw - 4}" y="${yT - 6}" text-anchor="end" font-size="11" font-weight="700" fill="#7a2e3d">AI 적합도 기준선 ${ft}</text>
      ${quads.map((q) => `<text x="${q.anchor === 'start' ? q.x + 10 : q.x + q.w - 10}" y="${q.y + 20}" text-anchor="${q.anchor}" font-size="13" font-weight="800" fill="#5b5046" opacity="0.9">${q.label}</text>`).join('')}
      <text x="${M.l + pw / 2}" y="${H - 10}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#5b5046">마진율 (%) →</text>
      <text x="16" y="${M.t + ph / 2}" text-anchor="middle" font-size="12.5" font-weight="700" fill="#5b5046" transform="rotate(-90 16 ${M.t + ph / 2})">AI 트렌드 적합도 →</text>
      ${pts.map((p) => `
        <g class="matrix-bubble ${state.selectedItemId === p.id ? 'selected' : ''}" data-id="${esc(p.id)}" tabindex="0" role="button" aria-label="${esc(p.name)} — ${esc(p.quad)}">
          <title>${esc(p.name)} · 마진/적합도 위치</title>
          <circle class="pt" cx="${p.x.toFixed(1)}" cy="${p.y.toFixed(1)}" r="${p.r.toFixed(1)}" fill="${p.color}" stroke="#fff" stroke-width="2.5" opacity="0.94"/>
          <text x="${p.x.toFixed(1)}" y="${(p.y + 4.5).toFixed(1)}" text-anchor="middle" font-size="${p.num > 9 ? 11 : 12.5}" font-weight="800" fill="#fff">${p.num}</text>
        </g>`).join('')}
    </svg>`;

    const plot = $('#matrix-plot');
    plot.innerHTML = svg;
    $$('.matrix-bubble', plot).forEach((g) => {
      g.addEventListener('click', () => selectItem(g.dataset.id, true));
      g.addEventListener('keydown', (e) => { if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); selectItem(g.dataset.id, true); } });
    });

    $('#matrix-legend').innerHTML = ['star', 'margin_hero', 'ai_driver', 'fix'].map((q) => {
      const map = { star: ['⭐ 스타 시그니처', '#c2410c'], margin_hero: ['💰 마진 효자', '#15803d'], ai_driver: ['🤖 AI 유입 메뉴', '#1d4ed8'], fix: ['🔧 개선 필요', '#6b7280'] };
      return `<span class="legend-pill"><i class="legend-dot" style="background:${map[q][1]}"></i>${map[q][0]}</span>`;
    }).join('');

    $('#matrix-index').innerHTML = items.map((it, i) => `
      <button type="button" data-id="${esc(it.id)}"><span class="idx-num" style="background:${it.quadrant_color || '#6b7280'}">${i + 1}</span>${esc(it.name)}</button>`).join('');
  }

  function selectItem(id, scroll) {
    state.selectedItemId = id;
    if (state.analysis) {
      renderMatrix(state.analysis.analysis);
      renderItemCards(state.analysis.analysis);
    }
    if (scroll) {
      const card = $(`.item-card[data-id="${id}"]`);
      if (card) card.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }

  // --------------------------------------------------------- priority
  function renderPriority(a) {
    const actions = a.summary.priority_actions || [];
    $('#priority-actions').innerHTML = actions.length ? actions.map((act) => `
      <div class="action-card">
        <span class="badge">${esc(act.badge)}</span>
        <div class="action-title">${esc(act.title)}</div>
        <div class="action-detail">${esc(act.detail)}</div>
      </div>`).join('') : '<p class="empty-note">메뉴를 입력하면 우선 액션이 여기에 나타납니다.</p>';

    const sets = a.set_suggestions || [];
    $('#set-suggestions').innerHTML = sets.length ? sets.map((s) => `
      <div class="set-card">
        <div class="set-title">🍽️ ${esc(s.label)}</div>
        <div class="set-detail">${esc(s.detail)}</div>
        <div class="set-detail">조연: ${esc(s.anchor.name)} (마진율 ${pct(s.anchor.margin_rate)}) · 주인공: ${esc(s.driver.name)} (AI 적합도 ${s.driver.fit_score})</div>
      </div>`).join('') : '<p class="empty-note">AI 유입 메뉴(마진 낮고 AI 적합도 높음)와 마진 효자·스타 메뉴가 함께 있으면 세트안을 계산해 드립니다.</p>';
  }

  // ------------------------------------------------------ item cards
  function renderQuadrantFilters(a) {
    const counts = { all: a.items.length, ...a.summary.quadrant_counts };
    const defs = [
      ['all', '전체'], ['star', '⭐ 스타 시그니처'], ['margin_hero', '💰 마진 효자'], ['ai_driver', '🤖 AI 유입 메뉴'], ['fix', '🔧 개선 필요'],
    ];
    $('#quadrant-filters').innerHTML = defs.map(([key, label]) =>
      `<button type="button" class="filter-chip ${state.quadrantFilter === key ? 'active' : ''}" data-quad="${key}">${label} ${counts[key] || 0}</button>`).join('');
  }

  function renderItemCards(a) {
    const ordered = orderedItems();
    const numMap = new Map(ordered.map((it, i) => [it.id, i + 1]));
    const filter = state.quadrantFilter;
    const list = ordered.filter((it) => filter === 'all' || it.quadrant === filter);
    if (!list.length) {
      $('#item-cards').innerHTML = '<p class="empty-note">이 사분면에 해당하는 메뉴가 없습니다.</p>';
      return;
    }
    $('#item-cards').innerHTML = list.map((it) => {
      const fb = it.fit_breakdown;
      const breakdown = fb ? `카테고리 활성도 ${fb.base_score} × 0.5 = ${fb.base_component} + 키워드 매칭 ${fb.match} × 50 = ${fb.match_component} → 적합도 ${it.fit_score}` : '';
      const evidence = renderEvidence(it, a);
      const actions = (it.actions || []).map((act) => `
        <div class="item-action ${esc(act.type)}"><strong>${esc(act.title)}</strong>${esc(act.detail)}</div>`).join('');
      return `
      <article class="item-card ${state.selectedItemId === it.id ? 'highlight' : ''}" data-id="${esc(it.id)}">
        <div class="item-card-head">
          <span class="item-num" style="background:${it.quadrant_color || '#6b7280'}">${numMap.get(it.id)}</span>
          <div>
            <div class="item-name">${esc(it.name)}${it.signature ? '<span class="sig-star">⭐</span>' : ''}</div>
            <div class="item-badges">
              <span class="item-badge q-${esc(it.quadrant)}">${esc(it.quadrant_emoji)} ${esc(it.quadrant_label)}</span>
              <span class="item-badge">${esc(it.category_label)}</span>
              ${it.signature ? '<span class="item-badge sig">시그니처</span>' : ''}
            </div>
          </div>
        </div>
        <div class="item-metrics">
          <div class="metric"><span>판매가</span><strong>${krw(it.price)}원</strong></div>
          <div class="metric"><span>원가(원가율)</span><strong>${krw(it.cost)}원 <small style="font-weight:600;color:var(--muted)">${pct(it.cost_rate)}</small></strong></div>
          <div class="metric"><span>마진</span><strong>${krw(it.margin_krw)}원 <small style="font-weight:600;color:var(--muted)">${pct(it.margin_rate)}</small></strong></div>
          <div class="metric"><span>AI 적합도</span><strong>${it.fit_score == null ? '—' : it.fit_score + '점'}</strong>
            <div class="fit-bar"><i style="width:${clamp(it.fit_score || 0, 0, 100)}%"></i></div></div>
        </div>
        <div class="evidence">${evidence}</div>
        ${it.pitch_line ? `<div class="pitch">“${esc(it.pitch_line)}”</div>` : ''}
        <div class="breakdown">${esc(breakdown)}</div>
        <div class="item-actions">${actions}</div>
      </article>`;
    }).join('');
  }

  function renderEvidence(it, a) {
    const ev = it.best_evidence;
    if (!ev) return '근거: <b>GenRank 키워드 매칭 없음</b> — 카테고리 활성도만 반영했습니다.';
    if (ev.type === 'entity') {
      const rank = ev.rank ? ` ${ev.rank}위` : '';
      const score = ev.entity_score != null ? ` (${ev.entity_score}점)` : '';
      const mention = ev.mentions != null ? ` · 4주간 AI 답변 ${ev.trials}개 중 ${ev.mentions}개에서 언급(${pct((ev.mention_rate || 0) * 100, 0)})` : '';
      return `근거: <b>GenRank ${esc(it.trend?.label || '')}${rank} ‘${esc(ev.name)}’</b>${score}${mention}`;
    }
    if (ev.type === 'answer') {
      return `근거: <b>AI 답변 6곳 중 ${ev.ai_mentions}곳</b>이 ‘${esc(ev.token)}’ 언급 · 질문 “${esc(ev.question || '')}”`;
    }
    if (ev.type === 'question') {
      return `근거: <b>GenRank 질문</b> “${esc(ev.text)}”에 ‘${esc((ev.matched_tokens || []).join(', '))}’ 포함`;
    }
    return '';
  }

  // ------------------------------------------------------- trend panel
  function deltaHtml(delta, prev) {
    if (delta == null) return '<span class="delta-flat">신규</span>';
    if (delta > 0) return `<span class="delta-up" title="지난주 ${prev}위 → 이번 주">▲${delta}</span>`;
    if (delta < 0) return `<span class="delta-down" title="지난주 ${prev}위 → 이번 주">▼${Math.abs(delta)}</span>`;
    return '<span class="delta-flat">–</span>';
  }

  function renderTrendPanel(trends, used) {
    const keys = used.length ? used : Object.keys(trends || {});
    const html = keys.map((key) => {
      const t = trends && trends[key];
      if (!t) return '';
      const m = t.metrics || {};
      const leader = (t.rankings || [])[0];
      const top5 = (t.rankings || []).slice(0, 5);
      const rows = (t.matrix_rows || []).slice(0, 3);
      const surfaces = t.surfaces || [];
      const result = t.result;
      const heat = rows.map((row) => `
        <tr>
          <td title="${esc(row.name)}">${esc(row.name)}</td>
          ${surfaces.map((s) => {
            const cell = (row.cells || []).find((c) => c.model_id === s.model_id);
            const val = cell ? cell.mentions : 0;
            const rate = cell && cell.trials ? val / cell.trials : 0;
            const alpha = clamp(0.12 + rate * 2.4, 0.12, 0.95);
            return `<td><span class="heat-cell" style="background:rgba(122,46,61,${alpha.toFixed(2)});color:${alpha > 0.5 ? '#fff' : '#3c332c'}">${val}</span></td>`;
          }).join('')}
        </tr>`).join('');
      const picksHtml = result ? (result.responses || []).map((r) => {
        const model = (result.models || []).find((x) => x.model_id === r.model_id) || {};
        const color = model.color || '#888';
        return `
          <div class="ai-pick" title="${esc(r.snippet || '')}">
            <div class="ai-pick-head"><i class="ai-dot" style="background:${color}"></i>${esc(r.ko)}<span class="ai-weight">${Math.round((model.weight || 0) * 100)}%</span></div>
            <div class="ai-pick-name ${r.first_pick ? '' : 'none'}">${r.first_pick ? '1위 ' + esc(r.first_pick) : '브랜드 이름 없음'}</div>
            <div class="ai-pick-snip">${esc(r.snippet || '')}</div>
          </div>`;
      }).join('') : '<p class="empty-note">이 카테고리의 대표 질문 답변을 불러오지 못했습니다.</p>';
      const tally = result && result.first_pick_tally ? result.first_pick_tally.slice(0, 6).map((x) =>
        `<span>${esc(x.name)} ${x.votes}표</span>`).join('') : '';

      return `
      <article class="trend-card">
        <div class="trend-head">
          <h4>${esc(t.label)} <span class="sub-note">${esc(t.name_ko && t.name_ko !== t.label ? t.name_ko : '')}</span></h4>
          ${leader ? `<span class="trend-chip">이번 주 1위 <b>${esc(leader.name)}</b>&nbsp;${leader.score}점&nbsp;${leader.delta == null ? '' : leader.delta > 0 ? '▲' + leader.delta : leader.delta < 0 ? '▼' + Math.abs(leader.delta) : '–'}</span>` : ''}
        </div>
        <div class="trend-metrics">
          <span class="trend-chip">질문 ${m.question_count ?? '-'}개</span>
          <span class="trend-chip">AI 언급률 ${pct((m.mention_rate || 0) * 100)} (${m.mentions ?? 0}/${m.trials ?? 0})</span>
          <span class="trend-chip">AI 확산 ${pct((m.ai_span || 0) * 100, 0)}</span>
          <span class="trend-chip">주간 평균 변동 ${m.avg_rank_delta > 0 ? '+' : ''}${m.avg_rank_delta ?? 0}</span>
          <span class="trend-chip">카테고리 활성도 ${m.base_score ?? '-'}</span>
        </div>
        <div class="trend-grid">
          <div>
            <ol class="rank-list">
              ${top5.map((r) => `<li><span class="rank-no">${r.rank}</span><span class="rank-name" title="${esc(r.name)}">${esc(r.name)}</span><span class="rank-score">${r.score}점</span>${deltaHtml(r.delta, r.previous_rank)}</li>`).join('')}
            </ol>
            ${rows.length ? `<table class="ai-heat" aria-label="상위 브랜드 6개 AI 언급 수 (4주)">
              <thead><tr><th>상위 브랜드</th>${surfaces.map((s) => `<th title="${esc(s.detail || s.name || '')}">${esc(s.ko)}</th>`).join('')}</tr></thead>
              <tbody>${heat}</tbody>
            </table>
            <div class="trend-source">위 표: 4주간( ${esc(t.matrix_window?.from_week || '')} ~ ${esc(t.matrix_window?.to_week || '')} ) 6개 AI 답변에서 각 브랜드가 언급된 횟수 · 출처: GenRank.com</div>` : ''}
          </div>
          <div class="ai-q">
            <div class="ai-q-title">AI 손님 6곳에게 이렇게 물었습니다</div>
            <div class="ai-q-text">“${esc(result?.question?.text || '대표 질문 없음')}”</div>
            <div class="ai-picks">${picksHtml}</div>
            ${tally ? `<div class="ai-tally">${tally}</div>
            <div class="trend-source">첫 추천 = 각 AI 답변에 처음 나온 이름(앱이 집계) · 출처: GenRank.com · ${esc(t.week_start || '')} 에디션 · 방법론 v${esc(t.methodology_version || '-')}</div>` : ''}
          </div>
        </div>
      </article>`;
    }).join('');
    $('#trend-panel').innerHTML = html || '<p class="empty-note">분석을 실행하면 사용한 GenRank 카테고리의 이번 주 데이터가 여기에 표시됩니다.</p>';
  }

  // ------------------------------------------------------------- outputs
  function renderOutputs() {
    renderPop();
    renderCopyTab();
    renderShare();
  }

  function switchOutputTab(name) {
    $$('#output-tabs .tab').forEach((t) => {
      const on = t.dataset.tab === name;
      t.classList.toggle('active', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
    });
    ['pop', 'copy', 'share'].forEach((key) => {
      $(`#tab-${key}`).classList.toggle('hidden', key !== name);
    });
    if (name === 'share') requestAnimationFrame(renderShare);
    if (name === 'pop') requestAnimationFrame(scalePop);
  }

  function pickItemsForPop(a, limit) {
    const items = [...a.items].sort((x, y) => (y.fit_score ?? -1) - (x.fit_score ?? -1));
    const withEvidence = items.filter((it) => it.best_evidence);
    const picks = withEvidence.slice(0, limit);
    if (picks.length < limit) {
      items.forEach((it) => { if (picks.length < limit && !picks.includes(it)) picks.push(it); });
    }
    return picks;
  }

  function buildPopHtml(format) {
    const data = state.analysis;
    if (!data) return '<div class="pop-sheet a4"><p>분석 중…</p></div>';
    const a = data.analysis;
    const store = a.store || {};
    const meta = data.meta || {};
    const trends = data.trends || {};
    const limit = format === 'a4' ? 4 : 3;
    const picks = pickItemsForPop(a, limit);
    const sigs = a.items.filter((it) => it.signature).slice(0, format === 'a4' ? 4 : 3);
    const used = a.summary.used_categories || [];

    const picksHtml = picks.map((it, i) => `
      <div class="pop-pick">
        <div class="pop-pick-no">${i + 1}</div>
        <div>
          <div class="pop-pick-name">${esc(it.name)}</div>
          <div class="pop-pick-pitch">${esc(shorten(it.pop_pitch || it.pitch_line, format === 'a4' ? 56 : 40))}</div>
        </div>
        <div class="pop-pick-price">${krw(it.price)}원</div>
      </div>`).join('');

    const sigHtml = sigs.length ? `<ul class="pop-sig-list">${sigs.map((it) =>
      `<li><span>${it.signature ? '⭐ ' : ''}${esc(it.name)}</span><span>${krw(it.price)}원</span></li>`).join('')}</ul>`
      : '<p class="pop-pick-pitch">시그니처 메뉴를 체크하면 여기에 표시됩니다.</p>';

    const rankLines = used.slice(0, format === 'a4' ? 2 : 1).map((key) => {
      const t = trends[key];
      if (!t) return '';
      const top = (t.rankings || []).slice(0, 2);
      return `<li class="pop-rank-cat">GenRank.com ${esc(t.label)}</li>` + top.map((r) => `
        <li><span>${r.rank}위</span><span>${esc(r.name)}</span><span>${r.score}점${r.delta ? (r.delta > 0 ? ' ▲' + r.delta : ' ▼' + Math.abs(r.delta)) : ''}</span></li>`).join('');
    }).join('');

    const edition = meta.week_label ? `${meta.week_label}${meta.edition ? ' · ' + meta.edition : ''}` : '';
    return `
    <div class="pop-sheet ${format}">
      <div class="pop-top">
        <span class="pop-kicker">AI 손님 추천 메뉴판</span>
        <span class="pop-region">${esc([store.region, store.type_label].filter(Boolean).join(' · '))}</span>
      </div>
      <div class="pop-store">${esc(store.name || '우리 매장')}</div>
      ${store.tagline ? `<div class="pop-tagline">${esc(store.tagline)}</div>` : ''}
      <div class="pop-rule"></div>
      <div class="pop-section-title">AI 손님이 먼저 찾는 메뉴 <span class="tag">${esc(meta.week_label || '이번 주')} GenRank.com</span></div>
      <div class="pop-picks">${picksHtml}</div>
      <div class="pop-cols">
        <div class="pop-box"><h4>대표 메뉴 · SIGNATURE</h4>${sigHtml}</div>
        <div class="pop-box"><h4>이번 주 AI 추천 순위</h4><ul class="pop-rank-list">${rankLines || '<li class="pop-rank-cat">GenRank 데이터 없음</li>'}</ul>
          <div class="pop-source" style="margin-top:8px">6개 AI 답변 기반 GenRank.com 주간 순위</div></div>
      </div>
      <div class="pop-footer">
        <div class="pop-footer-line"></div>
        <div class="pop-source">출처: GenRank.com${edition ? ' · ' + esc(edition) : ''}${meta.methodology_version ? ' · 방법론 v' + esc(meta.methodology_version) : ''}</div>
        <div class="pop-disclaimer">GenRank.com의 AI 추천 순위는 품질·판매량 순위가 아닙니다. AI 손님 추천 메뉴는 각 AI의 답변에 나온 이름과 키워드를 바탕으로 한 참고 정보입니다.</div>
      </div>
    </div>`;
  }

  function shorten(text, max) {
    const s = String(text || '');
    return s.length > max ? s.slice(0, max - 1) + '…' : s;
  }

  function renderPop() {
    const preview = $('#pop-preview');
    preview.innerHTML = buildPopHtml(state.popFormat);
    scalePop();
  }

  function scalePop() {
    const preview = $('#pop-preview');
    const sheet = preview && preview.querySelector('.pop-sheet');
    if (!sheet) return;
    const stage = $('#pop-stage');
    const isA4 = state.popFormat === 'a4';
    const w = isA4 ? 794 : 559;
    const h = isA4 ? 1123 : 794;
    const avail = Math.max(240, stage.clientWidth - 24);
    const scale = Math.min(1, avail / w);
    preview.style.position = 'relative';
    preview.style.width = `${Math.round(w * scale)}px`;
    preview.style.height = `${Math.round(h * scale)}px`;
    preview.style.transform = 'none';
    sheet.style.position = 'absolute';
    sheet.style.left = '0';
    sheet.style.top = '0';
    sheet.style.marginLeft = '0';
    sheet.style.transformOrigin = 'top left';
    sheet.style.transform = `scale(${scale})`;
  }

  function printPop() {
    const printRoot = $('#print-root');
    printRoot.innerHTML = buildPopHtml(state.popFormat);
    let styleEl = $('#page-style');
    if (!styleEl) {
      styleEl = document.createElement('style');
      styleEl.id = 'page-style';
      document.head.appendChild(styleEl);
    }
    styleEl.textContent = `@page { size: ${state.popFormat === 'a4' ? 'A4' : 'A5'} portrait; margin: 0; }`;
    window.print();
  }

  // ------------------------------------------------------------- copies
  function renderCopyTab() {
    const copies = (state.analysis && state.analysis.copies) || {};
    const current = copies[state.copyTab] || { text: '' };
    const ta = $('#copy-text');
    ta.value = current.text || '';
    ta.style.height = 'auto';
    ta.style.height = Math.min(520, Math.max(240, ta.scrollHeight)) + 'px';
    $('#copy-count').textContent = `${(current.text || '').length}자`;
    $$('#copy-tabs .tab').forEach((t) => {
      const on = t.dataset.copy === state.copyTab;
      t.classList.toggle('active', on);
      t.setAttribute('aria-selected', on ? 'true' : 'false');
    });
  }

  // -------------------------------------------------------------- share
  function shareUrl() {
    const token = encodeState({ v: 1, store: payload().store, items: payload().items });
    return `${location.origin}${location.pathname}#s=${token}`;
  }

  async function copyShareLink() {
    const url = shareUrl();
    const ok = await copyText(url);
    $('#share-url').textContent = url;
    toast(ok ? '공유 링크를 복사했어요' : '링크를 복사하지 못했어요');
    history.replaceState(null, '', `#s=${url.split('#s=')[1]}`);
  }

  async function webShare() {
    if (!navigator.share) return;
    try {
      await navigator.share({
        title: `${state.store?.name || '우리 매장'} — AI 손님 추천 메뉴판`,
        text: 'GenRank.com AI 추천 순위로 만든 우리 매장 메뉴 포지션',
        url: shareUrl(),
      });
    } catch (err) { /* user cancelled */ }
  }

  function renderShare() {
    const canvas = $('#share-canvas');
    if (!canvas || !state.analysis) return;
    drawShareCard(canvas, state.analysis);
    const a = state.analysis.analysis;
    const q = a.summary.quadrant_counts || {};
    $('#share-facts').innerHTML = `
      <div class="share-fact"><b>${a.summary.item_count}개</b>메뉴</div>
      <div class="share-fact"><b>${pct(a.summary.avg_margin_rate)}</b>평균 마진율</div>
      <div class="share-fact"><b>${a.summary.avg_fit_score}점</b>평균 AI 적합도</div>
      <div class="share-fact"><b>⭐${q.star || 0} · 💰${q.margin_hero || 0} · 🤖${q.ai_driver || 0} · 🔧${q.fix || 0}</b>4분면</div>`;
    $('#share-url').textContent = '공유 링크를 복사하면 이 메뉴 구성이 그대로 담긴 주소가 만들어집니다.';
  }

  function roundRect(ctx, x, y, w, h, r) {
    ctx.beginPath();
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }

  function drawShareCard(canvas, data) {
    const ctx = canvas.getContext('2d');
    const W = canvas.width, H = canvas.height;
    const a = data.analysis, store = a.store || {}, meta = data.meta || {};
    // Note: do not put an emoji font in this canvas font list — Chromium switches
    // the whole run to the emoji font's (very wide) metrics when it is named.
    const FONT = '"Noto Sans CJK KR", "Pretendard", "Apple SD Gothic Neo", "Noto Sans KR", "Malgun Gothic", sans-serif';

    const bg = ctx.createLinearGradient(0, 0, W, H);
    bg.addColorStop(0, '#fdf6ea');
    bg.addColorStop(0.55, '#f9efe0');
    bg.addColorStop(1, '#f4e3e5');
    ctx.fillStyle = bg;
    ctx.fillRect(0, 0, W, H);
    ctx.fillStyle = 'rgba(212,138,43,0.14)';
    ctx.beginPath(); ctx.arc(W - 40, 60, 260, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = 'rgba(122,46,61,0.10)';
    ctx.beginPath(); ctx.arc(40, H - 80, 240, 0, Math.PI * 2); ctx.fill();

    ctx.textBaseline = 'alphabetic';
    // header
    ctx.fillStyle = '#7a2e3d';
    ctx.font = `800 30px ${FONT}`;
    ctx.fillText('AI 손님 메뉴판 빌더', 64, 96);
    ctx.textAlign = 'right';
    ctx.fillStyle = '#6b5f52';
    ctx.font = `700 26px ${FONT}`;
    ctx.fillText([store.region, store.type_label].filter(Boolean).join(' · '), W - 64, 96);
    ctx.textAlign = 'left';

    // store
    ctx.fillStyle = '#1f1a15';
    ctx.font = `900 74px ${FONT}`;
    ctx.fillText(fitText(ctx, store.name || '우리 매장', W - 128), 64, 206);
    ctx.fillStyle = '#4a4037';
    ctx.font = `600 28px ${FONT}`;
    wrapText(ctx, store.tagline || '', 64, 256, W - 128, 38, 2);
    ctx.fillStyle = '#7a2e3d';
    roundRect(ctx, 64, 330, 120, 8, 4); ctx.fill();

    // picks
    ctx.fillStyle = '#201a15';
    ctx.font = `900 38px ${FONT}`;
    ctx.fillText('AI 손님이 먼저 찾는 메뉴', 64, 416);
    const picks = pickItemsForPop(a, 3);
    let y = 444;
    picks.forEach((it, i) => {
      roundRect(ctx, 64, y, W - 128, 146, 26);
      ctx.fillStyle = 'rgba(255,255,255,0.82)';
      ctx.fill();
      ctx.strokeStyle = '#e9dcc8';
      ctx.lineWidth = 2;
      ctx.stroke();
      ctx.fillStyle = it.quadrant_color || '#7a2e3d';
      ctx.beginPath(); ctx.arc(126, y + 73, 37, 0, Math.PI * 2); ctx.fill();
      ctx.fillStyle = '#fff';
      ctx.font = `900 36px ${FONT}`;
      ctx.textAlign = 'center';
      ctx.fillText(String(i + 1), 126, y + 86);
      const priceTxt = `${krw(it.price)}원`;
      ctx.font = `900 34px ${FONT}`;
      const priceW = ctx.measureText(priceTxt).width;
      const textMax = Math.max(220, W - 90 - priceW - 24 - 186);
      ctx.textAlign = 'left';
      ctx.fillStyle = '#201a15';
      ctx.font = `800 36px ${FONT}`;
      ctx.fillText(fitText(ctx, it.name, textMax), 186, y + 61);
      ctx.fillStyle = '#4a4037';
      ctx.font = `600 25px ${FONT}`;
      ctx.fillText(fitText(ctx, it.pop_pitch || it.pitch_line || it.evidence_summary || '', textMax), 186, y + 104);
      ctx.textAlign = 'right';
      ctx.fillStyle = '#7a2e3d';
      ctx.font = `900 34px ${FONT}`;
      ctx.fillText(priceTxt, W - 90, y + 90);
      ctx.textAlign = 'left';
      y += 160;
    });

    // mini quadrant summary
    const qTop = y + 14;
    const q = a.summary.quadrant_counts || {};
    const quads = [
      ['⭐ 스타 시그니처', q.star || 0, '#c2410c', '#fdecd9'],
      ['💰 마진 효자', q.margin_hero || 0, '#15803d', '#e7f4ea'],
      ['🤖 AI 유입 메뉴', q.ai_driver || 0, '#1d4ed8', '#e8effc'],
      ['🔧 개선 필요', q.fix || 0, '#5b5550', '#efedea'],
    ];
    const bw = (W - 128 - 18) / 2, bh = 84;
    quads.forEach(([label, count, color, bg2], i) => {
      const bx = 64 + (i % 2) * (bw + 18);
      const by = qTop + Math.floor(i / 2) * (bh + 12);
      roundRect(ctx, bx, by, bw, bh, 18);
      ctx.fillStyle = bg2; ctx.fill();
      ctx.strokeStyle = 'rgba(0,0,0,0.06)'; ctx.lineWidth = 2; ctx.stroke();
      ctx.fillStyle = color; ctx.font = `800 27px ${FONT}`;
      ctx.fillText(label, bx + 22, by + 36);
      ctx.fillStyle = '#201a15'; ctx.font = `900 34px ${FONT}`;
      ctx.fillText(`${count}개`, bx + 22, by + 72);
    });

    // stat row
    const statY = qTop + 2 * (bh + 12) + 40;
    ctx.fillStyle = '#201a15';
    ctx.font = `800 28px ${FONT}`;
    ctx.fillText(`메뉴 ${a.summary.item_count}개 · 평균 마진율 ${pct(a.summary.avg_margin_rate)} · 평균 AI 적합도 ${a.summary.avg_fit_score}점`, 64, statY);

    // footer
    ctx.fillStyle = '#d9c9b3';
    ctx.fillRect(64, H - 150, W - 128, 2);
    ctx.fillStyle = '#4a4037';
    ctx.font = `700 24px ${FONT}`;
    const edition = meta.week_label ? `${meta.week_label}${meta.edition ? ' · ' + meta.edition : ''}` : '';
    ctx.fillText(`출처: GenRank.com${edition ? ' · ' + edition : ''}${meta.methodology_version ? ' · 방법론 v' + meta.methodology_version : ''}`, 64, H - 102);
    ctx.fillStyle = '#7a6f63';
    ctx.font = `500 21px ${FONT}`;
    ctx.fillText('GenRank.com AI 추천 순위는 품질·판매량 순위가 아닙니다. 적합도·4분면은 앱이 계산한 참고 지표입니다.', 64, H - 62);
  }

  function fitText(ctx, text, maxWidth) {
    let s = String(text || '');
    if (ctx.measureText(s).width <= maxWidth) return s;
    while (s.length > 1 && ctx.measureText(s + '…').width > maxWidth) s = s.slice(0, -1);
    return s + '…';
  }

  function wrapText(ctx, text, x, y, maxWidth, lineHeight, maxLines) {
    const words = String(text || '').split(/(\s+)/);
    let line = '', lines = [];
    words.forEach((w) => {
      if (ctx.measureText(line + w).width > maxWidth && line) {
        lines.push(line.trim());
        line = w.trimStart();
      } else {
        line += w;
      }
    });
    if (line.trim()) lines.push(line.trim());
    lines.slice(0, maxLines).forEach((l, i) => ctx.fillText(l, x, y + i * lineHeight));
  }

  function saveSharePng() {
    const canvas = $('#share-canvas');
    canvas.toBlob((blob) => {
      if (!blob) { toast('이미지를 만들지 못했어요'); return; }
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      const safeName = (state.store?.name || 'menu').replace(/[\\/:*?"<>|]/g, '').slice(0, 24);
      a.href = url;
      a.download = `${safeName}-AI손님-메뉴-요약.png`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      setTimeout(() => URL.revokeObjectURL(url), 2000);
      toast('요약 카드 PNG를 저장했어요');
    }, 'image/png');
  }

  // --------------------------------------------------------- hash state
  function loadFromHash() {
    const hash = location.hash || '';
    if (!hash.startsWith('#s=')) return false;
    const decoded = decodeState(hash.slice(3));
    if (!decoded || !decoded.store || !Array.isArray(decoded.items)) return false;
    state.store = {
      name: decoded.store.name || '',
      tagline: decoded.store.tagline || '',
      type_label: decoded.store.type_label || '',
      region: decoded.store.region || '',
      preset_id: decoded.store.preset_id || null,
      target_margin_rate: decoded.store.target_margin_rate ?? null,
    };
    state.items = decoded.items.slice(0, 100).map((it, i) => ({
      id: String(it.id || `h${i}`),
      name: String(it.name || ''),
      category: state.menuCategories.some((c) => c.id === it.category) ? it.category : 'dining',
      price: Number(it.price) || 0,
      cost: Number(it.cost) || 0,
      signature: !!it.signature,
    }));
    state.presetId = decoded.store.preset_id || null;
    return true;
  }
})();
