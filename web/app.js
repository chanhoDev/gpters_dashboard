const state = {
  items: [],
  total: 0,
  categoryCounts: {},
  runs: [],
  selectedId: null,
  selectedCategory: 'all',
  loading: false,
  inspectorOpen: false,
  richRequestId: 0,
  gptersSession: { authenticated: false, member: null },
};

const els = {
  summaryGrid: document.getElementById('summary-grid'),
  postsList: document.getElementById('posts-list'),
  categoryList: document.getElementById('category-list'),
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
  inspectorModal: document.getElementById('inspector-modal'),
  closeInspectorButton: document.getElementById('close-inspector'),
  topRefreshButton: document.getElementById('top-refresh-button'),
  topFilterButton: document.getElementById('top-filter-button'),
  mobileMenuButton: document.querySelector('.mobile-menu'),
  closeMobileMenuButton: document.getElementById('close-mobile-menu'),
  sideNav: document.querySelector('.side-nav'),
  loadMoreButton: document.getElementById('load-more-button'),
  gptersLoginForm: document.getElementById('gpters-login-form'),
  gptersLoginEmail: document.getElementById('gpters-login-email'),
  gptersLoginPassword: document.getElementById('gpters-login-password'),
  gptersLogoutButton: document.getElementById('gpters-logout-button'),
  gptersMemberBox: document.getElementById('gpters-member-box'),
  gptersMemberName: document.getElementById('gpters-member-name'),
  gptersAuthStatus: document.getElementById('gpters-auth-status'),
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

function formatDisplayDate(value) {
  if (!value) return '날짜 미상';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value).slice(0, 10);
  return new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(parsed);
}

function formatCommentDate(value) {
  if (!value) return '';
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return new Intl.DateTimeFormat('ko-KR', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    hour: '2-digit',
    minute: '2-digit',
  }).format(parsed);
}

function multilineHtml(value) {
  return escapeHtml(value).replaceAll('\n', '<br>');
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
  return escaped.replaceAll('[[HIGHLIGHT]]', '<mark class="highlight">').replaceAll('[[/HIGHLIGHT]]', '</mark>');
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
  if (state.selectedCategory !== 'all') params.set('category', state.selectedCategory);
  if (tag) params.set('tag', tag);
  if (from) params.set('from', from);
  if (to) params.set('to', to);
  if (sort) params.set('sort', sort);
  if (limit) params.set('limit', limit);
  return params;
}

function categoryCounts(items) {
  const counts = new Map();
  for (const item of items) {
    const key = item.category || '기타';
    counts.set(key, (counts.get(key) || 0) + 1);
  }
  return [...counts.entries()].sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'ko'));
}

function facetTotal() {
  return Object.values(state.categoryCounts || {}).reduce((total, count) => total + Number(count || 0), 0);
}

function filteredItems() {
  let items = state.items;
  if (state.selectedCategory !== 'all') {
    items = items.filter((item) => (item.category || '기타') === state.selectedCategory);
  }
  const query = els.searchBox.value.trim().toLowerCase();
  const tag = els.tagFilter.value.trim().toLowerCase();
  const from = els.fromDate.value;
  const to = els.toDate.value;
  if (query) {
    items = items.filter((item) => `${item.title} ${item.author_name || ''} ${item.summary || ''} ${item.content || ''} ${(item.tags || []).join(' ')}`.toLowerCase().includes(query));
  }
  if (tag) {
    items = items.filter((item) => (item.tags || []).join(' ').toLowerCase().includes(tag));
  }
  if (from) {
    items = items.filter((item) => String(item.published_at || item.fetched_at).slice(0, 10) >= from);
  }
  if (to) {
    items = items.filter((item) => String(item.published_at || item.fetched_at).slice(0, 10) <= to);
  }
  return [...items].sort((a, b) => {
    const aDate = String(a.published_at || a.fetched_at || '');
    const bDate = String(b.published_at || b.fetched_at || '');
    return bDate.localeCompare(aDate) || Number(b.id || 0) - Number(a.id || 0);
  });
}

function groupedItems() {
  const groups = new Map();
  for (const item of filteredItems()) {
    const key = item.category || '기타';
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key).push(item);
  }
  return [...groups.entries()];
}

