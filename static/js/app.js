import { api } from './api.js';
import { appendMessage, escapeHtml, renderReport } from './render.js';

const state = { sessionId: `session_${Math.random().toString(36).slice(2, 10)}`, waiting: false };
const $ = (selector) => document.querySelector(selector);

function toast(message, type = 'info') { const node = document.createElement('div'); node.className = `toast ${type}`; node.textContent = message; $('#toast-container').append(node); setTimeout(() => node.remove(), 3200); }
function switchPanel(name) { document.querySelectorAll('.nav-item').forEach(item => item.classList.toggle('active', item.dataset.panel === name)); document.querySelectorAll('.panel').forEach(panel => panel.classList.toggle('active', panel.id === `panel-${name}`)); if (name === 'knowledge') loadKnowledge(); if (name === 'skills') loadSkills(); }
function setWaiting(value) { state.waiting = value; $('#btn-send').disabled = value; $('#chat-input').disabled = value; }

async function sendMessage(event) { event?.preventDefault(); const input = $('#chat-input'); const text = input.value.trim(); if (!text || state.waiting) return; appendMessage($('#chat-messages'), 'user', text); input.value = ''; setWaiting(true); $('#stage-name').textContent = '面试官思考中'; try { const data = await api.chat(text, state.sessionId); appendMessage($('#chat-messages'), 'assistant', data.text); renderReport(data.report_items); $('#stage-name').textContent = data.stage || '面试进行中'; } catch (error) { appendMessage($('#chat-messages'), 'assistant', `系统暂时无法处理：${error.message}`); toast(error.message, 'error'); } finally { setWaiting(false); input.focus(); } }

async function uploadResume(file) { if (!file) return; toast(`正在读取 ${file.name}…`); try { const data = await api.uploadResume(file, state.sessionId); $('#resume-status').innerHTML = `<strong>已上传</strong><span>${escapeHtml(data.message || '')}（${data.resume_length || 0} 字）</span>`; toast('简历上传成功', 'success'); } catch (error) { toast(error.message, 'error'); } }
async function loadKnowledge() { const box = $('#knowledge-list'); box.innerHTML = '<p class="muted">加载中…</p>'; try { const data = await api.knowledge(); box.innerHTML = data.data?.length ? data.data.map(item => `<article class="list-item"><strong>${escapeHtml(item.source)}</strong><span>${escapeHtml(item.preview)}</span><em>${escapeHtml(item.doc_type || 'document')}</em></article>`).join('') : '<p class="muted">暂无知识条目。</p>'; } catch (error) { box.innerHTML = `<p class="error-text">${escapeHtml(error.message)}</p>`; } }
async function loadSkills() { const box = $('#skills-grid'); box.innerHTML = '<p class="muted">加载中…</p>'; try { const data = await api.skills(); box.innerHTML = (data.skills || []).map(skill => `<article class="skill-card"><div><h3>${escapeHtml(skill.name)}</h3><p>${escapeHtml(skill.description || '暂无描述')}</p></div><div class="skill-actions"><label class="switch"><input type="checkbox" data-action="toggle" data-name="${escapeHtml(skill.name)}" ${skill.enabled ? 'checked' : ''}><span></span></label><button class="link-danger" data-action="delete" data-name="${escapeHtml(skill.name)}">删除</button></div></article>`).join('') || '<p class="muted">暂无能力模块。</p>'; } catch (error) { box.innerHTML = `<p class="error-text">${escapeHtml(error.message)}</p>`; } }

document.addEventListener('DOMContentLoaded', () => {
  $('#session-display').textContent = state.sessionId;
  document.querySelectorAll('.nav-item').forEach(item => item.addEventListener('click', () => switchPanel(item.dataset.panel)));
  $('#chat-form').addEventListener('submit', sendMessage);
  $('#chat-input').addEventListener('keydown', event => { if (event.key === 'Enter' && !event.shiftKey) { event.preventDefault(); sendMessage(event); } });
  $('#resume-file-input').addEventListener('change', event => uploadResume(event.target.files[0]));
  $('#resume-upload-zone').addEventListener('dragover', event => { event.preventDefault(); });
  $('#resume-upload-zone').addEventListener('drop', event => { event.preventDefault(); uploadResume(event.dataTransfer.files[0]); });
  $('#btn-add-url').addEventListener('click', async () => { const input = $('#url-input'); if (!input.value.trim()) return; try { await api.addUrl(input.value.trim()); input.value = ''; toast('URL 导入成功', 'success'); loadKnowledge(); } catch (error) { toast(error.message, 'error'); } });
  $('#knowledge-file-input').addEventListener('change', async event => { try { await api.uploadKnowledge(event.target.files[0]); toast('文档导入成功', 'success'); loadKnowledge(); } catch (error) { toast(error.message, 'error'); } });
  $('#btn-add-skill').addEventListener('click', async () => { const name = $('#skill-name-input').value.trim(); if (!name) return; try { await api.addSkill(name, $('#skill-desc-input').value.trim()); $('#skill-name-input').value = ''; $('#skill-desc-input').value = ''; toast('能力模块已添加', 'success'); loadSkills(); } catch (error) { toast(error.message, 'error'); } });
  $('#skills-grid').addEventListener('change', async event => { if (event.target.dataset.action !== 'toggle') return; try { await api.toggleSkill(event.target.dataset.name, event.target.checked); toast('模块状态已更新', 'success'); } catch (error) { toast(error.message, 'error'); } });
  $('#skills-grid').addEventListener('click', async event => { if (event.target.dataset.action !== 'delete' || !confirm(`确定删除“${event.target.dataset.name}”吗？`)) return; try { await api.deleteSkill(event.target.dataset.name); loadSkills(); } catch (error) { toast(error.message, 'error'); } });
});
