let portalData = {
  books: [],
  episodes: [],
  faqs: [],
  monetization: []
};

let journeyData = [];
let detailedList = [];
let filteredDetailed = [];
let detailedRendered = 0;
let detailedBookFilter = 'all';
let detailedSearchQuery = '';
const DETAILED_PAGE_SIZE = 40;

let currentBook = 'all';
let currentSearch = '';
let renderedCount = 0;
const PAGE_SIZE = 48;
let filteredEpisodes = [];

// Khởi chạy khi DOM load xong
document.addEventListener('DOMContentLoaded', () => {
  setupTabs();
  setupSearch();
  setupModal();
  fetchPortalData();
});

// 1. Quản lý Tabs
function setupTabs() {
  const tabBtns = document.querySelectorAll('.nav-tab-btn');
  const tabContents = document.querySelectorAll('.tab-content');

  tabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      const targetTab = btn.getAttribute('data-tab');

      tabBtns.forEach(b => b.classList.remove('active'));
      tabContents.forEach(c => c.classList.remove('active'));

      btn.classList.add('active');
      const contentEl = document.getElementById(targetTab);
      if (contentEl) {
        contentEl.classList.add('active');
      }
    });
  });
}

// 2. Fetch toàn bộ dữ liệu Portal từ Backend API
async function fetchPortalData() {
  try {
    const res = await fetch('/api/portal-data');
    if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
    portalData = await res.json();

    console.log(`[Portal] Loaded ${portalData.episodes?.length || 0} episodes, ${portalData.faqs?.length || 0} faqs.`);
    
    // Khởi tạo các view
    initBookFilters();
    applyEpisodeFilters();
    renderFaqs();
    renderMonetization();
  } catch (err) {
    console.error('[Portal] Error fetching portal data:', err);
    document.getElementById('episodes-container').innerHTML = `
      <div style="grid-column: 1/-1; text-align: center; color: #ef4444; padding: 40px;">
        Không thể tải dữ liệu Portal: ${err.message}. Vui lòng kiểm tra server.
      </div>
    `;
  }
}

// 3. Khởi tạo Book Filter Chips
function initBookFilters() {
  const container = document.getElementById('book-filters');
  if (!container || !portalData.books) return;

  container.innerHTML = '<button class="book-chip active" data-book="all">Tất Cả (8 Quyển)</button>';

  portalData.books.forEach(book => {
    const chip = document.createElement('button');
    chip.className = 'book-chip';
    chip.setAttribute('data-book', book.id);
    chip.innerText = `${book.name.split(':')[0]} (${book.episode_range})`;
    chip.title = book.name;

    chip.addEventListener('click', () => {
      document.querySelectorAll('.book-chip').forEach(c => c.classList.remove('active'));
      chip.classList.add('active');
      currentBook = book.id;
      applyEpisodeFilters();
    });

    container.appendChild(chip);
  });

  const allChip = container.querySelector('[data-book="all"]');
  allChip.addEventListener('click', () => {
    document.querySelectorAll('.book-chip').forEach(c => c.classList.remove('active'));
    allChip.classList.add('active');
    currentBook = 'all';
    applyEpisodeFilters();
  });
}

// 4. Lọc và Hiển Thị Danh Sách Hồi
function setupSearch() {
  const epInput = document.getElementById('episode-search-input');
  if (epInput) {
    epInput.addEventListener('input', (e) => {
      currentSearch = e.target.value.trim().toLowerCase();
      applyEpisodeFilters();
    });
  }

  const faqInput = document.getElementById('faq-search-input');
  if (faqInput) {
    faqInput.addEventListener('input', (e) => {
      const q = e.target.value.trim().toLowerCase();
      renderFaqs(q);
    });
  }

  const loadMoreBtn = document.getElementById('load-more-btn');
  if (loadMoreBtn) {
    loadMoreBtn.addEventListener('click', () => {
      renderEpisodeBatch();
    });
  }
}

