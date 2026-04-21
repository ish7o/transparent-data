import { useState, useEffect, useCallback } from 'react'
import { getCompanies, getCompany, refreshCompany } from './api.js'
import RiskGraph from './components/RiskGraph.jsx'
import CompanyPanel from './components/CompanyPanel.jsx'
import { RISK_COLOR } from './components/RiskGraph.jsx'

// ── Legend ────────────────────────────────────────────────────────────────────

function Legend() {
  return (
    <div style={{
      position: 'absolute', bottom: 20, left: 20, zIndex: 10,
      background: 'rgba(10,12,19,0.82)',
      border: '1px solid rgba(255,255,255,0.06)',
      borderRadius: 8,
      padding: '12px 14px',
      backdropFilter: 'blur(8px)',
    }}>
      <div style={{
        fontSize: '8px', color: 'var(--text-3)',
        letterSpacing: '0.14em', marginBottom: '9px',
        fontFamily: 'var(--font-mono)', textTransform: 'uppercase',
      }}>
        Risk level
      </div>
      {[['low','Low'],['moderate','Moderate'],['elevated','Elevated'],['high','High'],['critical','Critical']].map(([k, l]) => (
        <div key={k} style={{ display: 'flex', alignItems: 'center', gap: 7, marginBottom: 5 }}>
          <div style={{
            width: 7, height: 7, borderRadius: '50%',
            background: RISK_COLOR[k],
            boxShadow: `0 0 5px ${RISK_COLOR[k]}`,
          }} />
          <span style={{ fontSize: '10px', color: 'var(--text-2)', fontFamily: 'var(--font-mono)' }}>{l}</span>
        </div>
      ))}
      <div style={{ width: '100%', height: 1, background: 'rgba(255,255,255,0.05)', margin: '9px 0' }} />
      <div style={{ fontSize: '8px', color: 'var(--text-3)', letterSpacing: '0.1em', marginBottom: '6px', fontFamily: 'var(--font-mono)' }}>
        Node size = article count
      </div>
    </div>
  )
}

// ── Hint ──────────────────────────────────────────────────────────────────────

function GraphHint({ visible }) {
  if (!visible) return null
  return (
    <div style={{
      position: 'absolute', bottom: 20, right: 20, zIndex: 10,
      background: 'rgba(10,12,19,0.7)',
      border: '1px solid rgba(255,255,255,0.05)',
      borderRadius: 6,
      padding: '8px 12px',
      fontSize: '9.5px', color: 'var(--text-3)',
      fontFamily: 'var(--font-mono)',
      letterSpacing: '0.06em',
      pointerEvents: 'none',
      lineHeight: 1.7,
    }}>
      click node to inspect · scroll to zoom · drag to pan
    </div>
  )
}

// ── App ────────────────────────────────────────────────────────────────────────

