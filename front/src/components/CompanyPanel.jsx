import { useEffect, useRef, useState } from 'react'
import { RISK_COLOR, CAT_COLOR } from './RiskGraph.jsx'

// ── Score arc gauge ───────────────────────────────────────────────────────────

function ScoreGauge({ score, riskLabel }) {
  const R   = 52
  const CX  = 70
  const CY  = 70
  const SW  = 5

  // Arc spans 240° (from 210° to 330° going clockwise = bottom-left to bottom-right)
  const TOTAL_DEG   = 240
  const START_DEG   = 210
  const circumf     = 2 * Math.PI * R
  const arcLen      = (TOTAL_DEG / 360) * circumf
  const filled      = ((score ?? 0) / 100) * arcLen

  const toRad       = deg => (deg - 90) * (Math.PI / 180)
  const startRad    = toRad(START_DEG)
  const endRad      = toRad(START_DEG + TOTAL_DEG)

  const arc = (rad) => ({
    x: CX + R * Math.cos(rad),
    y: CY + R * Math.sin(rad),
  })

  const s = arc(startRad)
  const e = arc(endRad)

  const bgPath   = `M ${s.x} ${s.y} A ${R} ${R} 0 1 1 ${e.x} ${e.y}`

  // Filled arc
  const filledDeg = (score / 100) * TOTAL_DEG
  const filledEnd = arc(toRad(START_DEG + filledDeg))
  const large     = filledDeg > 180 ? 1 : 0
  const fillPath  = score > 0
    ? `M ${s.x} ${s.y} A ${R} ${R} 0 ${large} 1 ${filledEnd.x} ${filledEnd.y}`
    : ''

  const color = RISK_COLOR[riskLabel] || RISK_COLOR.unknown

  return (
    <svg width={140} height={120} style={{ overflow: 'visible' }}>
      {/* Track */}
      <path d={bgPath} fill="none" stroke="rgba(255,255,255,0.06)" strokeWidth={SW} strokeLinecap="round" />

      {/* Glow under filled arc */}
      {fillPath && (
        <path
          d={fillPath}
          fill="none"
          stroke={color}
          strokeWidth={SW + 6}
          strokeLinecap="round"
          opacity={0.18}
          filter="url(#gauge-glow)"
        />
      )}

      {/* Filled arc */}
      {fillPath && (
        <path
          d={fillPath}
          fill="none"
          stroke={color}
          strokeWidth={SW}
          strokeLinecap="round"
          style={{
            strokeDasharray: arcLen,
            strokeDashoffset: arcLen - filled,
            transition: 'stroke-dashoffset 0.9s cubic-bezier(.4,0,.2,1)',
          }}
        />
      )}

      <defs>
        <filter id="gauge-glow">
          <feGaussianBlur stdDeviation="4" result="blur" />
          <feMerge><feMergeNode in="blur" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>

      {/* Score number */}
      <text x={CX} y={CY - 4} textAnchor="middle"
        fontFamily='"Syne", sans-serif' fontWeight="800" fontSize="28"
        fill={color}>
        {score ?? '—'}
      </text>
      <text x={CX} y={CY + 16} textAnchor="middle"
        fontFamily='"IBM Plex Mono", monospace' fontSize="9"
        fill="rgba(255,255,255,0.3)" letterSpacing="0.12em">
        / 100
      </text>
    </svg>
  )
}

// ── Category badge ────────────────────────────────────────────────────────────

function CatBadge({ cat, label }) {
  const color = CAT_COLOR[cat] || '#94a3b8'
  return (
    <span style={{
      display: 'inline-flex',
      alignItems: 'center',
      gap: '5px',
      padding: '3px 10px',
      borderRadius: '20px',
      fontSize: '10px',
      fontFamily: '"IBM Plex Mono", monospace',
      color,
      background: `${color}14`,
      border: `1px solid ${color}35`,
    }}>
      <span style={{ width: 5, height: 5, borderRadius: '50%', background: color, flexShrink: 0 }} />
      {label || cat}
    </span>
  )
}

// ── Article row ───────────────────────────────────────────────────────────────

