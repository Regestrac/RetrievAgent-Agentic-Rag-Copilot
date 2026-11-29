const chat = document.getElementById('chat');
const form = document.getElementById('chatForm');
const question = document.getElementById('question');
const sendBtn = document.getElementById('sendBtn');
const trace = document.getElementById('trace');
const sourceUsed = document.getElementById('sourceUsed');

// Friendly names for the source values that the API returns.
const SOURCE_LABELS = {
    private_kb: 'Private KB',
    web_search: 'Web search',
    web: 'Web search',
    direct: 'Direct answer',
    insufficient_evidence: 'No evidence',
};

function escapeHtml(s = '') {
    return s.replace(/[&<>'"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;' }[c]));
}

function formatText(s = '') {
    return escapeHtml(s).replace(/\n/g, '<br>');
}

function sourceLabel(value = '') {
    return SOURCE_LABELS[value] || value || 'Unknown';
}

// Add one chat bubble and return it, so the caller can replace it later.
function addMessage(role, text, { source = '', citations = [], rewritten = '' } = {}) {
    const wrap = document.createElement('div');
    wrap.className = `message ${role}`;

    const avatar = role === 'assistant' ? '<div class="avatar" aria-hidden="true">AI</div>' : '';
    const badge = source ? `<span class="source-badge source-${escapeHtml(source)}">${escapeHtml(sourceLabel(source))}</span>` : '';
    const rewrite = rewritten ? `<p class="rewrite-note">Rewritten question: ${escapeHtml(rewritten)}</p>` : '';
    const citeHtml = citations.length
        ? `<div class="citations"><strong>Sources</strong>${citations.map(c => `<div class="citation">${c.url
            ? `<a href="${escapeHtml(c.url)}" target="_blank" rel="noopener">${escapeHtml(c.title)}</a>`
            : `<span>${escapeHtml(c.title)}</span>`}</div>`).join('')}</div>`
        : '';

    wrap.innerHTML = `${avatar}<div class="bubble"><div class="bubble-text">${formatText(text)}</div>${rewrite}
        ${badge ? `<div class="bubble-meta">${badge}</div>` : ''}${citeHtml}</div>`;
    chat.appendChild(wrap);
    chat.scrollTop = chat.scrollHeight;
    return wrap;
}

function renderTrace(items = []) {
    trace.innerHTML = items.length
        ? items.map((x, i) => `<div class="trace-item"><span class="trace-index">${i + 1}</span>${escapeHtml(x)}</div>`).join('')
        : '<div class="empty">No trace.</div>';
}

function setSource(value) {
    sourceUsed.textContent = sourceLabel(value);
    sourceUsed.className = value ? `source-value source-${value}` : 'source-value';
}

function setBusy(busy) {
    sendBtn.disabled = busy;
    sendBtn.textContent = busy ? 'Thinking...' : 'Ask agent';
}

async function askAgent(q) {
    addMessage('user', q);
    question.value = '';
    resizeQuestion();

    const pending = addMessage('assistant', 'Searching the knowledge base...');
    pending.classList.add('pending');
    renderTrace(['Running LangGraph workflow...']);
    setSource('Running');
    setBusy(true);

    try {
        const res = await fetch('/api/chat', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ question: q }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.detail || 'Request failed');

        pending.remove();
        addMessage('assistant', data.answer, {
            source: data.source_used,
            citations: data.citations || [],
            rewritten: data.rewritten_query !== q ? data.rewritten_query : '',
        });
        renderTrace(data.trace || []);
        setSource(data.source_used);
    } catch (e) {
        pending.remove();
        addMessage('assistant', `Error: ${e.message}`, { source: 'error' });
        renderTrace(['Request failed']);
        setSource('error');
    } finally {
        setBusy(false);
    }
}

// Grow the text box as the user types, up to a fixed height.
function resizeQuestion() {
    question.style.height = 'auto';
    question.style.height = `${Math.min(question.scrollHeight, 160)}px`;
}

form.addEventListener('submit', e => {
    e.preventDefault();
    const q = question.value.trim();
    if (q && !sendBtn.disabled) askAgent(q);
});

question.addEventListener('input', resizeQuestion);
question.addEventListener('keydown', e => {
    if (e.key === 'Enter' && !e.shiftKey) {
        e.preventDefault();
        form.requestSubmit();
    }
});

document.querySelectorAll('.example').forEach(b => b.addEventListener('click', () => askAgent(b.textContent.trim())));

const modal = document.getElementById('uploadModal');
const uploadStatus = document.getElementById('uploadStatus');
const fileInput = document.getElementById('fileInput');
const adminKey = document.getElementById('adminKey');

function openModal() {
    modal.classList.remove('hidden');
    adminKey.focus();
}

// The top bar has a second button that shows on small screens.
// Small screens: show the trace panel as an overlay drawer.
const shell = document.querySelector('.shell');
const toggleTrace = document.getElementById('toggleTrace');
toggleTrace.addEventListener('click', () => {
    const open = shell.classList.toggle('trace-open');
    toggleTrace.setAttribute('aria-expanded', String(open));
});
document.getElementById('closeTrace').addEventListener('click', () => {
    shell.classList.remove('trace-open');
    toggleTrace.setAttribute('aria-expanded', 'false');
});

document.getElementById('openUpload').addEventListener('click', openModal);
document.getElementById('openUploadTop').addEventListener('click', openModal);
document.getElementById('closeUpload').addEventListener('click', () => modal.classList.add('hidden'));
modal.addEventListener('click', e => {
    if (e.target === modal) modal.classList.add('hidden');
});
document.addEventListener('keydown', e => {
    if (e.key === 'Escape' && !modal.classList.contains('hidden')) modal.classList.add('hidden');
});

document.getElementById('uploadBtn').addEventListener('click', async () => {
    const file = fileInput.files[0];
    const key = adminKey.value.trim();

    if (!key) {
        uploadStatus.textContent = 'Enter the admin API key first.';
        adminKey.focus();
        return;
    }
    if (!file) {
        uploadStatus.textContent = 'Choose a file first.';
        return;
    }

    uploadStatus.textContent = 'Indexing document...';
    const fd = new FormData();
    fd.append('file', file);

    try {
        const r = await fetch('/api/ingest', { method: 'POST', headers: { 'X-Admin-Key': key }, body: fd });
        const d = await r.json();
        if (!r.ok) throw new Error(d.detail || 'Upload failed');
        uploadStatus.textContent = `Indexed ${d.file}: ${d.chunks} chunks, ${d.ids_created} vectors.`;
        fileInput.value = '';
    } catch (e) {
        uploadStatus.textContent = `Error: ${e.message}`;
    }
});
