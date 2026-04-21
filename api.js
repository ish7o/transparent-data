const BASE = import.meta.env.VITE_API_URL || 'http://localhost:8000'

async function req(path, opts = {}) {
  const res = await fetch(`${BASE}${path}`, opts)
  if (!res.ok) {
    const err = new Error(`HTTP ${res.status}`)
    err.status = res.status
    throw err
  }
  return res.json()
}

export const getCompanies = (q = '') =>
  req(q ? `/companies?q=${encodeURIComponent(q)}` : '/companies')

export const getCompany = (name) =>
  req(`/company/${encodeURIComponent(name)}`)

export const refreshCompany = (name) =>
  req(`/company/${encodeURIComponent(name)}/refresh`, { method: 'POST' })

export const getHealth = () => req('/health')
