const state = {
  items: [],
  runs: [],
  selectedId: null,
  loading: false,
};

const els = {
  summaryGrid: document.getElementById('summary-grid'),
  postsList: document.getElementById('posts-list'),
  detailView: document.getElementById('detail-view'),
  runsList: document.getElementById('runs-list'),
  countLabel: document.getElementById('count-label'),
  searchBox: document.getElementById('search-box'),
  tagFilter: document.getElementById('tag-filter'),
  fromDate: document.getElementById('from-date'),
  toDate: document.getElementById('to-date'),
  sortOrder: document.getElementById('sort-order'),
  pageSize: document.getElementById('page-size'),
  syncButton: document.getElementById('sync-button'),
  refreshButton: document.getElementById('refresh-button'),
  clearFiltersButton: document.getElementById('clear-filters-button'),
  syncStatus: document.getElementById('sync-status'),
  sourceUrl: document.getElementById('source-url'),
  targetCohort: document.getElementById('target-cohort'),
};

let debounceTimer = null;

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function highlight(text, terms) {
  const source = String(text ?? '');
  if (!terms.length) return escapeHtml(source);
  const escaped = terms
    .filter(Boolean)
    .sort((a, b) => b.length - a.length)
    .reduce((value, term) => {
      const pattern = new RegExp(term.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'ig');
      return value.replace(pattern, (match) => `[[HIGHLIGHT]]${match}[[/HIGHLIGHT]]`);
    }, escapeHtml(source));
  return escaped
    .replaceAll('[[HIGHLIGHT]]', '<mark class="highlight">')
    .replaceAll('[[/HIGHLIGHT]]', '</mark>');
}

