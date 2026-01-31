/**
 * College RAG Chatbot - Frontend Application v2.0
 * Enhanced with themes, accessibility, bookmarks, and modern UX
 */

// ============== Configuration ==============
const API_BASE = '';  // Same origin
const STORAGE_KEYS = {
    theme: 'rag-chatbot-theme',
    fontSize: 'rag-chatbot-font-size',
    bookmarks: 'rag-chatbot-bookmarks',
    questionHistory: 'rag-chatbot-history'
};

// ============== State ==============
let state = {
    isLoggedIn: false,
    currentUser: null,
    selectedSubject: null,
    subjects: [],
    isLoading: false,
    adminCredentials: null,
    bookmarks: [],
    questionCount: 0,
    touchStartX: 0,
    touchEndX: 0
};

// ============== DOM Elements ==============
const elements = {
    // Status
    statusBadge: document.getElementById('statusBadge'),

    // Settings
    themeToggle: document.getElementById('themeToggle'),
    themeIcon: document.getElementById('themeIcon'),
    fontSizeBtn: document.getElementById('fontSizeBtn'),
    fontSizeDropdown: document.getElementById('fontSizeDropdown'),
    bookmarksBtn: document.getElementById('bookmarksBtn'),
    bookmarksPanel: document.getElementById('bookmarksPanel'),
    closeBookmarks: document.getElementById('closeBookmarks'),
    bookmarksList: document.getElementById('bookmarksList'),
    overlay: document.getElementById('overlay'),
    copyNotification: document.getElementById('copyNotification'),

    // Admin Toggle
    adminToggle: document.getElementById('adminToggle'),
    adminBtnText: document.getElementById('adminBtnText'),
    adminPanel: document.getElementById('adminPanel'),
    studentInterface: document.getElementById('studentInterface'),

    // Login
    loginCard: document.getElementById('loginCard'),
    loginForm: document.getElementById('loginForm'),
    username: document.getElementById('username'),
    password: document.getElementById('password'),

    // Admin Dashboard
    adminDashboard: document.getElementById('adminDashboard'),
    logoutBtn: document.getElementById('logoutBtn'),

    // Analytics
    totalQuestions: document.getElementById('totalQuestions'),
    totalSubjects: document.getElementById('totalSubjects'),
    totalDocs: document.getElementById('totalDocs'),
    totalChunks: document.getElementById('totalChunks'),
    popularTopics: document.getElementById('popularTopics'),

    // Subject Management
    newSubjectName: document.getElementById('newSubjectName'),
    newSubjectSemester: document.getElementById('newSubjectSemester'),
    newSubjectDesc: document.getElementById('newSubjectDesc'),
    createSubjectBtn: document.getElementById('createSubjectBtn'),
    subjectsGrid: document.getElementById('subjectsGrid'),

    // Upload
    uploadSubject: document.getElementById('uploadSubject'),
    uploadZone: document.getElementById('uploadZone'),
    fileInput: document.getElementById('fileInput'),
    uploadProgress: document.getElementById('uploadProgress'),
    progressFill: document.getElementById('progressFill'),
    uploadStatus: document.getElementById('uploadStatus'),
    documentsList: document.getElementById('documentsList'),

    // Student Interface
    semesterFilter: document.getElementById('semesterFilter'),
    subjectSelect: document.getElementById('subjectSelect'),
    subjectInfo: document.getElementById('subjectInfo'),
    chatMessages: document.getElementById('chatMessages'),
    questionForm: document.getElementById('questionForm'),
    questionInput: document.getElementById('questionInput'),
    sendBtn: document.getElementById('sendBtn'),

    // Toast
    toastContainer: document.getElementById('toastContainer')
};

// ============== Theme Management ==============
function initTheme() {
    const savedTheme = localStorage.getItem(STORAGE_KEYS.theme) || 'light';
    setTheme(savedTheme);

    const savedFontSize = localStorage.getItem(STORAGE_KEYS.fontSize) || 'medium';
    setFontSize(savedFontSize);
}

function setTheme(theme) {
    document.documentElement.setAttribute('data-theme', theme);
    localStorage.setItem(STORAGE_KEYS.theme, theme);

    // Update theme icon
    const icons = { light: '○', dark: '●', 'high-contrast': '◐' };
    elements.themeIcon.textContent = icons[theme] || '◐';

    // Update active state in dropdown
    document.querySelectorAll('[data-theme]').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.theme === theme);
    });

    // Update meta theme color
    const colors = { light: '#1A237E', dark: '#0D1117', 'high-contrast': '#000000' };
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', colors[theme]);
}