function ArticleRow({ article, index }) {
  const color   = CAT_COLOR[article.category] || '#94a3b8'
  const date    = article.published_at
    ? new Date(article.published_at).toLocaleDateString('pl-PL', { year: 'numeric', month: 'short', day: 'numeric' })
    : '—'

  const age     = article.time_multiplier
  const ageColor = age >= 0.9 ? '#f87171' : age >= 0.7 ? '#fb923c' : age >= 0.4 ? '#fcd34d' : '#6b7fa3'

  return (
    <a
      href={article.url}
      target="_blank"
      rel="noopener noreferrer"
      style={{
        display: 'block',
        padding: '12px 0',
        borderBottom: '1px solid rgba(255,255,255,0.045)',
        textDecoration: 'none',
        animation: `fade-up 0.3s ease both`,
        animationDelay: `${index * 35}ms`,
        cursor: 'pointer',
      }}
      onMouseEnter={e => e.currentTarget.style.opacity = '0.75'}
      onMouseLeave={e => e.currentTarget.style.opacity = '1'}
    >
      {/* Title */}
      <div style={{
        fontSize: '11.5px',
        color: '#c8d3e8',
        lineHeight: 1.45,
        marginBottom: '6px',
        fontFamily: '"IBM Plex Mono", monospace',
      }}>
        {article.title}
      </div>

      {/* Meta row */}
      <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
        {/* Category */}
        <span style={{
          fontSize: '9px', padding: '2px 7px', borderRadius: '4px',
          color, background: `${color}18`, border: `1px solid ${color}30`,
          fontFamily: '"IBM Plex Mono", monospace', letterSpacing: '0.05em',
        }}>
          {article.category_label}
        </span>

        {/* Risk score */}
        <span style={{ fontSize: '9px', color: '#4a5a78', fontFamily: '"IBM Plex Mono", monospace' }}>
          risk <span style={{ color: '#8899bb' }}>{article.risk_score}</span>
        </span>

        {/* Freshness dot */}
        <span style={{
          display: 'inline-flex', alignItems: 'center', gap: '4px',
          fontSize: '9px', color: '#4a5a78', fontFamily: '"IBM Plex Mono", monospace',
          marginLeft: 'auto',
        }}>
          <span style={{ width: 5, height: 5, borderRadius: '50%', background: ageColor }} />
          {date}
        </span>
      </div>
    </a>
  )
}

// ── Panel ─────────────────────────────────────────────────────────────────────

const RISK_LABEL_TEXT = {
  low:      'LOW RISK',
  moderate: 'MODERATE',
  elevated: 'ELEVATED',
  high:     'HIGH RISK',
  critical: 'CRITICAL',
}