function renderSummary() {
  const cohort = els.targetCohort.value.trim() || '22기';
  const categories = Object.keys(state.categoryCounts || {}).length;
  const allTotal = facetTotal();
  const cards = [
    ['총 글 수', allTotal],
    ['카테고리 수', categories],
    ['선택 카테고리', state.selectedCategory === 'all' ? '전체' : state.selectedCategory],
    ['최근 동기화', state.runs[0] ? state.runs[0].finished_at : '-'],
  ];
  els.summaryGrid.innerHTML = cards.map(([label, value]) => `
    <article class="summary-card">
      <div class="value">${escapeHtml(value)}</div>
      <div class="label">${escapeHtml(label)}</div>
    </article>
  `).join('');
  const selectedText = state.selectedCategory === 'all'
    ? ''
    : ` · ${state.selectedCategory} ${state.total.toLocaleString('ko-KR')}개`;
  els.countLabel.textContent = `${cohort} · 전체 ${allTotal.toLocaleString('ko-KR')}개${selectedText} · 표시 ${state.items.length.toLocaleString('ko-KR')}개`;
}

function renderCategoryList() {
  const counts = Object.entries(state.categoryCounts || {})
    .sort((a, b) => b[1] - a[1] || a[0].localeCompare(b[0], 'ko'));
  const buttons = [
    ['all', '전체', facetTotal()],
    ...counts.map(([category, count]) => [category, category, count]),
  ];
  els.categoryList.innerHTML = buttons.map(([key, label, count]) => `
    <button class="category-chip ${state.selectedCategory === key ? 'active' : ''}" data-category="${escapeHtml(key)}" type="button">
      <span>${escapeHtml(label)}</span>
      <span class="meta">${count}</span>
    </button>
  `).join('');
  els.categoryList.querySelectorAll('[data-category]').forEach((button) => {
    button.addEventListener('click', () => {
      state.selectedCategory = button.dataset.category;
      state.selectedId = null;
      refreshAll().catch((error) => { els.syncStatus.textContent = error.message; });
    });
  });
}

function renderList() {
  const terms = queryTerms();
  const groups = groupedItems();
  if (!groups.length) {
    els.postsList.innerHTML = '<div class="empty-state">조회된 사례글이 없습니다.</div>';
    return;
  }

  els.postsList.innerHTML = groups.map(([category, items]) => `
    <section class="category-section">
      <div class="category-header">
        <span>${escapeHtml(category)}</span>
        <span>${items.length} articles</span>
      </div>
      <div class="category-items">
        ${items.map((item) => `
          <button class="archive-row ${state.selectedId === item.id ? 'selected' : ''}" data-id="${item.id}" type="button">
            <span class="archive-category">${escapeHtml(item.category || '기타')}</span>
            <span class="archive-title">
              <strong>${highlight(item.title, terms)}</strong>
              <span class="archive-tags">
                ${(item.tags || []).slice(0, 3).map((tag) => `<span class="archive-tag">${highlight(tag, terms)}</span>`).join('')}
              </span>
            </span>
            <span class="archive-meta archive-author">${highlight(item.author_name || '작성자 미상', terms)}</span>
            <span class="archive-meta archive-date">
              <span>${escapeHtml(formatDisplayDate(item.published_at || item.fetched_at))}</span>
              <span class="comment-count" data-count="${Number(item.comment_count || 0)}" title="댓글 ${Number(item.comment_count || 0)}개">
                <span class="material-symbols-outlined">chat_bubble</span>${Number(item.comment_count || 0)}
              </span>
            </span>
          </button>
        `).join('')}
      </div>
    </section>
  `).join('');

  els.postsList.querySelectorAll('[data-id]').forEach((row) => {
    row.addEventListener('click', () => {
      const item = state.items.find((entry) => entry.id === Number(row.dataset.id));
      if (!item) return;
      state.selectedId = item.id;
      renderList();
      openInspector(item);
    });
  });

  const flatItems = groups.flatMap(([, items]) => items);
  if (!flatItems.length) {
    renderDetail(null);
    return;
  }
  if (!state.selectedId || !flatItems.some((item) => item.id === state.selectedId)) {
    state.selectedId = flatItems[0].id;
  }
  renderDetail(flatItems.find((item) => item.id === state.selectedId));
}