function applyEpisodeFilters() {
  const allEps = portalData.episodes || [];
  
  filteredEpisodes = allEps.filter(ep => {
    // Lọc theo quyển
    if (currentBook !== 'all' && ep.book_id !== currentBook) {
      return false;
    }

    // Lọc theo từ khóa tìm kiếm
    if (currentSearch) {
      const matchTitle = (ep.title || '').toLowerCase().includes(currentSearch);
      const matchSummary = (ep.summary || '').toLowerCase().includes(currentSearch);
      const matchChars = (ep.characters || []).some(c => c.toLowerCase().includes(currentSearch));
      const matchArtifacts = (ep.artifacts || []).some(a => a.toLowerCase().includes(currentSearch));
      const matchEpNum = `hồi ${ep.episode_number}`.includes(currentSearch) || `chương ${ep.chapter_start}`.includes(currentSearch);

      if (!matchTitle && !matchSummary && !matchChars && !matchArtifacts && !matchEpNum) {
        return false;
      }
    }

    return true;
  });

  renderedCount = 0;
  const container = document.getElementById('episodes-container');
  container.innerHTML = '';

  if (filteredEpisodes.length === 0) {
    container.innerHTML = `
      <div style="grid-column: 1/-1; text-align: center; color: var(--text-muted); padding: 50px;">
        Không tìm thấy hồi truyện nào khớp với điều kiện tìm kiếm.
      </div>
    `;
    document.getElementById('load-more-wrapper').style.display = 'none';
    return;
  }

  document.getElementById('load-more-wrapper').style.display = 'block';
  renderEpisodeBatch();
}

function renderEpisodeBatch() {
  const container = document.getElementById('episodes-container');
  const batch = filteredEpisodes.slice(renderedCount, renderedCount + PAGE_SIZE);

  batch.forEach(ep => {
    const card = document.createElement('div');
    card.className = 'episode-card';
    
    // Lấy tên quyển
    const bookObj = portalData.books?.find(b => b.id === ep.book_id);
    const bookName = bookObj ? bookObj.name.split(':')[0] : `Quyển ${ep.book_id}`;

    // Render characters & artifacts tags
    const charTags = (ep.characters || []).slice(0, 3).map(c => `<span class="tag-char">👤 ${escapeHtml(c)}</span>`).join('');
    const artTags = (ep.artifacts || []).slice(0, 2).map(a => `<span class="tag-artifact">⚔️ ${escapeHtml(a)}</span>`).join('');

    card.innerHTML = `
      <div class="episode-header">
        <span class="ep-number">HỒI ${ep.episode_number}</span>
        <span class="ep-chapters">Chương ${ep.chapter_start} - ${ep.chapter_end}</span>
      </div>
      <div class="ep-title">${escapeHtml(ep.title)}</div>
      <div class="ep-summary">${escapeHtml(ep.summary)}</div>
      <div class="ep-meta">
        <span class="tag-book">📖 ${escapeHtml(bookName)}</span>
        ${charTags}
        ${artTags}
      </div>
      <button class="read-detail-btn" onclick="openEpisodeModal(${ep.episode_number})">Xem Chi Tiết Hồi</button>
    `;

    container.appendChild(card);
  });

  renderedCount += batch.length;

  const loadMoreBtn = document.getElementById('load-more-btn');
  if (renderedCount >= filteredEpisodes.length) {
    loadMoreBtn.innerText = `Đã hiển thị toàn bộ ${filteredEpisodes.length} hồi`;
    loadMoreBtn.disabled = true;
    loadMoreBtn.style.opacity = '0.5';
  } else {
    loadMoreBtn.innerText = `Tải Thêm 48 Hồi Tiếp Theo (${renderedCount}/${filteredEpisodes.length})`;
    loadMoreBtn.disabled = false;
    loadMoreBtn.style.opacity = '1';
  }
}

// 5. Render FAQ Accordion
function renderFaqs(searchKeyword = '') {
  const container = document.getElementById('faq-container');
  if (!container || !portalData.faqs) return;

  const filteredFaqs = portalData.faqs.filter(faq => {
    if (!searchKeyword) return true;
    const matchQ = (faq.q || '').toLowerCase().includes(searchKeyword);
    const matchA = (faq.a || '').toLowerCase().includes(searchKeyword);
    return matchQ || matchA;
  });

  container.innerHTML = '';

  if (filteredFaqs.length === 0) {
    container.innerHTML = `<div style="text-align: center; color: var(--text-muted); padding: 40px;">Không tìm thấy câu hỏi phù hợp.</div>`;
    return;
  }

  filteredFaqs.forEach(faq => {
    const item = document.createElement('div');
    item.className = 'faq-item';
    item.innerHTML = `
      <div class="faq-question">
        <div class="faq-question-text">
          <span class="faq-badge">FAQ #${faq.id}</span>
          <span>${escapeHtml(faq.q)}</span>
        </div>
        <span class="faq-arrow">▼</span>
      </div>
      <div class="faq-answer">
        ${escapeHtml(faq.a)}
      </div>
    `;

    const qEl = item.querySelector('.faq-question');
    qEl.addEventListener('click', () => {
      const isOpen = item.classList.contains('open');
      document.querySelectorAll('.faq-item').forEach(i => i.classList.remove('open'));
      if (!isOpen) {
        item.classList.add('open');
      }
    });

    container.appendChild(item);
  });
}

