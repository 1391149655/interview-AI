/**
 * 智能面试官 v2.0 - 前端应用逻辑
 * WebSocket 实时通信 + 多面板管理
 */

// ============================================================
// State
// ============================================================
const state = {
    sessionId: 'session_' + Math.random().toString(36).substr(2, 8),
    ws: null,
    currentPanel: 'chat',
    isWaiting: false,
    currentStage: 'intro',
};

// ============================================================
// DOM Ready
// ============================================================
document.addEventListener('DOMContentLoaded', () => {
    initNavigation();
    initChat();
    initResumeUpload();
    initKnowledge();
    initSkills();
    updateSessionDisplay();
});

// ============================================================
// Navigation
// ============================================================
function initNavigation() {
    document.querySelectorAll('.nav-item').forEach(item => {
        item.addEventListener('click', () => {
            const panel = item.dataset.panel;
            switchPanel(panel);
        });
    });
}

function switchPanel(panelName) {
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    document.querySelectorAll('.panel').forEach(p => p.classList.remove('active'));

    document.querySelector(`.nav-item[data-panel="${panelName}"]`)?.classList.add('active');
    document.getElementById(`panel-${panelName}`)?.classList.add('active');
    state.currentPanel = panelName;

    // 懒加载数据
    if (panelName === 'knowledge') loadKnowledgeList();
    if (panelName === 'skills') loadSkills();
}

function updateSessionDisplay() {
    const el = document.getElementById('session-display');
    if (el) el.textContent = state.sessionId;
}

// ============================================================
// Chat
// ============================================================
function initChat() {
    const input = document.getElementById('chat-input');
    const sendBtn = document.getElementById('btn-send');

    input.addEventListener('keydown', (e) => {
        if (e.key === 'Enter' && !e.shiftKey) {
            e.preventDefault();
            sendMessage();
        }
    });

    // Auto-resize textarea
    input.addEventListener('input', () => {
        input.style.height = 'auto';
        input.style.height = Math.min(input.scrollHeight, 120) + 'px';
    });

    sendBtn.addEventListener('click', sendMessage);
}

function sendMessage() {
    const input = document.getElementById('chat-input');
    const text = input.value.trim();
    if (!text || state.isWaiting) return;

    appendMessage('user', text);
    input.value = '';
    input.style.height = 'auto';

    state.isWaiting = true;
    document.getElementById('btn-send').disabled = true;
    showTypingIndicator();

    // 使用 HTTP API（更可靠）
    fetch(`/api/chat?query=${encodeURIComponent(text)}&session_id=${encodeURIComponent(state.sessionId)}`, {
        method: 'POST',
    })
    .then(r => r.json())
    .then(data => {
        hideTypingIndicator();
        appendMessage('assistant', data.text, data.image_url);
        if (data.stage) updateStage(data.stage);
    })
    .catch(err => {
        hideTypingIndicator();
        appendMessage('assistant', '连接出错，请稍后重试。');
        console.error(err);
    })
    .finally(() => {
        state.isWaiting = false;
        document.getElementById('btn-send').disabled = false;
    });
}