function renderCommentCard(comment, kind) {
  const author = comment.author_name || '게스트';
  const avatar = comment.avatar_url
    ? `<img src="${escapeHtml(comment.avatar_url)}" alt="${escapeHtml(author)}" loading="lazy" />`
    : `<span>${escapeHtml(author.slice(0, 1).toUpperCase())}</span>`;
  return `
    <article class="comment-card ${kind}">
      <div class="comment-avatar">${avatar}</div>
      <div class="comment-body">
        <div class="comment-head">
          <strong>${escapeHtml(author)}</strong>
          <span class="comment-kind">${kind === 'source' ? 'GPTers 원본' : '대시보드'}</span>
          <time>${escapeHtml(formatCommentDate(comment.created_at))}</time>
        </div>
        <p>${multilineHtml(comment.content || '')}</p>
      </div>
    </article>
  `;
}

function renderComments(item, richState) {
  const sourceComments = richState?.sourceComments || [];
  const localComments = richState?.localComments || [];
  const sourceCount = Number(richState?.sourceCommentCount ?? item.source_comment_count ?? sourceComments.length);
  const totalCount = sourceCount + localComments.length;
  let savedAuthor = '게스트';
  try {
    savedAuthor = localStorage.getItem('gpters-comment-author') || '게스트';
  } catch (_) {}
  const cards = [
    ...sourceComments.map((comment) => renderCommentCard(comment, 'source')),
    ...localComments.map((comment) => renderCommentCard(comment, 'local')),
  ].join('');
  const remaining = Math.max(0, sourceCount - sourceComments.length);
  const destinationControl = state.gptersSession.authenticated
    ? `<label>등록 위치<select id="comment-destination" name="destination">
         <option value="source" selected>GPTers 원본 댓글</option>
         <option value="local">대시보드 전용 댓글</option>
       </select></label>`
    : `<input id="comment-destination" type="hidden" value="local" />`;
  return `
    <section class="comments-section" aria-label="댓글">
      <div class="comments-heading">
        <div>
          <p class="eyebrow">DISCUSSION</p>
          <h4>댓글 <span>${totalCount}</span></h4>
        </div>
        <span>원본 ${sourceCount} · 대시보드 ${localComments.length}</span>
      </div>
      <div class="comments-list">
        ${cards || '<p class="comments-empty">아직 댓글이 없습니다. 첫 댓글을 남겨보세요.</p>'}
        ${remaining ? `<a class="more-source-comments" href="${escapeHtml(item.source_url)}" target="_blank" rel="noreferrer">GPTers에서 댓글 ${remaining}개 더 보기</a>` : ''}
      </div>
      <form id="comment-form" class="comment-form">
        <div class="comment-form-head">
          ${destinationControl}
          <label>작성자<input id="comment-author" name="authorName" maxlength="40" value="${escapeHtml(savedAuthor)}" required /></label>
          <span>${state.gptersSession.authenticated ? `${escapeHtml(state.gptersSession.member?.name || 'GPTers 사용자')} 계정으로 원본 등록 가능` : '로그인 전에는 대시보드에만 저장됩니다.'}</span>
        </div>
        <label class="comment-content-label">댓글<textarea id="comment-content" name="content" maxlength="2000" rows="4" placeholder="이 사례글에 대한 생각을 남겨보세요." required></textarea></label>
        <div class="comment-form-actions">
          <p id="comment-status" role="status" aria-live="polite">${state.gptersSession.authenticated ? '등록 위치를 확인한 후 댓글을 등록하세요.' : 'GPTers 로그인 후 원본 댓글을 선택할 수 있습니다.'}</p>
          <button type="submit">댓글 등록</button>
        </div>
      </form>
    </section>
  `;
}