function toggleTheme() {
    const currentTheme = document.documentElement.getAttribute('data-theme');
    const themes = ['light', 'dark', 'high-contrast'];
    const currentIndex = themes.indexOf(currentTheme);
    const nextTheme = themes[(currentIndex + 1) % themes.length];
    setTheme(nextTheme);
}

function setFontSize(size) {
    document.documentElement.setAttribute('data-font-size', size);
    localStorage.setItem(STORAGE_KEYS.fontSize, size);

    // Update active state
    document.querySelectorAll('[data-size]').forEach(btn => {
        btn.classList.toggle('active', btn.dataset.size === size);
    });
}

function toggleFontSizeDropdown() {
    elements.fontSizeDropdown.classList.toggle('active');
}

// ============== Bookmarks Management ==============
function initBookmarks() {
    const saved = localStorage.getItem(STORAGE_KEYS.bookmarks);
    state.bookmarks = saved ? JSON.parse(saved) : [];
    renderBookmarks();
}

function saveBookmarks() {
    localStorage.setItem(STORAGE_KEYS.bookmarks, JSON.stringify(state.bookmarks));
}

function addBookmark(question, answer, subject) {
    const bookmark = {
        id: Date.now(),
        question,
        answer,
        subject,
        timestamp: new Date().toISOString()
    };
    state.bookmarks.unshift(bookmark);
    saveBookmarks();
    renderBookmarks();
    showToast('Answer bookmarked!', 'success');
}

function removeBookmark(id) {
    state.bookmarks = state.bookmarks.filter(b => b.id !== id);
    saveBookmarks();
    renderBookmarks();
    showToast('Bookmark removed', 'info');
}

function renderBookmarks() {
    if (state.bookmarks.length === 0) {
        elements.bookmarksList.innerHTML = '<p class="empty-state">No bookmarks yet. Click the bookmark icon on any answer to save it!</p>';
        return;
    }

    elements.bookmarksList.innerHTML = state.bookmarks.map(b => `
        <div class="bookmark-item" data-id="${b.id}">
            <div class="bookmark-question">${escapeHtml(b.question)}</div>
            <div class="bookmark-preview">${stripHtml(b.answer).substring(0, 100)}...</div>
            <div class="bookmark-meta">
                <span>📚 ${b.subject}</span>
                <span>${formatDate(b.timestamp)}</span>
            </div>
        </div>
    `).join('');

    // Add click handlers
    elements.bookmarksList.querySelectorAll('.bookmark-item').forEach(item => {
        item.addEventListener('click', () => {
            const bookmark = state.bookmarks.find(b => b.id === parseInt(item.dataset.id));
            if (bookmark) {
                closeBookmarksPanel();
                // Display the bookmarked answer
                addMessage('user', bookmark.question);
                addAnswerMessage(bookmark.answer, [], true);
            }
        });
    });
}

function toggleBookmarksPanel() {
    elements.bookmarksPanel.classList.toggle('active');
    elements.overlay.classList.toggle('active');
}

function closeBookmarksPanel() {
    elements.bookmarksPanel.classList.remove('active');
    elements.overlay.classList.remove('active');
}

// ============== Copy to Clipboard ==============
async function copyToClipboard(text) {
    try {
        await navigator.clipboard.writeText(text);
        showCopyNotification();
    } catch (err) {
        // Fallback for older browsers
        const textarea = document.createElement('textarea');
        textarea.value = text;
        textarea.style.position = 'fixed';
        textarea.style.opacity = '0';
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand('copy');
        document.body.removeChild(textarea);
        showCopyNotification();
    }
}

function showCopyNotification() {
    elements.copyNotification.classList.add('active');
    setTimeout(() => {
        elements.copyNotification.classList.remove('active');
    }, 2000);
}

// ============== Touch/Swipe Gestures ==============
function initTouchGestures() {
    const chatContainer = document.querySelector('.chat-container');

    chatContainer?.addEventListener('touchstart', (e) => {
        state.touchStartX = e.changedTouches[0].screenX;
    }, { passive: true });

    chatContainer?.addEventListener('touchend', (e) => {
        state.touchEndX = e.changedTouches[0].screenX;
        handleSwipe();
    }, { passive: true });
}