function appendMessage(role, text, imageUrl) {
    const container = document.getElementById('chat-messages');

    const msgEl = document.createElement('div');
    msgEl.className = `message ${role}`;

    const avatar = role === 'assistant' ? '🎯' : '👤';

    let contentHtml = escapeHtml(text);
    // 简单的代码块渲染
    contentHtml = contentHtml.replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>');
    // 行内代码
    contentHtml = contentHtml.replace(/`([^`]+)`/g, '<code>$1</code>');
    // 粗体
    contentHtml = contentHtml.replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>');

    let imageHtml = '';
    if (imageUrl) {
        imageHtml = `<img src="${imageUrl}" class="message-image" alt="评估图表" />`;
    }

    msgEl.innerHTML = `
        <div class="message-avatar">${avatar}</div>
        <div>
            <div class="message-content">${contentHtml}</div>
            ${imageHtml}
        </div>
    `;

    container.appendChild(msgEl);
    container.scrollTop = container.scrollHeight;
}

function showTypingIndicator() {
    const container = document.getElementById('chat-messages');
    const el = document.createElement('div');
    el.className = 'message assistant';
    el.id = 'typing-indicator';
    el.innerHTML = `
        <div class="message-avatar">🎯</div>
        <div class="message-content">
            <div class="typing-indicator">
                <span></span><span></span><span></span>
            </div>
        </div>
    `;
    container.appendChild(el);
    container.scrollTop = container.scrollHeight;
}

function hideTypingIndicator() {
    document.getElementById('typing-indicator')?.remove();
}

function updateStage(stage) {
    state.currentStage = stage;
    const stageNames = {
        intro: '施压开场',
        technical: '简历深挖',
        coding: '手撕代码',
        behavioral: '抗压测试',
        closing: '冷淡总结',
    };
    const el = document.getElementById('stage-name');
    if (el) el.textContent = stageNames[stage] || stage;
}

// ============================================================
// Resume Upload
// ============================================================
function initResumeUpload() {
    const zone = document.getElementById('resume-upload-zone');
    if (!zone) return;

    const fileInput = zone.querySelector('input[type="file"]');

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
        if (e.dataTransfer.files.length) {
            uploadResume(e.dataTransfer.files[0]);
        }
    });

    fileInput.addEventListener('change', () => {
        if (fileInput.files.length) {
            uploadResume(fileInput.files[0]);
        }
    });
}

function uploadResume(file) {
    const formData = new FormData();
    formData.append('file', file);
    formData.append('session_id', state.sessionId);

    showToast('info', `正在上传简历: ${file.name}...`);

    fetch('/api/resume/upload', {
        method: 'POST',
        body: formData,
    })
    .then(r => r.json())
    .then(data => {
        showToast('success', data.message || '简历上传成功！');
        document.getElementById('resume-status').innerHTML = `
            <div style="color: var(--success); font-size: 14px;">
                ✅ 简历已上传 (${data.resume_length} 字)
            </div>
        `;
    })
    .catch(err => {
        showToast('error', '简历上传失败，请重试。');
        console.error(err);
    });
}

// ============================================================
// Knowledge Base
// ============================================================
function initKnowledge() {
    document.getElementById('btn-add-url')?.addEventListener('click', addKnowledgeUrl);
    const knowledgeFileInput = document.getElementById('knowledge-file-input');
    knowledgeFileInput?.addEventListener('change', () => {
        if (knowledgeFileInput.files.length) {
            uploadKnowledge(knowledgeFileInput.files[0]);
        }
    });
}

function addKnowledgeUrl() {
    const input = document.getElementById('url-input');
    const url = input.value.trim();
    if (!url) return;

    showToast('info', '正在导入 URL...');

    fetch(`/api/knowledge/url?url=${encodeURIComponent(url)}`, {
        method: 'POST',
    })
    .then(r => r.json())
    .then(data => {
        showToast('success', data.message);
        input.value = '';
        loadKnowledgeList();
    })
    .catch(err => {
        showToast('error', '导入失败。');
        console.error(err);
    });
}

function uploadKnowledge(file) {
    const formData = new FormData();
    formData.append('file', file);

    showToast('info', `正在导入文档: ${file.name}...`);

    fetch('/api/knowledge/upload', {
        method: 'POST',
        body: formData,
    })
    .then(r => r.json())
    .then(data => {
        showToast('success', data.message);
        loadKnowledgeList();
    })
    .catch(err => {
        showToast('error', '文档导入失败。');
        console.error(err);
    });
}

function loadKnowledgeList() {
    const container = document.getElementById('knowledge-list');
    if (!container) return;

    container.innerHTML = '<div class="spinner"></div>';

    fetch('/api/knowledge/list?limit=30')
    .then(r => r.json())
    .then(data => {
        if (!data.data || data.data.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="icon">📚</div>
                    <h3>知识库为空</h3>
                    <p>上传文档或导入 URL 来充实面试知识库</p>
                </div>
            `;
            return;
        }

        const typeIcons = {
            parent: '📄',
            child: '📋',
            flat: '📝',
            unknown: '📎',
        };

        container.innerHTML = data.data.map(item => `
            <div class="knowledge-item">
                <div class="ki-icon">${typeIcons[item.doc_type] || '📎'}</div>
                <div class="ki-info">
                    <div class="ki-source">${escapeHtml(item.source)}</div>
                    <div class="ki-preview">${escapeHtml(item.preview)}</div>
                </div>
                <span class="ki-badge">${item.doc_type}</span>
            </div>
        `).join('');
    })
    .catch(err => {
        container.innerHTML = '<div class="empty-state"><p>加载失败</p></div>';
        console.error(err);
    });
}