async function api(path, options = {}) {
  const res = await fetch(path, {
    headers: { 'Content-Type': 'application/json', ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const text = await res.text();
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  return res.json();
}

function queryTerms() {
  return [els.searchBox.value.trim(), els.tagFilter.value.trim()].filter(Boolean);
}

function buildQueryParams() {
  const params = new URLSearchParams();
  const query = els.searchBox.value.trim();
  const cohort = els.targetCohort.value.trim();
  const tag = els.tagFilter.value.trim();
  const from = els.fromDate.value;
  const to = els.toDate.value;
  const sort = els.sortOrder.value;
  const limit = els.pageSize.value;
  if (query) params.set('query', query);
  if (cohort) params.set('cohort', cohort);
  if (tag) params.set('tag', tag);
  if (from) params.set('from', from);
  if (to) params.set('to', to);
  if (sort) params.set('sort', sort);
  if (limit) params.set('limit', limit);
  return params;
}

function renderSummary() {
  const cohort = els.targetCohort.value.trim() || '22기';
  const cards = [
    ['총 글 수', state.items.length],
    ['대상 기수', cohort],
    ['현재 필터', queryTerms().length ? `${queryTerms().join(' · ')}` : '없음'],
    ['최근 동기화', state.runs[0] ? state.runs[0].finished_at : '-'],
  ];
  els.summaryGrid.innerHTML = cards.map(([label, value]) => `
    <article class="summary-card">
      <div class="value">${escapeHtml(value)}</div>
      <div class="label">${escapeHtml(label)}</div>
    </article>
  `).join('');
}

function renderList() {
  const items = state.items;
  els.countLabel.textContent = `${items.length}개`;
  const terms = queryTerms();
  if (!items.length) {
    els.postsList.innerHTML = '<article class="status-box">조회된 사례글이 없습니다.</article>';
    return;
  }
  els.postsList.innerHTML = items.map((item) => `
    <article data-id="${item.id}" class="post-card">
      <div class="post-title"><strong>${highlight(item.title, terms)}</strong></div>
      <div class="post-meta">${escapeHtml(item.cohort)} · ${highlight(item.author_name || '작성자 미상', terms)} · ${escapeHtml(item.published_at || item.fetched_at)}</div>
      <div class="post-snippet">${highlight(item.summary || item.content?.slice(0, 140) || '', terms)}</div>
      <div class="post-tags">${(item.tags || []).map((tag) => `<span class="tag">${highlight(tag, terms)}</span>`).join('')}</div>
    </article>
  `).join('');
  els.postsList.querySelectorAll('[data-id]').forEach((card) => {
    card.addEventListener('click', () => selectItem(Number(card.dataset.id)));
  });
  if (items.length && !state.selectedId) {
    selectItem(items[0].id);
  }
}

function renderDetail(item) {
  if (!item) {
    els.detailView.innerHTML = '<p class="muted">목록에서 글을 선택하세요.</p>';
    return;
  }
  const terms = queryTerms();
  els.detailView.innerHTML = `
    <h3>${highlight(item.title, terms)}</h3>
    <div class="detail-meta">${escapeHtml(item.cohort)} · ${highlight(item.author_name || '작성자 미상', terms)} · ${escapeHtml(item.published_at || item.fetched_at)}</div>
    <div class="post-tags">${(item.tags || []).map((tag) => `<span class="tag">${highlight(tag, terms)}</span>`).join('')}</div>
    <pre>${highlight(item.content || item.summary || '', terms)}</pre>
    <p class="detail-meta">원문: <a href="${escapeHtml(item.source_url)}" target="_blank" rel="noreferrer">${escapeHtml(item.source_url)}</a></p>
  `;
}

function renderRuns() {
  if (!state.runs.length) {
    els.runsList.innerHTML = '<article class="status-box">동기화 기록이 없습니다.</article>';
    return;
  }
  els.runsList.innerHTML = state.runs.map((run) => `
    <article>
      <div><strong>${escapeHtml(run.status)}</strong></div>
      <div class="run-meta">${escapeHtml(run.started_at)} → ${escapeHtml(run.finished_at)}</div>
      <div class="run-meta">discovered ${run.discovered_count} · saved ${run.saved_count} · skipped ${run.skipped_count} · failed ${run.failed_count}</div>
      <div class="run-meta">${escapeHtml(run.message || '')}</div>
    </article>
  `).join('');
}

function selectItem(id) {
  state.selectedId = id;
  renderDetail(state.items.find((item) => item.id === id));
}

async function loadPosts() {
  const params = buildQueryParams();
  const data = await api(`/api/posts?${params.toString()}`);
  state.items = data.items || [];
  state.selectedId = null;
  renderSummary();
  renderList();
}

async function loadRuns() {
  const data = await api('/api/sync/runs');
  state.runs = data.items || [];
  renderSummary();
  renderRuns();
}

async function refreshAll() {
  state.loading = true;
  els.syncStatus.textContent = '불러오는 중...';
  try {
    await Promise.all([loadPosts(), loadRuns()]);
    els.syncStatus.textContent = '대기 중';
  } finally {
    state.loading = false;
  }
}

function scheduleRefresh() {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    refreshAll().catch((error) => {
      els.syncStatus.textContent = error.message;
    });
  }, 180);
}

async function syncNow() {
  const sourceUrl = els.sourceUrl.value.trim();
  if (!sourceUrl) {
    alert('Source URL을 입력하세요.');
    return;
  }
  els.syncStatus.textContent = '동기화 중...';
  els.syncButton.disabled = true;
  try {
    const payload = {
      sourceUrl,
      targetCohort: els.targetCohort.value.trim() || '22기',
      maxPages: 5,
    };
    const result = await api('/api/sync', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
    els.syncStatus.textContent = `완료: saved ${result.savedCount}, skipped ${result.skippedCount}, failed ${result.failedCount}`;
    await refreshAll();
  } catch (error) {
    els.syncStatus.textContent = `실패: ${error.message}`;
  } finally {
    els.syncButton.disabled = false;
  }
}

function clearFilters() {
  els.searchBox.value = '';
  els.tagFilter.value = '';
  els.fromDate.value = '';
  els.toDate.value = '';
  els.sortOrder.value = 'recent';
  els.pageSize.value = '50';
  scheduleRefresh();
}

[els.searchBox, els.tagFilter, els.fromDate, els.toDate, els.sortOrder, els.pageSize, els.targetCohort].forEach((el) => {
  el.addEventListener('input', scheduleRefresh);
  el.addEventListener('change', scheduleRefresh);
});
els.refreshButton.addEventListener('click', () => refreshAll().catch((error) => { els.syncStatus.textContent = error.message; }));
els.clearFiltersButton.addEventListener('click', clearFilters);
els.syncButton.addEventListener('click', syncNow);

refreshAll().catch((error) => {
  els.syncStatus.textContent = error.message;
});