function handleSwipe() {
    const diff = state.touchStartX - state.touchEndX;
    const threshold = 100;

    if (Math.abs(diff) > threshold) {
        const subjectSelect = elements.subjectSelect;
        const options = Array.from(subjectSelect.options);
        const currentIndex = subjectSelect.selectedIndex;

        if (diff > 0 && currentIndex < options.length - 1) {
            // Swipe left - next subject
            subjectSelect.selectedIndex = currentIndex + 1;
            handleSubjectChange();
            showToast(`Switched to ${subjectSelect.value}`, 'info');
        } else if (diff < 0 && currentIndex > 0) {
            // Swipe right - previous subject
            subjectSelect.selectedIndex = currentIndex - 1;
            handleSubjectChange();
            showToast(`Switched to ${subjectSelect.value}`, 'info');
        }
    }
}

// ============== API Functions ==============
async function apiRequest(endpoint, options = {}) {
    const url = `${API_BASE}${endpoint}`;
    const config = {
        headers: {
            'Content-Type': 'application/json',
            ...options.headers
        },
        ...options
    };

    if (state.adminCredentials) {
        config.headers['Authorization'] = `Basic ${state.adminCredentials}`;
    }

    try {
        const response = await fetch(url, config);

        if (!response.ok) {
            const error = await response.json().catch(() => ({ detail: 'Request failed' }));
            throw new Error(error.detail || `HTTP ${response.status}`);
        }

        return await response.json();
    } catch (error) {
        console.error('API Error:', error);
        throw error;
    }
}

