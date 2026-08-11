export const escapeHtml = (value = '') => { const node = document.createElement('span'); node.textContent = value; return node.innerHTML; };

export function markdownLite(value = '') {
  return escapeHtml(value).replace(/```(\w*)\n([\s\S]*?)```/g, '<pre><code>$2</code></pre>').replace(/`([^`]+)`/g, '<code>$1</code>').replace(/\*\*([^*]+)\*\*/g, '<strong>$1</strong>').replace(/\n/g, '<br>');
}

export function appendMessage(container, role, text) {
  const item = document.createElement('div'); item.className = `message ${role}`;
  item.innerHTML = `<div class="avatar">${role === 'assistant' ? 'AI' : 'ME'}</div><div class="message-content">${markdownLite(text)}</div>`;
  container.append(item); container.scrollTop = container.scrollHeight;
}

export function renderReport(items = []) {
  const list = document.querySelector('#report-list'); document.querySelector('#report-count').textContent = items.length;
  if (!items.length) { list.innerHTML = '<p class="muted">回答后，这里会显示证据缺口和下一步改进建议。</p>'; return; }
  list.innerHTML = items.map(item => `<article class="report-item"><div class="report-meta"><span>${escapeHtml(item.gap_type || '回答缺口')}</span><b>${escapeHtml(item.severity || 'medium')}</b></div><p>${escapeHtml(item.gap_reason || '需要补充更具体的项目证据。')}</p><small>${escapeHtml(item.hint || '补充你的个人贡献、数据基线和技术取舍。')}</small></article>`).join('');
}
