async function request(url, options = {}) {
  const response = await fetch(url, options);
  const data = await response.json().catch(() => ({}));
  if (!response.ok || data.error) throw new Error(data.error || `请求失败（${response.status}）`);
  return data;
}

export const api = {
  chat: (query, sessionId) => request(`/api/chat?query=${encodeURIComponent(query)}&session_id=${encodeURIComponent(sessionId)}`, { method: 'POST' }),
  uploadResume: (file, sessionId) => { const body = new FormData(); body.append('file', file); body.append('session_id', sessionId); return request('/api/resume/upload', { method: 'POST', body }); },
  addUrl: (url) => request(`/api/knowledge/url?url=${encodeURIComponent(url)}`, { method: 'POST' }),
  uploadKnowledge: (file) => { const body = new FormData(); body.append('file', file); return request('/api/knowledge/upload', { method: 'POST', body }); },
  knowledge: () => request('/api/knowledge/list?limit=30'),
  skills: () => request('/api/skills'),
  addSkill: (name, description) => request(`/api/skills?name=${encodeURIComponent(name)}&description=${encodeURIComponent(description)}&content=`, { method: 'POST' }),
  toggleSkill: (name, enabled) => request(`/api/skills/${encodeURIComponent(name)}/toggle?enabled=${enabled}`, { method: 'PUT' }),
  deleteSkill: (name) => request(`/api/skills/${encodeURIComponent(name)}`, { method: 'DELETE' }),
};