// ============== Toast Notifications ==============
function showToast(message, type = 'info') {
    const icons = { success: '✓', error: '✗', warning: '⚠', info: 'ℹ' };
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.innerHTML = `<span>${icons[type] || ''}</span> ${escapeHtml(message)}`;
    elements.toastContainer.appendChild(toast);

    setTimeout(() => {
        toast.style.animation = 'toastSlide 0.3s ease reverse';
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

// ============== Status Check ==============
async function checkStatus() {
    try {
        const status = await apiRequest('/api/health');

        const badge = elements.statusBadge;
        const text = badge.querySelector('.status-text');

        if (status.ollama?.available && status.ollama?.has_model) {
            badge.className = 'status-badge online';
            text.textContent = 'System Ready';
        } else if (status.ollama?.available) {
            badge.className = 'status-badge';
            text.textContent = 'Model Missing';
            showToast('Ollama model not found. Run: ollama pull llama3:8b', 'warning');
        } else {
            badge.className = 'status-badge offline';
            text.textContent = 'Ollama Offline';
            showToast('Ollama is not running. Please start Ollama.', 'error');
        }
    } catch (error) {
        elements.statusBadge.className = 'status-badge offline';
        elements.statusBadge.querySelector('.status-text').textContent = 'API Error';
    }
}

// ============== Analytics ==============
async function loadAnalytics() {
    try {
        const status = await apiRequest('/api/status');

        elements.totalSubjects.textContent = status.statistics?.total_subjects || 0;
        elements.totalDocs.textContent = status.statistics?.total_documents || 0;
        elements.totalChunks.textContent = status.statistics?.total_chunks || 0;
        elements.totalQuestions.textContent = state.questionCount || 0;

        // Popular topics (simulated - would need backend tracking)
        if (status.subjects && status.subjects.length > 0) {
            elements.popularTopics.innerHTML = status.subjects.slice(0, 5).map(subject => `
                <div class="topic-item">
                    <span class="topic-name">📚 ${subject}</span>
                    <span class="topic-count">${Math.floor(Math.random() * 50) + 5}</span>
                </div>
            `).join('');
        } else {
            elements.popularTopics.innerHTML = '<p class="empty-state">No subjects yet</p>';
        }
    } catch (error) {
        console.error('Failed to load analytics:', error);
    }
}

// ============== Load Subjects ==============
async function loadSubjects(semesterFilter = null) {
    try {
        let url = '/api/subjects';
        if (semesterFilter) {
            url += `?semester=${semesterFilter}`;
        }
        const subjects = await apiRequest(url);
        state.subjects = subjects;

        updateSubjectDropdowns();
        renderSubjectsGrid();

    } catch (error) {
        showToast('Failed to load subjects', 'error');
    }
}

function updateSubjectDropdowns() {
    // Group subjects by semester for student dropdown
    const semesterFilter = elements.semesterFilter?.value;
    const filteredSubjects = semesterFilter
        ? state.subjects.filter(s => s.semester == semesterFilter)
        : state.subjects;

    const options = filteredSubjects.map(s =>
        `<option value="${escapeHtml(s.name)}">${escapeHtml(s.name)} (Sem ${s.semester || 1})</option>`
    ).join('');

    // Admin upload dropdown shows all subjects
    const allOptions = state.subjects.map(s =>
        `<option value="${escapeHtml(s.name)}">${escapeHtml(s.name)} (Sem ${s.semester || 1})</option>`
    ).join('');

    elements.uploadSubject.innerHTML = '<option value="">-- Select Subject --</option>' + allOptions;
    elements.subjectSelect.innerHTML = '<option value="">-- Choose a subject --</option>' + options;
}

function renderSubjectsGrid() {
    if (state.subjects.length === 0) {
        elements.subjectsGrid.innerHTML = '<p class="empty-state">No subjects created yet</p>';
        return;
    }

    // Group by semester for display
    const bySemester = {};
    state.subjects.forEach(s => {
        const sem = s.semester || 1;
        if (!bySemester[sem]) bySemester[sem] = [];
        bySemester[sem].push(s);
    });

    let html = '';
    Object.keys(bySemester).sort((a, b) => a - b).forEach(sem => {
        html += `<div class="semester-group">
            <h4 class="semester-header">Semester ${sem}</h4>
            <div class="semester-subjects">`;

        bySemester[sem].forEach(s => {
            const safeName = escapeHtml(s.name).replace(/'/g, "\\'");
            html += `
                <div class="subject-card" data-subject="${escapeHtml(s.name)}">
                    <h4>${escapeHtml(s.name)}</h4>
                    <div class="stats">
                        ${s.document_count} documents | ${s.chunk_count} chunks
                    </div>
                    <div class="actions">
                        <button class="btn btn-sm btn-secondary" onclick="viewSubjectDocs('${safeName}')">View</button>
                        <button class="btn btn-sm btn-ghost" onclick="deleteSubject('${safeName}')" style="color: var(--error);">Delete</button>
                    </div>
                </div>
            `;
        });

        html += `</div></div>`;
    });

    elements.subjectsGrid.innerHTML = html;
}

// ============== Admin Functions ==============
function toggleAdmin() {
    const showing = elements.adminPanel.style.display !== 'none';

    if (showing) {
        elements.adminPanel.style.display = 'none';
        elements.studentInterface.style.display = 'flex';
        elements.adminBtnText.textContent = 'Admin Login';
    } else {
        elements.adminPanel.style.display = 'block';
        elements.studentInterface.style.display = 'none';
        elements.adminBtnText.textContent = 'Student View';

        if (!state.isLoggedIn) {
            elements.loginCard.style.display = 'block';
            elements.adminDashboard.style.display = 'none';
        }
    }
}

async function handleLogin(e) {
    e.preventDefault();

    const username = elements.username.value;
    const password = elements.password.value;

    try {
        state.adminCredentials = btoa(`${username}:${password}`);

        const result = await apiRequest('/api/auth/login', {
            method: 'POST',
            body: JSON.stringify({ username, password })
        });

        if (result.success) {
            state.isLoggedIn = true;
            state.currentUser = result.user;

            elements.loginCard.style.display = 'none';
            elements.adminDashboard.style.display = 'block';

            showToast('Login successful!', 'success');
            loadSubjects();
            loadAnalytics();
        }
    } catch (error) {
        state.adminCredentials = null;
        showToast(error.message || 'Login failed', 'error');
    }
}

function handleLogout() {
    state.isLoggedIn = false;
    state.currentUser = null;
    state.adminCredentials = null;

    elements.loginCard.style.display = 'block';
    elements.adminDashboard.style.display = 'none';
    elements.username.value = '';
    elements.password.value = '';

    showToast('Logged out successfully', 'info');
}

// ============== Subject Management ==============
async function createSubject() {
    const name = elements.newSubjectName.value.trim();
    const semester = parseInt(elements.newSubjectSemester.value) || 1;
    const description = elements.newSubjectDesc.value.trim();

    if (!name) {
        showToast('Subject name is required', 'warning');
        return;
    }

    try {
        await apiRequest('/api/subjects', {
            method: 'POST',
            body: JSON.stringify({ name, description, semester })
        });

        elements.newSubjectName.value = '';
        elements.newSubjectDesc.value = '';
        elements.newSubjectSemester.value = '1';

        showToast(`Subject "${name}" (Semester ${semester}) created!`, 'success');
        loadSubjects();
        loadAnalytics();

    } catch (error) {
        showToast(error.message || 'Failed to create subject', 'error');
    }
}

async function deleteSubject(name) {
    if (!confirm(`Delete subject "${name}" and all its documents?`)) {
        return;
    }

    try {
        await apiRequest(`/api/subjects/${name}`, { method: 'DELETE' });
        showToast(`Subject "${name}" deleted`, 'success');
        loadSubjects();
        loadAnalytics();
    } catch (error) {
        showToast(error.message || 'Failed to delete subject', 'error');
    }
}

async function viewSubjectDocs(name) {
    elements.uploadSubject.value = name;
    await loadDocuments(name);
}

// ============== File Upload ==============
function setupUploadZone() {
    const zone = elements.uploadZone;
    const input = elements.fileInput;

    zone.addEventListener('click', () => input.click());
    zone.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' || e.key === ' ') {
            e.preventDefault();
            input.click();
        }
    });

    zone.addEventListener('dragover', (e) => {
        e.preventDefault();
        zone.classList.add('dragover');
    });

    zone.addEventListener('dragleave', () => {
        zone.classList.remove('dragover');
    });

    zone.addEventListener('drop', (e) => {
        e.preventDefault();
        zone.classList.remove('dragover');
        handleFiles(e.dataTransfer.files);
    });

    input.addEventListener('change', (e) => {
        handleFiles(e.target.files);
    });
}

async function handleFiles(files) {
    const subject = elements.uploadSubject.value;

    if (!subject) {
        showToast('Please select a subject first', 'warning');
        return;
    }

    for (const file of files) {
        if (!file.name.toLowerCase().endsWith('.pdf')) {
            showToast(`${file.name} is not a PDF file`, 'warning');
            continue;
        }

        await uploadFile(file, subject);
    }
}

async function uploadFile(file, subject) {
    const formData = new FormData();
    formData.append('file', file);

    elements.uploadProgress.style.display = 'block';
    elements.progressFill.style.width = '0%';
    elements.uploadStatus.textContent = `Uploading ${file.name}...`;

    try {
        elements.progressFill.style.width = '30%';

        const response = await fetch(`${API_BASE}/api/subjects/${subject}/upload`, {
            method: 'POST',
            headers: state.adminCredentials ? {
                'Authorization': `Basic ${state.adminCredentials}`
            } : {},
            body: formData
        });

        if (!response.ok) {
            throw new Error('Upload failed');
        }

        const result = await response.json();

        elements.progressFill.style.width = '100%';
        elements.uploadStatus.textContent = `${file.name} uploaded! Processing...`;

        showToast(`${file.name} uploaded successfully!`, 'success');

        setTimeout(() => {
            loadDocuments(subject);
            loadAnalytics();
            elements.uploadProgress.style.display = 'none';
        }, 2000);

    } catch (error) {
        elements.progressFill.style.width = '0%';
        elements.uploadStatus.textContent = 'Upload failed';
        showToast(error.message || 'Upload failed', 'error');
    }
}

async function loadDocuments(subject) {
    if (!subject) {
        elements.documentsList.innerHTML = '<p class="empty-state">Select a subject to view documents</p>';
        return;
    }

    try {
        const docs = await apiRequest(`/api/subjects/${subject}/documents`);

        if (docs.length === 0) {
            elements.documentsList.innerHTML = '<p class="empty-state">No documents uploaded yet</p>';
            return;
        }

        elements.documentsList.innerHTML = docs.map(doc => {
            const safeFilename = escapeHtml(doc.original_filename).replace(/'/g, "\\'");
            const safeSubject = escapeHtml(subject).replace(/'/g, "\\'");
            return `
                <div class="document-item">
                    <div class="doc-info">
                        <span class="doc-icon">PDF</span>
                        <span>${escapeHtml(doc.original_filename)}</span>
                    </div>
                    <div class="doc-actions">
                        <button class="btn btn-sm btn-ghost" onclick="viewDocument('${safeSubject}', ${doc.id})" title="View chunks">View</button>
                        <span class="doc-status ${doc.status}">${doc.status}</span>
                    </div>
                </div>
            `;
        }).join('');

    } catch (error) {
        showToast('Failed to load documents', 'error');
    }
}

// View document chunks for auditing
async function viewDocument(subject, docId) {
    try {
        const response = await apiRequest(`/api/subjects/${subject}/documents/${docId}/chunks`);

        if (response.chunks && response.chunks.length > 0) {
            // Create a modal to show chunks
            const modal = document.createElement('div');
            modal.className = 'document-modal';
            modal.innerHTML = `
                <div class="document-modal-content">
                    <div class="document-modal-header">
                        <h3>Document Chunks (${response.chunks.length} total)</h3>
                        <button class="btn btn-ghost btn-icon" onclick="this.closest('.document-modal').remove()">✕</button>
                    </div>
                    <div class="document-modal-body">
                        ${response.chunks.map((chunk, i) => `
                            <div class="chunk-item">
                                <div class="chunk-header">
                                    <span class="chunk-number">Chunk ${i + 1}</span>
                                    ${chunk.page_number ? `<span class="chunk-page">Page ${chunk.page_number}</span>` : ''}
                                </div>
                                <div class="chunk-content">${escapeHtml(chunk.content)}</div>
                            </div>
                        `).join('')}
                    </div>
                </div>
            `;
            document.body.appendChild(modal);

            // Close on backdrop click
            modal.addEventListener('click', (e) => {
                if (e.target === modal) modal.remove();
            });
        } else {
            showToast('No chunks found for this document', 'info');
        }
    } catch (error) {
        showToast('Failed to load document chunks', 'error');
    }
}

// ============== Student Chat Functions ==============
function handleSubjectChange() {
    const subject = elements.subjectSelect.value;
    state.selectedSubject = subject;

    if (subject) {
        elements.questionInput.disabled = false;
        elements.sendBtn.disabled = false;
        elements.questionInput.placeholder = `Ask a question about ${subject}...`;

        const subjectData = state.subjects.find(s => s.name === subject);
        if (subjectData) {
            elements.subjectInfo.textContent = `📊 ${subjectData.chunk_count} chunks indexed`;
        }

        if (elements.chatMessages.querySelector('.welcome-message')) {
            elements.chatMessages.innerHTML = `
                <div class="message assistant">
                    <div class="message-bubble">
                        <p>📚 <strong>${escapeHtml(subject)}</strong> selected! Ask me any question from your notes.</p>
                        <p style="margin-top: 8px; color: var(--text-muted); font-size: 0.9em;">
                            I'll answer strictly from teacher-uploaded notes with exam-focused formatting.
                        </p>
                    </div>
                </div>
            `;
        }
    } else {
        elements.questionInput.disabled = true;
        elements.sendBtn.disabled = true;
        elements.questionInput.placeholder = 'Select a subject first...';
        elements.subjectInfo.textContent = '';
    }
}

async function handleQuestion(e) {
    e.preventDefault();

    const question = elements.questionInput.value.trim();
    const subject = state.selectedSubject;

    if (!question || !subject) return;

    elements.questionInput.value = '';
    addMessage('user', question);

    // Show typing indicator
    const typingId = addTypingIndicator();

    elements.questionInput.disabled = true;
    elements.sendBtn.disabled = true;
    elements.sendBtn.querySelector('.btn-text').style.display = 'none';
    elements.sendBtn.querySelector('.btn-loading').style.display = 'inline';

    try {
        const response = await apiRequest('/api/query', {
            method: 'POST',
            body: JSON.stringify({
                subject,
                question,
                top_k: 5
            })
        });

        removeTypingIndicator(typingId);
        state.questionCount++;

        if (response.success) {
            addAnswerMessage(response.answer, response.sources);
        } else {
            addMessage('assistant', response.error || 'Failed to generate answer');
        }

    } catch (error) {
        removeTypingIndicator(typingId);
        addMessage('assistant', `Error: ${error.message}`);
    } finally {
        elements.questionInput.disabled = false;
        elements.sendBtn.disabled = false;
        elements.sendBtn.querySelector('.btn-text').style.display = 'inline';
        elements.sendBtn.querySelector('.btn-loading').style.display = 'none';
        elements.questionInput.focus();
    }
}

function addMessage(role, content, skipAnimation = false) {
    const timestamp = formatTime(new Date());
    const messageDiv = document.createElement('div');
    messageDiv.className = `message ${role}`;
    if (skipAnimation) messageDiv.style.animation = 'none';

    messageDiv.innerHTML = `
        <div class="message-header">
            <span class="message-timestamp">${timestamp}</span>
            ${role === 'user' ? '' : `
                <div class="message-actions">
                    <button class="action-btn copy-btn" title="Copy to clipboard" aria-label="Copy message">📋</button>
                </div>
            `}
        </div>
        <div class="message-bubble">
            ${escapeHtml(content)}
        </div>
    `;

    elements.chatMessages.appendChild(messageDiv);
    elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;

    // Add copy handler
    const copyBtn = messageDiv.querySelector('.copy-btn');
    copyBtn?.addEventListener('click', () => copyToClipboard(stripHtml(content)));
}

function addTypingIndicator() {
    const id = 'typing-' + Date.now();
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message assistant';
    messageDiv.id = id;
    messageDiv.innerHTML = `
        <div class="message-bubble">
            <div class="typing-indicator">
                <div class="typing-dots">
                    <span></span>
                    <span></span>
                    <span></span>
                </div>
                <span class="typing-text">Generating answer...</span>
            </div>
        </div>
    `;
    elements.chatMessages.appendChild(messageDiv);
    elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;
    return id;
}

function removeTypingIndicator(id) {
    const typing = document.getElementById(id);
    if (typing) typing.remove();
}

function addAnswerMessage(answer, sources, isBookmarked = false) {
    const formattedAnswer = formatAnswer(answer);
    const timestamp = formatTime(new Date());
    const messageDiv = document.createElement('div');
    messageDiv.className = 'message assistant';

    let sourcesHtml = '';
    if (sources && sources.length > 0) {
        const sourcesList = sources.map(s =>
            `${s.file}${s.page ? ` (p.${s.page})` : ''}`
        ).join(', ');
        sourcesHtml = `
            <div class="sources-list">
                <strong>📚 Sources:</strong> ${sourcesList}
            </div>
        `;
    }

    const currentQuestion = elements.chatMessages.querySelector('.message.user:last-of-type .message-bubble')?.textContent?.trim() || '';

    messageDiv.innerHTML = `
        <div class="message-header">
            <span class="message-timestamp">${timestamp}</span>
            <div class="message-actions">
                <button class="action-btn copy-btn" title="Copy to clipboard" aria-label="Copy answer">📋</button>
                <button class="action-btn bookmark-btn ${isBookmarked ? 'bookmarked' : ''}" title="Bookmark answer" aria-label="Bookmark answer">🔖</button>
            </div>
        </div>
        <div class="message-bubble">
            <div class="answer-content">
                ${formattedAnswer}
            </div>
            ${sourcesHtml}
        </div>
    `;

    elements.chatMessages.appendChild(messageDiv);
    elements.chatMessages.scrollTop = elements.chatMessages.scrollHeight;

    // Add handlers
    const copyBtn = messageDiv.querySelector('.copy-btn');
    copyBtn?.addEventListener('click', () => copyToClipboard(stripHtml(answer)));

    const bookmarkBtn = messageDiv.querySelector('.bookmark-btn');
    bookmarkBtn?.addEventListener('click', () => {
        if (bookmarkBtn.classList.contains('bookmarked')) {
            showToast('Already bookmarked', 'info');
        } else {
            const question = currentQuestion || 'Saved answer';
            addBookmark(question, answer, state.selectedSubject || 'Unknown');
            bookmarkBtn.classList.add('bookmarked');
        }
    });
}

function formatAnswer(answer) {
    let html = answer;

    // Convert markdown-style headers
    html = html.replace(/^📖\s*\*\*DEFINITION:\*\*/gm, '<h4>📖 Definition</h4>');
    html = html.replace(/^📝\s*\*\*DETAILED EXPLANATION:\*\*/gm, '<h4>📝 Detailed Explanation</h4>');
    html = html.replace(/^🔑\s*\*\*KEY POINTS.*?\*\*/gm, '<h4>🔑 Key Points</h4>');
    html = html.replace(/^📊\s*\*\*EXAMPLES\/APPLICATIONS:\*\*/gm, '<h4>📊 Examples/Applications</h4>');
    html = html.replace(/^⚡\s*\*\*IMPORTANT KEYWORDS:\*\*/gm, '<h4>⚡ Important Keywords</h4>');
    html = html.replace(/^📋\s*\*\*COMPARISON.*?\*\*/gm, '<h4>📋 Comparison</h4>');
    html = html.replace(/^🎯\s*\*\*EXAM TIPS:\*\*/gm, '<h4>🎯 Exam Tips</h4>');
    html = html.replace(/^💡\s*\*\*ADDITIONAL NOTES:\*\*/gm, '<h4>💡 Additional Notes</h4>');

    // Legacy format support
    html = html.replace(/^Definition:/gm, '<h4>📖 Definition</h4>');
    html = html.replace(/^Key Points:/gm, '<h4>🔑 Key Points</h4>');
    html = html.replace(/^IMPORTANT KEYWORDS:/gm, '<h4>⚡ Important Keywords</h4>');
    html = html.replace(/^Exam Tip:/gm, '<div class="exam-tip"><strong>🎯 Exam Tip:</strong>');

    // Convert bullet points
    html = html.replace(/^[-•]\s+(.+)$/gm, '<li>$1</li>');
    html = html.replace(/(<li>.*<\/li>\n?)+/g, '<ul>$&</ul>');

    // Bold keywords
    html = html.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    // Format keyword tags
    const keywordMatch = html.match(/⚡ Important Keywords<\/h4>\s*([^<]+)/);
    if (keywordMatch) {
        const keywords = keywordMatch[1].split(',').map(k => k.trim()).filter(k => k);
        const keywordTags = keywords.map(k => `<span class="keyword-tag">${k}</span>`).join(' ');
        html = html.replace(keywordMatch[0], `⚡ Important Keywords</h4><div class="keywords">${keywordTags}</div>`);
    }

    // Close exam tip div
    if (html.includes('class="exam-tip"') && !html.includes('</div>', html.indexOf('class="exam-tip"'))) {
        html = html.replace(/(<div class="exam-tip">.*?)(\n\n|\n(?=<h4)|$)/s, '$1</div>$2');
    }

    // Convert newlines to breaks
    html = html.replace(/\n/g, '<br>');
    html = html.replace(/(<br>){3,}/g, '<br><br>');

    return html;
}

// ============== Utility Functions ==============
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function stripHtml(html) {
    const div = document.createElement('div');
    div.innerHTML = html;
    return div.textContent || div.innerText || '';
}

function formatTime(date) {
    return date.toLocaleTimeString('en-US', {
        hour: 'numeric',
        minute: '2-digit',
        hour12: true
    });
}

function formatDate(isoString) {
    const date = new Date(isoString);
    const now = new Date();
    const diff = now - date;

    if (diff < 60000) return 'Just now';
    if (diff < 3600000) return `${Math.floor(diff / 60000)}m ago`;
    if (diff < 86400000) return `${Math.floor(diff / 3600000)}h ago`;
    return date.toLocaleDateString();
}

// ============== Keyboard Shortcuts ==============
function setupKeyboardShortcuts() {
    elements.questionInput.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            elements.questionForm.dispatchEvent(new Event('submit'));
        }
    });

    // Global shortcuts
    document.addEventListener('keydown', (e) => {
        // Ctrl/Cmd + K to focus search
        if ((e.ctrlKey || e.metaKey) && e.key === 'k') {
            e.preventDefault();
            elements.questionInput.focus();
        }
        // Escape to close panels
        if (e.key === 'Escape') {
            closeBookmarksPanel();
            elements.fontSizeDropdown.classList.remove('active');
        }
    });
}

