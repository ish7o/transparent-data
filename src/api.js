const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function request(endpoint, options = {}) {
  const url = `${API_BASE}${endpoint}`
  const response = await fetch(url, {
    ...options,
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
  })

  if (!response.ok) {
    const error = await response.json().catch(() => ({ detail: response.statusText }))
    throw new Error(error.detail || `HTTP ${response.status}`)
  }

  return response.json()
}

export async function getCompanies(q = '') {
  const params = q ? `?q=${encodeURIComponent(q)}` : ''
  return request(`/companies${params}`)
}

export async function getCompany(name) {
  return request(`/company/${encodeURIComponent(name)}`)
}

export async function refreshCompany(name) {
  return request(`/company/${encodeURIComponent(name)}/refresh`, {
    method: 'POST',
  })
}