function bindCommentForm(item, richState) {
  const form = document.getElementById('comment-form');
  if (!form) return;
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    const authorInput = document.getElementById('comment-author');
    const contentInput = document.getElementById('comment-content');
    const status = document.getElementById('comment-status');
    const submitButton = form.querySelector('button[type="submit"]');
    const destination = document.getElementById('comment-destination')?.value || 'local';
    const authorName = authorInput.value.trim();
    const content = contentInput.value.trim();
    if (!content) return;
    submitButton.disabled = true;
    status.textContent = destination === 'source' ? 'GPTers 원본에 댓글을 등록하는 중입니다...' : '대시보드에 댓글을 등록하는 중입니다...';
    try {
      if (destination === 'source') {
        const reply = await api(`/api/posts/${item.id}/source-comments`, {
          method: 'POST',
          body: JSON.stringify({ content }),
        });
        const sourceComment = {
          author_name: reply.author_name,
          content: reply.content,
          created_at: reply.created_at,
        };
        const nextRichState = {
          ...richState,
          sourceComments: [...(richState.sourceComments || []), sourceComment],
          sourceCommentCount: Number(richState.sourceCommentCount ?? item.source_comment_count ?? 0) + 1,
        };
        item.source_comment_count = nextRichState.sourceCommentCount;
        item.comment_count = item.source_comment_count + Number(item.local_comment_count || 0);
        renderList();
        renderDetail(item, nextRichState);
        return;
      }
      await api(`/api/posts/${item.id}/comments`, {
        method: 'POST',
        body: JSON.stringify({ authorName, content }),
      });
      try { localStorage.setItem('gpters-comment-author', authorName); } catch (_) {}
      const localPayload = await api(`/api/posts/${item.id}/comments`);
      const nextRichState = { ...richState, localComments: localPayload.items || [] };
      item.local_comment_count = nextRichState.localComments.length;
      item.comment_count = Number(nextRichState.sourceCommentCount ?? item.source_comment_count ?? 0) + item.local_comment_count;
      renderList();
      renderDetail(item, nextRichState);
    } catch (error) {
      status.textContent = `등록 실패: ${error.message}`;
      submitButton.disabled = false;
    }
  });
}

function renderDetail(item, richState = null) {
  if (!item) {
    els.detailView.innerHTML = '<p class="muted">목록에서 글을 선택하세요.</p>';
    return;
  }
  const terms = queryTerms();
  const articleText = item.content || '';
  let articleBody = `<pre class="article-fallback">${articleText ? highlight(articleText, terms) : '원문 내용이 없습니다.'}</pre>`;
  if (richState?.loading) {
    articleBody = `
      <div class="article-loading" role="status">
        <span class="loading-bar"></span>
        <span class="loading-bar short"></span>
        <p>지피터스 원문과 이미지를 불러오는 중입니다.</p>
      </div>
    `;
  } else if (richState?.contentHtml) {
    articleBody = `
      <div class="rich-content-note">원본 페이지의 본문 구조와 이미지 ${Number(richState.imageCount || 0)}개를 반영했습니다.</div>
      <article class="gpters-article">${richState.contentHtml}</article>
    `;
  } else if (richState?.error) {
    articleBody = `
      <div class="rich-content-error">원본 페이지를 불러오지 못해 저장된 텍스트를 표시합니다.</div>
      <pre class="article-fallback">${articleText ? highlight(articleText, terms) : '원문 내용이 없습니다.'}</pre>
    `;
  }
  const commentsSection = richState && !richState.loading ? renderComments(item, richState) : '';
  els.detailView.innerHTML = `
    <div class="detail-source">원문</div>
    <h3>${highlight(item.title, terms)}</h3>
    <div class="detail-meta">카테고리: ${escapeHtml(item.category || '기타')} · ${escapeHtml(item.cohort)} · ${highlight(item.author_name || '작성자 미상', terms)} · ${escapeHtml(formatDisplayDate(item.published_at || item.fetched_at))}</div>
    <div class="post-tags">${(item.tags || []).map((tag) => `<span class="tag">${highlight(tag, terms)}</span>`).join('')}</div>
    ${articleBody}
    <p class="detail-meta detail-original-link">원문: <a href="${escapeHtml(item.source_url)}" target="_blank" rel="noreferrer">${escapeHtml(item.source_url)}</a></p>
    ${commentsSection}
  `;
  if (commentsSection) bindCommentForm(item, richState);
}