export default function App() {
  const [companies,     setCompanies]     = useState([])
  const [loading,       setLoading]       = useState(true)
  const [error,         setError]         = useState(null)
  const [selected,      setSelected]      = useState(null)   // selected company name
  const [detail,        setDetail]        = useState(null)   // full company data
  const [detailLoading, setDetailLoading] = useState(false)
  const [searchVal,     setSearchVal]     = useState('')
  const [hintVisible,   setHintVisible]   = useState(true)

  // ── Load companies ───────────────────────────────────────────────────────
  const loadCompanies = useCallback(async (q = '') => {
    try {
      setLoading(true)
      setError(null)
      const data = await getCompanies(q)
      setCompanies(data)
    } catch (e) {
      setError(e.message)
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => { loadCompanies() }, [loadCompanies])

  // Hide hint after first interaction
  useEffect(() => {
    const t = setTimeout(() => setHintVisible(false), 6000)
    return () => clearTimeout(t)
  }, [])

  // ── Select company ───────────────────────────────────────────────────────
  const handleSelect = useCallback(async (name) => {
    setHintVisible(false)

    if (!name || selected === name) {
      setSelected(null)
      setDetail(null)
      return
    }

    setSelected(name)
    setDetailLoading(true)
    setDetail(null)

    try {
      const data = await getCompany(name)
      setDetail(data)
    } catch {
      // Not in cache — fall back to list entry
      const basic = companies.find(c => c.company === name) || null
      setDetail(basic)
    } finally {
      setDetailLoading(false)
    }
  }, [selected, companies])

  // ── Refresh ──────────────────────────────────────────────────────────────
  const handleRefresh = async (name) => {
    try {
      setDetailLoading(true)
      const result = await refreshCompany(name)
      if (result.score) setDetail(result.score)
      await loadCompanies() // refresh graph
    } finally {
      setDetailLoading(false)
    }
  }

  // ── Search ───────────────────────────────────────────────────────────────
  const handleSearch = (e) => {
    e.preventDefault()
    loadCompanies(searchVal)
    setSelected(null)
    setDetail(null)
  }

  // ── Render ───────────────────────────────────────────────────────────────
  return (
    <div style={{
      display: 'flex', flexDirection: 'column',
      height: '100vh', background: 'var(--bg)', overflow: 'hidden',
    }}>

      {/* ── Header ── */}
      <header style={{
        height: 'var(--header-h)',
        borderBottom: '1px solid var(--border)',
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '0 22px',
        flexShrink: 0,
        background: 'rgba(4,5,10,0.92)',
        backdropFilter: 'blur(12px)',
        zIndex: 20,
      }}>
        {/* Logo / title */}
        <div style={{ display: 'flex', alignItems: 'center', gap: 14 }}>
          <svg width="18" height="18" viewBox="0 0 18 18" fill="none">
            <circle cx="9" cy="9" r="7.5" stroke="#7dd3fc" strokeWidth="1.2" opacity="0.6" />
            <circle cx="9" cy="9" r="3" fill="#7dd3fc" opacity="0.9" />
            <line x1="9" y1="1.5" x2="9" y2="4.5" stroke="#7dd3fc" strokeWidth="1.2" opacity="0.5" />
            <line x1="9" y1="13.5" x2="9" y2="16.5" stroke="#7dd3fc" strokeWidth="1.2" opacity="0.5" />
            <line x1="1.5" y1="9" x2="4.5" y2="9" stroke="#7dd3fc" strokeWidth="1.2" opacity="0.5" />
            <line x1="13.5" y1="9" x2="16.5" y2="9" stroke="#7dd3fc" strokeWidth="1.2" opacity="0.5" />
          </svg>
          <span style={{
            fontFamily: 'var(--font-display)', fontWeight: 800,
            fontSize: '13px', letterSpacing: '0.12em',
            textTransform: 'uppercase', color: 'var(--text)',
          }}>
            Risk Intelligence
          </span>
          <span style={{
            fontSize: '9px', color: 'var(--text-3)',
            fontFamily: 'var(--font-mono)', letterSpacing: '0.08em',
          }}>
            {companies.length} entities indexed
          </span>
        </div>

        {/* Search */}
        <form onSubmit={handleSearch} style={{ display: 'flex', gap: 6 }}>
          <input
            value={searchVal}
            onChange={e => setSearchVal(e.target.value)}
            placeholder="Search entity…"
            style={{
              background: 'var(--surface)',
              border: '1px solid var(--border)',
              borderRadius: 6,
              padding: '5px 12px',
              color: 'var(--text)',
              fontFamily: 'var(--font-mono)',
              fontSize: '11.5px',
              width: 200,
              transition: 'border-color 0.15s',
            }}
            onFocus={e => e.target.style.borderColor = 'rgba(255,255,255,0.18)'}
            onBlur={e  => e.target.style.borderColor = 'var(--border)'}
          />
          <button type="submit" style={{
            background: 'var(--surface-2)',
            border: '1px solid var(--border)',
            borderRadius: 6,
            padding: '5px 13px',
            color: 'var(--text-2)',
            fontSize: '13px',
          }}>
            ⌕
          </button>
        </form>
      </header>

      {/* ── Body ── */}
      <div style={{ flex: 1, display: 'flex', overflow: 'hidden', position: 'relative' }}>

        {/* Graph area */}
        <div style={{ flex: 1, position: 'relative', overflow: 'hidden' }}>

          {loading && (
            <Centred>
              <Spinner />
              <span style={{ marginTop: 14, fontSize: '10px', color: 'var(--text-3)', letterSpacing: '0.12em' }}>
                LOADING GRAPH…
              </span>
            </Centred>
          )}

          {!loading && error && (
            <Centred>
              <span style={{ color: 'var(--high)', fontSize: '11px', fontFamily: 'var(--font-mono)', marginBottom: 12 }}>
                {error}
              </span>
              <button
                onClick={() => loadCompanies()}
                style={{
                  background: 'transparent',
                  border: '1px solid var(--border-2)',
                  borderRadius: 5,
                  padding: '6px 14px',
                  color: 'var(--text-2)',
                  fontSize: '10px',
                  letterSpacing: '0.08em',
                  fontFamily: 'var(--font-mono)',
                }}
              >
                RETRY
              </button>
            </Centred>
          )}

          {!loading && !error && companies.length === 0 && (
            <Centred>
              <span style={{ fontSize: '11px', color: 'var(--text-3)', fontFamily: 'var(--font-mono)', letterSpacing: '0.1em' }}>
                NO DATA — use POST /company/{'{name}'}/refresh to populate
              </span>
            </Centred>
          )}

          {!loading && !error && companies.length > 0 && (
            <>
              <RiskGraph
                companies={companies}
                selected={selected}
                onSelect={handleSelect}
              />
              <Legend />
              <GraphHint visible={hintVisible} />
            </>
          )}
        </div>

        {/* Side panel */}
        {(selected || detailLoading) && (
          <CompanyPanel
            company={detail}
            loading={detailLoading}
            onClose={() => handleSelect(null)}
            onRefresh={handleRefresh}
          />
        )}
      </div>
    </div>
  )
}

// ── Utility components ────────────────────────────────────────────────────────

function Centred({ children }) {
  return (
    <div style={{
      position: 'absolute', inset: 0,
      display: 'flex', flexDirection: 'column',
      alignItems: 'center', justifyContent: 'center',
    }}>
      {children}
    </div>
  )
}

function Spinner() {
  return (
    <div style={{
      width: 26, height: 26, borderRadius: '50%',
      border: '2px solid var(--border-2)',
      borderTopColor: 'var(--text-3)',
      animation: 'spin 0.85s linear infinite',
    }} />
  )
}
