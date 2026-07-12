const state = {
  items: [],
  runs: [],
  selectedId: null,
};

const els = {
  summaryGrid: document.getElementById('summary-grid'),
  postsList: document.getElementById('posts-list'),
  detailView: document.getElementById('detail-view'),
  runsList: document.getElementById('runs-list'),
  countLabel: document.getElementById('count-label'),
  searchBox: document.getElementById('search-box'),
  sortOrder: document.getElementById('sort-order'),
  pageSize: document.getElementById('page-size'),
  syncButton: document.getElementById('sync-button'),
  refreshButton: document.getElementById('refresh-button'),
  syncStatus: document.getElementById('sync-status'),
  sourceUrl: document.getElementById('source-url'),
  targetCohort: document.getElementById('target-cohort'),
};

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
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

function renderSummary() {
  const cohort = els.targetCohort.value.trim() || '22기';
  const cohortItems = state.items.filter((item) => item.cohort === cohort);
  const cards = [
    ['총 글 수', state.items.length],
    ['대상 기수', cohort],
    ['필터 결과', cohortItems.length],
    ['최근 동기화', state.runs[0] ? state.runs[0].finished_at : '-'],
  ];
  els.summaryGrid.innerHTML = cards.map(([label, value]) => `
    <article class="summary-card">
      <div class="value">${escapeHtml(value)}</div>
      <div class="label">${escapeHtml(label)}</div>
    </article>
  `).join('');
}

function currentFilteredItems() {
  const query = els.searchBox.value.trim().toLowerCase();
  const cohort = els.targetCohort.value.trim();
  let items = state.items.filter((item) => !cohort || item.cohort === cohort);
  if (query) {
    items = items.filter((item) => `${item.title} ${item.author_name || ''} ${item.summary || ''} ${item.content || ''} ${(item.tags || []).join(' ')}`.toLowerCase().includes(query));
  }
  if (els.sortOrder.value === 'oldest') {
    items = [...items].reverse();
  }
  return items;
}

function renderList() {
  const items = currentFilteredItems();
  els.countLabel.textContent = `${items.length}개`;
  if (!items.length) {
    els.postsList.innerHTML = '<article class="status-box">조회된 사례글이 없습니다.</article>';
    return;
  }
  els.postsList.innerHTML = items.map((item) => `
    <article data-id="${item.id}" class="post-card">
      <div class="post-title"><strong>${escapeHtml(item.title)}</strong></div>
      <div class="post-meta">${escapeHtml(item.cohort)} · ${escapeHtml(item.author_name || '작성자 미상')} · ${escapeHtml(item.published_at || item.fetched_at)}</div>
      <div class="post-snippet">${escapeHtml(item.summary || item.content?.slice(0, 140) || '')}</div>
      <div class="post-tags">${(item.tags || []).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join('')}</div>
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
  els.detailView.innerHTML = `
    <h3>${escapeHtml(item.title)}</h3>
    <div class="detail-meta">${escapeHtml(item.cohort)} · ${escapeHtml(item.author_name || '작성자 미상')} · ${escapeHtml(item.published_at || item.fetched_at)}</div>
    <div class="post-tags">${(item.tags || []).map((tag) => `<span class="tag">${escapeHtml(tag)}</span>`).join('')}</div>
    <pre>${escapeHtml(item.content || item.summary || '')}</pre>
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
  const params = new URLSearchParams();
  const query = els.searchBox.value.trim();
  const cohort = els.targetCohort.value.trim();
  const limit = els.pageSize.value;
  if (query) params.set('query', query);
  if (cohort) params.set('cohort', cohort);
  if (limit) params.set('limit', limit);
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
  await Promise.all([loadPosts(), loadRuns()]);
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

els.searchBox.addEventListener('input', renderList);
els.sortOrder.addEventListener('change', renderList);
els.pageSize.addEventListener('change', loadPosts);
els.targetCohort.addEventListener('change', loadPosts);
els.refreshButton.addEventListener('click', refreshAll);
els.syncButton.addEventListener('click', syncNow);

refreshAll().catch((error) => {
  els.syncStatus.textContent = error.message;
});