// 6. Render Monetization Scripts
function renderMonetization() {
  const container = document.getElementById('monetization-container');
  if (!container || !portalData.monetization) return;

  container.innerHTML = '';

  portalData.monetization.forEach(item => {
    const card = document.createElement('div');
    card.className = 'script-card';

    let contentStr = '';
    if (item.script) {
      contentStr = item.script;
    } else if (item.structure) {
      contentStr = item.structure.map(s => `[${s.part}] ${s.content}`).join('\n\n');
    }

    const typeBadge = item.type === 'tiktok_shorts_60s' ? 'TikTok / Shorts 60s' : 'YouTube Deep Dive (15-20m)';

    card.innerHTML = `
      <div class="script-card-header">
        <span class="script-badge">${typeBadge}</span>
        <button class="copy-btn" onclick="copyToClipboard(this, \`${escapeJsString(contentStr)}\`)">Sao Chép Kịch Bản</button>
      </div>
      <div class="script-title">${escapeHtml(item.title)}</div>
      <div class="script-content-box">${escapeHtml(contentStr)}</div>
    `;

    container.appendChild(card);
  });
}

// 7. Modal Quản Lý
function setupModal() {
  const modal = document.getElementById('episode-modal');
  const closeBtn = document.getElementById('modal-close-btn');

  if (closeBtn && modal) {
    closeBtn.addEventListener('click', () => modal.classList.remove('open'));
    modal.addEventListener('click', (e) => {
      if (e.target === modal) modal.classList.remove('open');
    });
  }
}

window.openEpisodeModal = function(epNum) {
  const ep = portalData.episodes?.find(e => e.episode_number === epNum);
  if (!ep) return;

  const modal = document.getElementById('episode-modal');
  const titleEl = document.getElementById('modal-title');
  const bodyEl = document.getElementById('modal-body-content');

  const bookObj = portalData.books?.find(b => b.id === ep.book_id);
  const bookName = bookObj ? bookObj.name : `Quyển ${ep.book_id}`;

  titleEl.innerText = `Hồi ${ep.episode_number}: ${ep.title}`;

  const charsHtml = (ep.characters || []).map(c => `<span class="tag-char" style="font-size: 13px; margin: 2px;">👤 ${escapeHtml(c)}</span>`).join(' ');
  const artsHtml = (ep.artifacts || []).map(a => `<span class="tag-artifact" style="font-size: 13px; margin: 2px;">⚔️ ${escapeHtml(a)}</span>`).join(' ');

  bodyEl.innerHTML = `
    <div style="margin-bottom: 16px; display: flex; gap: 10px; flex-wrap: wrap; align-items: center;">
      <span class="tag-book" style="font-size: 13px;">📖 ${escapeHtml(bookName)}</span>
      <span class="ep-chapters" style="font-size: 13px;">Chương ${ep.chapter_start} - ${ep.chapter_end}</span>
    </div>

    <h4 style="color: var(--gold-primary); margin-bottom: 8px;">Tóm Tắt Tình Tiết Cốt Lõi:</h4>
    <div style="background: rgba(0,0,0,0.3); padding: 16px; border-radius: 8px; border: 1px solid rgba(255,255,255,0.05); margin-bottom: 18px;">
      ${escapeHtml(ep.summary)}
    </div>

    <div style="margin-bottom: 14px;">
      <h4 style="color: var(--cyan-accent); margin-bottom: 6px;">Nhân Vật Nổi Bật:</h4>
      <div>${charsHtml || '<span style="color: var(--text-muted)">Không xác định</span>'}</div>
    </div>

    <div style="margin-bottom: 14px;">
      <h4 style="color: var(--purple-accent); margin-bottom: 6px;">Pháp Bảo / Bí Cảnh / Thần Thông:</h4>
      <div>${artsHtml || '<span style="color: var(--text-muted)">Không xác định</span>'}</div>
    </div>
  `;

  modal.classList.add('open');
};

// 8. Clipboard helper
window.copyToClipboard = function(btn, text) {
  navigator.clipboard.writeText(text).then(() => {
    const originalText = btn.innerText;
    btn.innerText = 'Đã Sao Chép ✓';
    btn.style.background = 'var(--jade-primary)';
    btn.style.color = '#fff';
    setTimeout(() => {
      btn.innerText = originalText;
      btn.style.background = '';
      btn.style.color = '';
    }, 2000);
  }).catch(err => {
    alert('Không thể sao chép: ' + err);
  });
};

function escapeHtml(str) {
  if (!str) return '';
  return str.replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
}

function escapeJsString(str) {
  if (!str) return '';
  return str.replace(/\\/g, '\\\\')
            .replace(/`/g, '\\`')
            .replace(/\${/g, '\\${');
}