// ============================================================
// Skills
// ============================================================
function initSkills() {
    document.getElementById('btn-add-skill')?.addEventListener('click', addNewSkill);
}

function loadSkills() {
    const container = document.getElementById('skills-grid');
    if (!container) return;

    container.innerHTML = '<div class="spinner"></div>';

    fetch('/api/skills')
    .then(r => r.json())
    .then(data => {
        const skills = data.skills || [];
        if (skills.length === 0) {
            container.innerHTML = `
                <div class="empty-state">
                    <div class="icon">⚡</div>
                    <h3>暂无技能模块</h3>
                    <p>添加技能模块来增强面试官的专业能力</p>
                </div>
            `;
            return;
        }

        container.innerHTML = skills.map(skill => `
            <div class="skill-card">
                <div class="skill-name">⚡ ${escapeHtml(skill.name)}</div>
                <div class="skill-desc">${escapeHtml(skill.description || '无描述')}</div>
                <div class="skill-actions">
                    <label class="toggle">
                        <input type="checkbox" ${skill.enabled ? 'checked' : ''} 
                               onchange="toggleSkill('${escapeHtml(skill.name)}', this.checked)">
                        <span class="slider"></span>
                    </label>
                    <button class="btn btn-danger btn-sm" onclick="deleteSkill('${escapeHtml(skill.name)}')">删除</button>
                </div>
            </div>
        `).join('');
    })
    .catch(err => {
        container.innerHTML = '<div class="empty-state"><p>加载失败</p></div>';
        console.error(err);
    });
}

function toggleSkill(name, enabled) {
    fetch(`/api/skills/${encodeURIComponent(name)}/toggle?enabled=${enabled}`, {
        method: 'PUT',
    })
    .then(r => r.json())
    .then(data => showToast('success', data.message || data.error))
    .catch(() => showToast('error', '操作失败'));
}

function deleteSkill(name) {
    if (!confirm(`确定删除技能 "${name}"？`)) return;

    fetch(`/api/skills/${encodeURIComponent(name)}`, {
        method: 'DELETE',
    })
    .then(r => r.json())
    .then(data => {
        showToast('success', data.message || data.error);
        loadSkills();
    })
    .catch(() => showToast('error', '删除失败'));
}

function addNewSkill() {
    const nameInput = document.getElementById('skill-name-input');
    const descInput = document.getElementById('skill-desc-input');
    const name = nameInput.value.trim();
    const desc = descInput.value.trim();
    if (!name) return;

    fetch(`/api/skills?name=${encodeURIComponent(name)}&description=${encodeURIComponent(desc)}&content=`, {
        method: 'POST',
    })
    .then(r => r.json())
    .then(data => {
        showToast('success', data.message);
        nameInput.value = '';
        descInput.value = '';
        loadSkills();
    })
    .catch(() => showToast('error', '添加失败'));
}

// ============================================================
// Toast Notifications
// ============================================================
function showToast(type, message) {
    const container = document.getElementById('toast-container');
    const toast = document.createElement('div');
    toast.className = `toast ${type}`;
    toast.textContent = message;
    container.appendChild(toast);

    setTimeout(() => {
        toast.style.opacity = '0';
        toast.style.transform = 'translateX(20px)';
        setTimeout(() => toast.remove(), 300);
    }, 3000);
}

// ============================================================
// Utilities
// ============================================================
function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}
