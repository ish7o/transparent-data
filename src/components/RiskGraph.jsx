import { useEffect, useRef, useCallback } from 'react'
import * as d3 from 'd3'

// ── Design tokens ────────────────────────────────────────────────────────────

export const RISK_COLOR = {
  low:      '#6ee7b7',
  moderate: '#fcd34d',
  elevated: '#fb923c',
  high:     '#f87171',
  critical: '#ef4444',
  unknown:  '#4a5a78',
}

export const CAT_COLOR = {
  russia:              '#c4b5fd',
  money_laundering:    '#f9a8d4',
  corruption:          '#fb923c',
  tax_evasion:         '#6ee7b7',
  china_ties:          '#fca5a5',
  investigation:       '#7dd3fc',
  conflict_of_interest:'#a5b4fc',
  scandal:             '#94a3b8',
}

const CAT_LABEL = {
  russia:              'Russia',
  money_laundering:    'Money laund.',
  corruption:          'Corruption',
  tax_evasion:         'Tax evasion',
  china_ties:          'China ties',
  investigation:       'Investigation',
  conflict_of_interest:'Conflict',
  scandal:             'Scandal',
}

// ── Graph data builder ────────────────────────────────────────────────────────

function buildGraph(companies) {
  const nodeMap = new Map()
  const links   = []

  companies.forEach(c => {
    nodeMap.set(c.company, {
      id:            c.company,
      type:          'company',
      riskLabel:     c.risk_label || 'unknown',
      score:         c.score,
      articleCount:  c.risk_articles_count || 0,
      sector:        c.sector,
      ceo:           c.ceo,
      topCategories: c.top_categories || [],
    })
  })

  companies.forEach(c => {
    ;(c.top_categories || []).forEach((cat, idx) => {
      if (!nodeMap.has(cat)) {
        nodeMap.set(cat, {
          id:    cat,
          type:  'category',
          label: CAT_LABEL[cat] || cat,
        })
      }
      links.push({
        source: c.company,
        target: cat,
        strength: 1 - idx * 0.15, // primary category = stronger link
      })
    })
  })

  return { nodes: [...nodeMap.values()], links }
}

function nodeRadius(d) {
  if (d.type === 'category') return 11
  return Math.max(22, Math.min(46, 22 + (d.articleCount || 0) * 1.4))
}

// ── Component ─────────────────────────────────────────────────────────────────