function renderGptersAuth() {
  const authenticated = Boolean(state.gptersSession.authenticated);
  if (els.gptersLoginForm) els.gptersLoginForm.hidden = authenticated;
  if (els.gptersMemberBox) els.gptersMemberBox.hidden = !authenticated;
  if (els.gptersMemberName) els.gptersMemberName.textContent = authenticated
    ? `${state.gptersSession.member?.name || 'GPTers 사용자'}님 로그인됨`
    : '';
  if (els.gptersAuthStatus) {
    els.gptersAuthStatus.textContent = authenticated
      ? '댓글 등록 위치에서 “GPTers 원본 댓글”을 선택할 수 있습니다.'
      : '로그인하면 댓글을 GPTers 원문에 직접 등록할 수 있습니다.';
  }
}

async function loadGptersSession() {
  state.gptersSession = await api('/api/gpters/session');
}

async function loginGpters(event) {
  event.preventDefault();
  const submitButton = els.gptersLoginForm?.querySelector('button[type="submit"]');
  if (submitButton) submitButton.disabled = true;
  els.gptersAuthStatus.textContent = 'GPTers에 로그인하는 중입니다...';
  try {
    state.gptersSession = await api('/api/gpters/login', {
      method: 'POST',
      body: JSON.stringify({
        usernameOrEmail: els.gptersLoginEmail.value.trim(),
        password: els.gptersLoginPassword.value,
      }),
    });
    els.gptersLoginPassword.value = '';
    renderGptersAuth();
    const item = state.items.find((entry) => entry.id === state.selectedId);
    if (state.inspectorOpen && item) await openInspector(item);
  } catch (error) {
    els.gptersAuthStatus.textContent = `로그인 실패: ${error.message}`;
  } finally {
    if (submitButton) submitButton.disabled = false;
  }
}