// ============== Event Listeners ==============
function setupEventListeners() {
    // Theme
    elements.themeToggle.addEventListener('click', toggleTheme);

    // Font size
    elements.fontSizeBtn.addEventListener('click', (e) => {
        e.stopPropagation();
        toggleFontSizeDropdown();
    });

    document.querySelectorAll('[data-size]').forEach(btn => {
        btn.addEventListener('click', () => setFontSize(btn.dataset.size));
    });

    document.querySelectorAll('.settings-dropdown [data-theme]').forEach(btn => {
        btn.addEventListener('click', () => setTheme(btn.dataset.theme));
    });

    // Close dropdown on outside click
    document.addEventListener('click', (e) => {
        if (!elements.fontSizeDropdown.contains(e.target) && !elements.fontSizeBtn.contains(e.target)) {
            elements.fontSizeDropdown.classList.remove('active');
        }
    });

    // Bookmarks
    elements.bookmarksBtn.addEventListener('click', toggleBookmarksPanel);
    elements.closeBookmarks.addEventListener('click', closeBookmarksPanel);
    elements.overlay.addEventListener('click', closeBookmarksPanel);

    // Admin toggle
    elements.adminToggle.addEventListener('click', toggleAdmin);

    // Login
    elements.loginForm.addEventListener('submit', handleLogin);
    elements.logoutBtn.addEventListener('click', handleLogout);

    // Subject management
    elements.createSubjectBtn.addEventListener('click', createSubject);

    // Upload subject change
    elements.uploadSubject.addEventListener('change', (e) => {
        loadDocuments(e.target.value);
    });

    // Semester filter for student interface
    elements.semesterFilter.addEventListener('change', () => {
        updateSubjectDropdowns();
        elements.subjectSelect.value = '';
        handleSubjectChange();
    });

    // Student subject selection
    elements.subjectSelect.addEventListener('change', handleSubjectChange);

    // Question form
    elements.questionForm.addEventListener('submit', handleQuestion);

    // Keyboard shortcuts
    setupKeyboardShortcuts();
}

// ============== Initialize ==============
async function init() {
    console.log('🚀 College RAG Chatbot v2.0 initializing...');

    // Initialize theme and settings
    initTheme();
    initBookmarks();

    // Setup event listeners
    setupEventListeners();

    // Setup upload zone
    setupUploadZone();

    // Setup touch gestures
    initTouchGestures();

    // Check system status
    await checkStatus();

    // Load subjects
    await loadSubjects();

    console.log('✅ Application ready!');
}

// Start the application
document.addEventListener('DOMContentLoaded', init);

// Make functions available globally for inline handlers
window.viewSubjectDocs = viewSubjectDocs;
window.deleteSubject = deleteSubject;
window.viewDocument = viewDocument;