export default function RiskGraph({ companies, selected, onSelect }) {
  const wrapRef    = useRef(null)
  const svgNodeRef = useRef(null)
  const simRef     = useRef(null)

  // ── Build / rebuild graph when company list changes ───────────────────────
  useEffect(() => {
    if (!wrapRef.current || !companies.length) return

    const wrap   = wrapRef.current
    const W      = wrap.clientWidth
    const H      = wrap.clientHeight

    // Clear previous render
    d3.select(wrap).selectAll('svg').remove()
    if (simRef.current) simRef.current.stop()

    const svg = d3.select(wrap)
      .append('svg')
      .attr('width',  W)
      .attr('height', H)

    svgNodeRef.current = svg.node()

    // ── Defs ──────────────────────────────────────────────────────────────
    const defs = svg.append('defs')

    // Grid pattern
    const pattern = defs.append('pattern')
      .attr('id', 'grid').attr('width', 40).attr('height', 40)
      .attr('patternUnits', 'userSpaceOnUse')
    pattern.append('path')
      .attr('d', 'M 40 0 L 0 0 0 40')
      .attr('fill', 'none').attr('stroke', 'rgba(255,255,255,0.025)').attr('stroke-width', 0.5)

    svg.append('rect').attr('width', W).attr('height', H).attr('fill', 'url(#grid)')

    // Glow filters – one per risk level + per category
    const makeGlow = (id, color, blur = 5) => {
      const f = defs.append('filter').attr('id', id)
        .attr('x', '-50%').attr('y', '-50%').attr('width', '200%').attr('height', '200%')
      f.append('feColorMatrix')
        .attr('type', 'matrix')
        .attr('values', `0 0 0 0 ${hexR(color)}  0 0 0 0 ${hexG(color)}  0 0 0 0 ${hexB(color)}  0 0 0 1 0`)
        .attr('result', 'colored')
      f.append('feGaussianBlur').attr('in', 'colored').attr('stdDeviation', blur).attr('result', 'blur')
      const m = f.append('feMerge')
      m.append('feMergeNode').attr('in', 'blur')
      m.append('feMergeNode').attr('in', 'SourceGraphic')
    }

    Object.entries(RISK_COLOR).forEach(([k, v]) => makeGlow(`glow-risk-${k}`, v, 6))
    Object.entries(CAT_COLOR).forEach(([k, v])  => makeGlow(`glow-cat-${k}`,  v, 4))

    // ── Force simulation ──────────────────────────────────────────────────
    const { nodes, links } = buildGraph(companies)

    const sim = d3.forceSimulation(nodes)
      .force('link',      d3.forceLink(links).id(d => d.id)
                            .distance(d => 110 + (1 - d.strength) * 60)
                            .strength(d => 0.4 + d.strength * 0.3))
      .force('charge',    d3.forceManyBody().strength(d => d.type === 'company' ? -520 : -180))
      .force('center',    d3.forceCenter(W / 2, H / 2))
      .force('collide',   d3.forceCollide().radius(d => nodeRadius(d) + 18))
      .alphaDecay(0.02)

    simRef.current = sim

    // ── Zoom / pan ────────────────────────────────────────────────────────
    const zoom = d3.zoom()
      .scaleExtent([0.15, 6])
      .on('zoom', e => g.attr('transform', e.transform))

    svg.call(zoom)
    svg.on('click', () => onSelect(null)) // deselect on canvas click

    const g = svg.append('g')

    // ── Edges ─────────────────────────────────────────────────────────────
    const edgeG = g.append('g').attr('class', 'edges')
    const edge  = edgeG.selectAll('line').data(links).join('line')
      .attr('class', 'edge')
      .attr('stroke', d => {
        const tgt = typeof d.target === 'object' ? d.target.id : d.target
        return CAT_COLOR[tgt] || '#ffffff'
      })
      .attr('stroke-opacity', d => 0.12 + d.strength * 0.12)
      .attr('stroke-width',   d => 0.8 + d.strength * 0.8)

    // ── Nodes ─────────────────────────────────────────────────────────────
    const nodeG = g.append('g').attr('class', 'nodes')
    const node  = nodeG.selectAll('g').data(nodes).join('g')
      .attr('class', d => `node node-${d.type}`)
      .attr('cursor', d => d.type === 'company' ? 'pointer' : 'default')
      .on('click', (e, d) => {
        e.stopPropagation()
        if (d.type === 'company') onSelect(d.id)
      })
      .call(
        d3.drag()
          .on('start', (e, d) => { if (!e.active) sim.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y })
          .on('drag',  (e, d) => { d.fx = e.x; d.fy = e.y })
          .on('end',   (e, d) => { if (!e.active) sim.alphaTarget(0); d.fx = null; d.fy = null })
      )

    // Outer pulse rings (elevated / high / critical company nodes only)
    node.filter(d => d.type === 'company' && ['elevated','high','critical'].includes(d.riskLabel))
      .each(function(d) {
        const r = nodeRadius(d)
        d3.select(this).append('circle')
          .attr('class', 'pulse-ring')
          .attr('r', r + 6)
          .attr('fill', 'none')
          .attr('stroke', RISK_COLOR[d.riskLabel])
          .attr('stroke-width', 1.2)
          .attr('opacity', 0.35)
          .style('--base-r', `${r + 6}px`)

        if (d.riskLabel === 'critical') {
          d3.select(this).append('circle')
            .attr('class', 'pulse-ring pulse-ring-slow')
            .attr('r', r + 14)
            .attr('fill', 'none')
            .attr('stroke', RISK_COLOR[d.riskLabel])
            .attr('stroke-width', 0.6)
            .attr('opacity', 0.2)
            .style('--base-r', `${r + 14}px`)
        }
      })

    // Main circle
    node.append('circle')
      .attr('class', 'node-circle')
      .attr('r', nodeRadius)
      .attr('fill', d => {
        const c = d.type === 'company' ? RISK_COLOR[d.riskLabel] : CAT_COLOR[d.id]
        return `${c || '#4a5a78'}18`
      })
      .attr('stroke', d => d.type === 'company'
        ? (RISK_COLOR[d.riskLabel] || RISK_COLOR.unknown)
        : (CAT_COLOR[d.id] || '#4a5a78'))
      .attr('stroke-width', 1.5)
      .attr('filter', d => d.type === 'company'
        ? `url(#glow-risk-${d.riskLabel})`
        : `url(#glow-cat-${d.id})`)

    // Score text inside company nodes
    node.filter(d => d.type === 'company').append('text')
      .attr('class', 'score-text')
      .text(d => d.score ?? '?')
      .attr('text-anchor', 'middle')
      .attr('dominant-baseline', 'central')
      .attr('fill', d => RISK_COLOR[d.riskLabel] || RISK_COLOR.unknown)
      .attr('font-size', d => Math.max(10, nodeRadius(d) * 0.52))
      .attr('font-family', '"IBM Plex Mono", monospace')
      .attr('font-weight', '600')
      .attr('pointer-events', 'none')

    // Symbol inside category nodes
    node.filter(d => d.type === 'category').append('text')
      .text(d => CAT_ICON[d.id] || '·')
      .attr('text-anchor', 'middle')
      .attr('dominant-baseline', 'central')
      .attr('fill', d => CAT_COLOR[d.id] || '#94a3b8')
      .attr('font-size', 10)
      .attr('pointer-events', 'none')

    // Company name label (below)
    node.filter(d => d.type === 'company').append('text')
      .text(d => d.id.length > 22 ? d.id.slice(0, 20) + '…' : d.id)
      .attr('text-anchor', 'middle')
      .attr('y', d => nodeRadius(d) + 15)
      .attr('fill', '#6b7fa3')
      .attr('font-size', 10)
      .attr('font-family', '"IBM Plex Mono", monospace')
      .attr('pointer-events', 'none')

    // Category label (below)
    node.filter(d => d.type === 'category').append('text')
      .text(d => d.label)
      .attr('text-anchor', 'middle')
      .attr('y', d => nodeRadius(d) + 13)
      .attr('fill', d => `${CAT_COLOR[d.id]}70` || '#4a5a78')
      .attr('font-size', 8.5)
      .attr('font-family', '"IBM Plex Mono", monospace')
      .attr('pointer-events', 'none')

    // ── Tick ─────────────────────────────────────────────────────────────
    sim.on('tick', () => {
      edge
        .attr('x1', d => d.source.x).attr('y1', d => d.source.y)
        .attr('x2', d => d.target.x).attr('y2', d => d.target.y)

      node.attr('transform', d => `translate(${d.x},${d.y})`)
    })

    return () => { sim.stop() }
  }, [companies]) // eslint-disable-line react-hooks/exhaustive-deps

  // ── Highlight selected node without restarting simulation ─────────────
  useEffect(() => {
    if (!svgNodeRef.current) return
    const svg = d3.select(svgNodeRef.current)

    svg.selectAll('.node-circle')
      .attr('stroke-width', 1.5)
      .attr('stroke-opacity', 1)

    svg.selectAll('.node')
      .attr('opacity', 1)

    if (selected) {
      // Dim everything, highlight selected + its neighbours
      const connectedIds = new Set([selected])
      svg.selectAll('.edge').each(function(d) {
        const src = typeof d.source === 'object' ? d.source.id : d.source
        const tgt = typeof d.target === 'object' ? d.target.id : d.target
        if (src === selected) connectedIds.add(tgt)
        if (tgt === selected) connectedIds.add(src)
      })

      svg.selectAll('.node')
        .attr('opacity', d => connectedIds.has(d.id) ? 1 : 0.22)

      svg.selectAll('.node-circle')
        .filter(d => d.id === selected)
        .attr('stroke-width', 3)
    }
  }, [selected])

  return (
    <div
      ref={wrapRef}
      style={{ width: '100%', height: '100%', position: 'relative' }}
    />
  )
}

// ── Helpers ──────────────────────────────────────────────────────────────────

const CAT_ICON = {
  russia:              '⚡',
  money_laundering:    '₿',
  corruption:          '◈',
  tax_evasion:         '△',
  china_ties:          '◉',
  investigation:       '⊕',
  conflict_of_interest:'⋈',
  scandal:             '◎',
}

function hexR(hex) { return parseInt(hex.slice(1, 3), 16) / 255 }
function hexG(hex) { return parseInt(hex.slice(3, 5), 16) / 255 }
function hexB(hex) { return parseInt(hex.slice(5, 7), 16) / 255 }