export default function CompanyPanel({ company, loading, onClose, onRefresh }) {
  const [refreshing, setRefreshing] = useState(false)

  const handleRefresh = async () => {
    if (!company?.company) return
    setRefreshing(true)
    await onRefresh(company.company)
    setRefreshing(false)
  }

  const riskColor = RISK_COLOR[company?.risk_label] || RISK_COLOR.unknown

  return (
    <aside style={{
      width: 'var(--panel-w)',
      height: '100%',
      borderLeft: '1px solid var(--border)',
      background: 'var(--surface)',
      display: 'flex',
      flexDirection: 'column',
      flexShrink: 0,
      animation: 'panel-in 0.28s cubic-bezier(.4,0,.2,1)',
      position: 'relative',
      overflow: 'hidden',
    }}>

      {/* Ambient color splash */}
      <div style={{
        position: 'absolute', top: 0, right: 0,
        width: 220, height: 220,
        borderRadius: '50%',
        background: `radial-gradient(circle, ${riskColor}12 0%, transparent 70%)`,
        pointerEvents: 'none',
        transition: 'background 0.6s',
      }} />

      {/* ── Header ── */}
      <div style={{
        display: 'flex', alignItems: 'center', justifyContent: 'space-between',
        padding: '14px 20px',
        borderBottom: '1px solid var(--border)',
        flexShrink: 0,
      }}>
        <span style={{
          fontFamily: 'var(--font-mono)', fontSize: '9px',
          letterSpacing: '0.14em', color: 'var(--text-3)', textTransform: 'uppercase',
        }}>
          Entity profile
        </span>
        <div style={{ display: 'flex', gap: '8px' }}>
          <button
            onClick={handleRefresh}
            disabled={refreshing || loading}
            title="Re-run scraper"
            style={{
              padding: '4px 10px',
              borderRadius: 5,
              border: '1px solid var(--border-2)',
              background: 'transparent',
              color: refreshing ? 'var(--text-3)' : 'var(--text-2)',
              fontSize: '10px',
              letterSpacing: '0.06em',
              transition: 'all 0.15s',
            }}
          >
            {refreshing ? '◌ syncing…' : '↻ refresh'}
          </button>
          <button
            onClick={onClose}
            style={{
              width: 26, height: 26,
              borderRadius: 5,
              border: '1px solid var(--border)',
              background: 'transparent',
              color: 'var(--text-3)',
              fontSize: '14px',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
            }}
          >
            ×
          </button>
        </div>
      </div>

      {/* ── Loading state ── */}
      {loading && !company && (
        <div style={{
          flex: 1, display: 'flex', alignItems: 'center', justifyContent: 'center',
          flexDirection: 'column', gap: 12,
        }}>
          <div style={{
            width: 28, height: 28, borderRadius: '50%',
            border: '2px solid var(--border-2)',
            borderTopColor: 'var(--text-2)',
            animation: 'spin 0.9s linear infinite',
          }} />
          <span style={{ fontSize: '10px', color: 'var(--text-3)', letterSpacing: '0.1em' }}>
            LOADING…
          </span>
        </div>
      )}

      {/* ── Content ── */}
      {company && (
        <div style={{ flex: 1, overflowY: 'auto', padding: '20px' }}>

          {/* Score gauge + company info */}
          <div style={{ display: 'flex', alignItems: 'flex-start', gap: '16px', marginBottom: '20px' }}>
            <ScoreGauge score={company.score} riskLabel={company.risk_label} />

            <div style={{ paddingTop: '8px', flex: 1, minWidth: 0 }}>
              {/* Risk badge */}
              <div style={{
                display: 'inline-block',
                padding: '2px 9px',
                borderRadius: 4,
                fontSize: '9px',
                letterSpacing: '0.14em',
                fontFamily: 'var(--font-mono)',
                color: riskColor,
                background: `${riskColor}15`,
                border: `1px solid ${riskColor}40`,
                marginBottom: '8px',
                textTransform: 'uppercase',
              }}>
                {RISK_LABEL_TEXT[company.risk_label] || company.risk_label}
              </div>

              {/* Company name */}
              <div style={{
                fontFamily: 'var(--font-display)',
                fontWeight: 700,
                fontSize: '17px',
                lineHeight: 1.2,
                color: 'var(--text)',
                marginBottom: '8px',
                wordBreak: 'break-word',
              }}>
                {company.company}
              </div>

              {/* Meta */}
              {[
                ['sector', company.sector],
                ['ceo',    company.ceo],
              ].filter(([,v]) => v).map(([key, val]) => (
                <div key={key} style={{ display: 'flex', gap: '6px', marginBottom: '3px' }}>
                  <span style={{ fontSize: '9px', color: 'var(--text-3)', width: '42px', fontFamily: 'var(--font-mono)', letterSpacing: '0.08em' }}>
                    {key}
                  </span>
                  <span style={{ fontSize: '10px', color: 'var(--text-2)', fontFamily: 'var(--font-mono)' }}>
                    {val}
                  </span>
                </div>
              ))}
            </div>
          </div>

          {/* Stats row */}
          <div style={{
            display: 'grid', gridTemplateColumns: '1fr 1fr 1fr',
            gap: '8px', marginBottom: '20px',
          }}>
            {[
              ['risk total',   company.risk_total?.toFixed(1)],
              ['articles',     company.risk_articles_count],
              ['categories',   company.top_categories?.length || 0],
            ].map(([label, val]) => (
              <div key={label} style={{
                background: 'var(--surface-2)',
                border: '1px solid var(--border)',
                borderRadius: 6,
                padding: '10px',
                textAlign: 'center',
              }}>
                <div style={{ fontSize: '16px', fontWeight: 600, fontFamily: 'var(--font-display)', color: 'var(--text)', lineHeight: 1 }}>
                  {val}
                </div>
                <div style={{ fontSize: '8.5px', color: 'var(--text-3)', marginTop: '4px', letterSpacing: '0.1em', fontFamily: 'var(--font-mono)' }}>
                  {label.toUpperCase()}
                </div>
              </div>
            ))}
          </div>

          {/* Top categories */}
          {company.top_categories?.length > 0 && (
            <div style={{ marginBottom: '20px' }}>
              <SectionLabel>Risk categories</SectionLabel>
              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px', marginTop: '8px' }}>
                {company.top_categories.map((cat, i) => (
                  <CatBadge key={cat} cat={cat} label={company.top_categories_labels?.[i] || cat} />
                ))}
              </div>
            </div>
          )}

          {/* Articles */}
          {company.risk_articles?.length > 0 && (
            <div>
              <SectionLabel>
                Risk signals
                <span style={{ fontSize: '9px', color: 'var(--text-3)', marginLeft: '8px', fontWeight: 400 }}>
                  {company.risk_articles.length} articles
                </span>
              </SectionLabel>
              <div style={{ marginTop: '4px' }}>
                {company.risk_articles.map((a, i) => (
                  <ArticleRow key={a.id || i} article={a} index={i} />
                ))}
              </div>
            </div>
          )}

          {/* Empty state */}
          {!company.risk_articles?.length && (
            <div style={{
              textAlign: 'center', padding: '32px',
              color: 'var(--text-3)', fontSize: '11px', fontFamily: 'var(--font-mono)',
              letterSpacing: '0.08em',
            }}>
              NO RISK SIGNALS FOUND
            </div>
          )}

        </div>
      )}

    </aside>
  )
}

function SectionLabel({ children }) {
  return (
    <div style={{
      fontSize: '9px', color: 'var(--text-3)',
      letterSpacing: '0.14em', textTransform: 'uppercase',
      fontFamily: 'var(--font-mono)',
      display: 'flex', alignItems: 'center', gap: '10px',
    }}>
      <span style={{
        display: 'inline-block', width: 14, height: 1,
        background: 'var(--border-2)',
      }} />
      {children}
    </div>
  )
}