async function logoutGpters() {
  state.gptersSession = await api('/api/gpters/logout', { method: 'POST', body: '{}' });
  renderGptersAuth();
  const item = state.items.find((entry) => entry.id === state.selectedId);
  if (state.inspectorOpen && item) await openInspector(item);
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

function updateInspectorModal() {
  if (!els.inspectorModal) return;
  const shouldShow = state.inspectorOpen;
  els.inspectorModal.classList.toggle('hidden', !shouldShow);
  els.inspectorModal.setAttribute('aria-hidden', String(!shouldShow));
  document.body.style.overflow = shouldShow ? 'hidden' : '';
}

async function openInspector(item) {
  if (!item) return;
  const requestId = ++state.richRequestId;
  state.selectedId = item.id;
  state.inspectorOpen = true;
  renderDetail(item, { loading: true });
  updateInspectorModal();
  try {
    const [richResult, localResult] = await Promise.allSettled([
      api(`/api/posts/${item.id}/rich`),
      api(`/api/posts/${item.id}/comments`),
    ]);
    if (requestId !== state.richRequestId || !state.inspectorOpen || state.selectedId !== item.id) return;
    const richArticle = richResult.status === 'fulfilled'
      ? richResult.value
      : { error: richResult.reason?.message || '원문을 불러오지 못했습니다.' };
    richArticle.localComments = localResult.status === 'fulfilled' ? (localResult.value.items || []) : [];
    renderDetail(item, richArticle);
  } catch (error) {
    if (requestId !== state.richRequestId || !state.inspectorOpen || state.selectedId !== item.id) return;
    renderDetail(item, { error: error.message, localComments: [] });
  }
}

function closeInspector() {
  state.richRequestId += 1;
  state.inspectorOpen = false;
  updateInspectorModal();
}
function renderLoadMore() {
  if (!els.loadMoreButton) return;
  const remaining = Math.max(0, state.total - state.items.length);
  els.loadMoreButton.hidden = remaining === 0;
  if (remaining > 0) {
    const nextCount = Math.min(Number(els.pageSize.value || 10), remaining);
    els.loadMoreButton.textContent = `다음 ${nextCount.toLocaleString('ko-KR')}개 불러오기 · 남은 ${remaining.toLocaleString('ko-KR')}개`;
  }
}

function renderAll() {
  renderSummary();
  renderCategoryList();
  renderList();
  renderRuns();
  renderGptersAuth();
  renderLoadMore();
  updateInspectorModal();
}

async function loadPosts({ append = false } = {}) {
  const params = buildQueryParams();
  if (append) params.set('offset', String(state.items.length));
  const data = await api(`/api/posts?${params.toString()}`);
  state.items = append ? [...state.items, ...(data.items || [])] : (data.items || []);
  state.total = Number(data.total || state.items.length);
  state.categoryCounts = data.categoryCounts || {};
}

async function loadRuns() {
  const data = await api('/api/sync/runs');
  state.runs = data.items || [];
}

async function refreshAll() {
  state.loading = true;
  els.syncStatus.textContent = '불러오는 중...';
  try {
    await Promise.all([loadPosts(), loadRuns(), loadGptersSession()]);
    renderAll();
    els.syncStatus.textContent = '대기 중';
  } finally {
    state.loading = false;
  }
}

async function loadMore() {
  if (!els.loadMoreButton || state.items.length >= state.total) return;
  els.loadMoreButton.disabled = true;
  try {
    await loadPosts({ append: true });
    renderAll();
  } finally {
    els.loadMoreButton.disabled = false;
  }
}

function scheduleRefresh() {
  clearTimeout(debounceTimer);
  debounceTimer = setTimeout(() => {
    refreshAll().catch((error) => {
      els.syncStatus.textContent = error.message;
    });
  }, 160);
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
    els.syncStatus.textContent = `완료: saved ${result.savedCount}, updated ${result.updatedCount}, failed ${result.failedCount}`;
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
  els.pageSize.value = '10';
  state.selectedCategory = 'all';
  state.selectedId = null;
  scheduleRefresh();
}

function openFilterPanel() {
  const filterPanel = document.querySelector('.utility-panel');
  if (filterPanel) filterPanel.open = true;
  if (window.matchMedia('(max-width: 860px)').matches) {
    document.body.classList.add('mobile-nav-open');
  }
  window.setTimeout(() => els.searchBox.focus(), 80);
}

function closeMobileMenu() {
  document.body.classList.remove('mobile-nav-open');
}

[els.searchBox, els.tagFilter, els.fromDate, els.toDate, els.sortOrder, els.pageSize, els.targetCohort].forEach((el) => {
  el.addEventListener('input', scheduleRefresh);
  el.addEventListener('change', scheduleRefresh);
});
els.refreshButton.addEventListener('click', () => refreshAll().catch((error) => { els.syncStatus.textContent = error.message; }));
els.topRefreshButton?.addEventListener('click', () => refreshAll().catch((error) => { els.syncStatus.textContent = error.message; }));
els.topFilterButton?.addEventListener('click', openFilterPanel);
els.mobileMenuButton?.addEventListener('click', () => document.body.classList.toggle('mobile-nav-open'));
els.closeMobileMenuButton?.addEventListener('click', closeMobileMenu);
els.loadMoreButton?.addEventListener('click', () => loadMore().catch((error) => { els.syncStatus.textContent = error.message; }));
els.clearFiltersButton.addEventListener('click', clearFilters);
els.syncButton.addEventListener('click', syncNow);
els.gptersLoginForm?.addEventListener('submit', loginGpters);
els.gptersLogoutButton?.addEventListener('click', () => logoutGpters().catch((error) => {
  els.gptersAuthStatus.textContent = `로그아웃 실패: ${error.message}`;
}));
if (els.inspectorModal) {
  els.inspectorModal.querySelectorAll('[data-close-modal]').forEach((node) => node.addEventListener('click', closeInspector));
}
if (els.closeInspectorButton) {
  els.closeInspectorButton.addEventListener('click', closeInspector);
}

document.addEventListener('keydown', (event) => {
  if (event.key === 'Escape' && state.inspectorOpen) {
    closeInspector();
    return;
  }
  if (event.key === 'Escape' && document.body.classList.contains('mobile-nav-open')) {
    document.body.classList.remove('mobile-nav-open');
    return;
  }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
    event.preventDefault();
    openFilterPanel();
  }
});

refreshAll().catch((error) => {
  els.syncStatus.textContent = error.message;
});
