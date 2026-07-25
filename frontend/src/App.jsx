import { useEffect, useMemo, useState } from 'react'

const API = 'http://127.0.0.1:8000'
const POLICY_RULES = [
  ['4512', 'Multiple Processing', 'A single transaction was submitted more than once for payment.'],
  ['4513', 'Credit Not Presented', 'A promised or due credit has not been applied to the card member account.'],
  ['4553', 'Not as Described or Defective', 'Goods or services materially differ from their description or are defective.'],
  ['4554', 'Goods or Services Not Received', 'The card member did not receive the purchased goods or services.'],
]

const Icon = ({ children, className = '' }) => <span className={`icon ${className}`}>{children}</span>

function OutcomeBadge({ outcome }) {
  const labels = { card_member: 'Card Member', merchant: 'Merchant', human_review: 'Human review' }
  return <span className={`badge ${outcome || 'open'}`}>{labels[outcome] || 'In progress'}</span>
}

function Metric({ icon, label, value, detail, tone }) {
  return <div className="metric-card">
    <div className={`metric-icon ${tone}`}>{icon}</div>
    <div><p>{label}</p><strong>{value}</strong><small>{detail}</small></div>
  </div>
}

function App() {
  const [cases, setCases] = useState([])
  const [selectedId, setSelectedId] = useState('')
  const [caseDetail, setCaseDetail] = useState(null)
  const [loading, setLoading] = useState(true)
  const [busy, setBusy] = useState(false)
  const [notice, setNotice] = useState('')
  const [showEvidence, setShowEvidence] = useState(false)
  const [evidenceText, setEvidenceText] = useState('')
  const [previewEvidence, setPreviewEvidence] = useState(null)
  const [showPolicy, setShowPolicy] = useState(false)

  const loadCases = async () => {
    const response = await fetch(`${API}/cases`)
    const data = await response.json()
    setCases(data)
    if (!selectedId && data[0]) setSelectedId(data[0].id)
  }

  const loadDetail = async (id) => {
    if (!id) return
    setLoading(true)
    try {
      const response = await fetch(`${API}/cases/${id}`)
      setCaseDetail(await response.json())
    } catch {
      setNotice('Could not connect to the ResolveLens API. Confirm the backend is running on port 8000.')
    } finally { setLoading(false) }
  }

  useEffect(() => {
    loadCases().catch(() => {
      setLoading(false)
      setNotice('Could not load cases from the ResolveLens API. Confirm the backend is running at http://127.0.0.1:8000.')
    })
  }, [])
  useEffect(() => { loadDetail(selectedId) }, [selectedId])

  const metrics = useMemo(() => {
    const resolved = cases.filter(c => c.status === 'resolved').length
    const review = cases.filter(c => c.status === 'human_review').length
    return { total: cases.length, resolved, review }
  }, [cases])

  const evaluate = async () => {
    if (!selectedId) return
    setBusy(true); setNotice('')
    try {
      const response = await fetch(`${API}/cases/${selectedId}/evaluate`, { method: 'POST' })
      const data = await response.json()
      setCaseDetail(data)
      await loadCases()
      setNotice('Recommendation updated from the complete evidence record.')
    } catch { setNotice('The case could not be evaluated. Please try again.') }
    finally { setBusy(false) }
  }

  const submitEvidence = async (event) => {
    event.preventDefault()
    if (!evidenceText.trim()) return
    setBusy(true); setNotice('')
    try {
      const response = await fetch(`${API}/cases/${selectedId}/evidence/extract`, {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ source: 'merchant', evidence_type: 'carrier_tracking', filename: 'merchant-evidence.txt', content: evidenceText }),
      })
      if (!response.ok) throw new Error('Upload failed')
      await loadDetail(selectedId)
      setEvidenceText(''); setShowEvidence(false)
      setNotice('Evidence added. Mistral extracted structured facts from the submitted text.')
    } catch { setNotice('Evidence could not be processed. Please try again.') }
    finally { setBusy(false) }
  }

  const decision = caseDetail?.decision
  const jumpTo = (id) => document.getElementById(id)?.scrollIntoView({ behavior: 'smooth', block: 'start' })
  const downloadEvidence = (item) => {
    const link = document.createElement('a')
    link.href = URL.createObjectURL(new Blob([item.content], { type: 'text/plain' }))
    link.download = item.filename
    link.click()
    URL.revokeObjectURL(link.href)
  }
  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">R</div><div><b>ResolveLens</b><span>Dispute intelligence</span></div></div>
      <nav>
        <button className="active" onClick={() => window.scrollTo({ top: 0, behavior: 'smooth' })}><Icon>▦</Icon>Resolution center</button>
        <button onClick={() => jumpTo('case-timeline')}><Icon>◷</Icon>Case timeline</button>
        <button onClick={() => jumpTo('evidence-library')}><Icon>⌁</Icon>Evidence library</button>
        <button onClick={() => setShowPolicy(true)}><Icon>◌</Icon>Policy rules</button>
      </nav>
      <div className="sidebar-footer"><div className="secure-dot"/><span>Secure demo environment</span></div>
    </aside>

    <main className="main-content">
      <header className="topbar">
        <div><p className="eyebrow">DISPUTE OPERATIONS</p><h1>Resolution center</h1></div>
        <div className="profile"><span className="live"><i/>Live API</span><div className="avatar">MP</div><span>Maya Patel</span></div>
      </header>

      <section className="metrics">
        <Metric icon="▣" label="Active cases" value={metrics.total} detail="Synthetic portfolio" tone="blue" />
        <Metric icon="✓" label="Resolved" value={metrics.resolved} detail="Policy-backed outcomes" tone="green" />
        <Metric icon="◉" label="Human review" value={metrics.review} detail="Conflicting evidence" tone="amber" />
        <Metric icon="⚡" label="Resolution target" value="Minutes" detail="vs. weeks manually" tone="purple" />
      </section>

      {notice && <div className="notice"><span>✦</span>{notice}<button onClick={() => setNotice('')}>×</button></div>}

      <section className="workspace">
        <div className="case-list panel">
          <div className="panel-heading"><div><p className="eyebrow">CASE QUEUE</p><h2>Open disputes</h2></div><span className="count">{cases.length}</span></div>
          <div className="case-items">
            {cases.map(item => <button key={item.id} onClick={() => setSelectedId(item.id)} className={`case-row ${item.id === selectedId ? 'selected' : ''}`}>
              <div className="case-row-top"><span className="case-id">{item.id}</span><span>${item.amount.toFixed(2)}</span></div>
              <strong>{item.title}</strong><p>{item.merchant_name} · Code {item.reason_code}</p>
              <OutcomeBadge outcome={item.status === 'resolved' ? caseDetail?.id === item.id ? decision?.outcome : null : item.status === 'human_review' ? 'human_review' : null} />
            </button>)}
          </div>
        </div>

        <div className="case-detail">
          {loading || !caseDetail ? <div className="panel loading">Loading case record…</div> : <>
            <section className="case-hero panel">
              <div className="hero-copy"><div className="hero-meta"><span>{caseDetail.id}</span><span>•</span><span>Reason code {caseDetail.reason_code}</span></div><h2>{caseDetail.title}</h2><p>{caseDetail.description}</p><div className="party-row"><span><b>Card Member</b>{caseDetail.card_member_name}</span><span><b>Merchant</b>{caseDetail.merchant_name}</span><span><b>Disputed amount</b>${caseDetail.amount.toFixed(2)}</span></div></div>
              <button className="primary" onClick={evaluate} disabled={busy}>{busy ? 'Evaluating…' : 'Evaluate case'} <span>→</span></button>
            </section>

            <section className="detail-grid">
              <div className="panel decision-card">
                <div className="panel-heading"><div><p className="eyebrow">TRANSPARENT RECOMMENDATION</p><h2>{decision ? 'Evidence-based outcome' : 'Ready for evaluation'}</h2></div>{decision && <OutcomeBadge outcome={decision.outcome} />}</div>
                {decision ? <>
                  <div className={`outcome-band ${decision.outcome}`}><span className="outcome-symbol">{decision.outcome === 'card_member' ? '↗' : decision.outcome === 'merchant' ? '✓' : '!'}</span><div><strong>{decision.summary}</strong><p>{decision.confidence}% confidence · Rule {decision.reason_code}</p></div></div>
                  <div className="reasoning"><h3>Why this recommendation</h3>{decision.rationale.map((line, index) => <div className="reason" key={index}><span>✓</span><p>{line}</p></div>)}</div>
                  {(decision.missing_evidence.length > 0 || decision.contradictions.length > 0) && <div className="review-box"><b>{decision.requires_human_review ? 'Human review required' : 'Evidence still welcome'}</b>{[...decision.contradictions, ...decision.missing_evidence].map((item, i) => <p key={i}>• {item}</p>)}</div>}
                </> : <div className="empty-decision"><div>⌁</div><p>Review the evidence record, then run the policy evaluation to create a recommendation.</p></div>}
              </div>

              <div className="right-column">
                <section id="evidence-library" className="panel evidence-card"><div className="panel-heading"><div><p className="eyebrow">EVIDENCE RECORD</p><h2>{caseDetail.evidence.length} items collected</h2></div><button className="text-button" onClick={() => setShowEvidence(!showEvidence)}>+ Add evidence</button></div>
                  {showEvidence && <form className="evidence-form" onSubmit={submitEvidence}><textarea value={evidenceText} onChange={e => setEvidenceText(e.target.value)} placeholder="Paste carrier tracking, a refund confirmation, or merchant response…" /><button className="primary small" disabled={busy}>{busy ? 'Processing…' : 'Extract with Mistral'}</button></form>}
                  <div className="evidence-list">{caseDetail.evidence.map(item => <button className="evidence-item" onClick={() => setPreviewEvidence(item)} key={item.id} title={`Open ${item.filename}`}><div className="file-icon">{item.evidence_type === 'carrier_tracking' ? '⌁' : '▤'}</div><div><div className="evidence-title"><strong>{item.filename}</strong><span>{item.source.replace('_', ' ')}</span></div><p>{item.facts.summary || Object.entries(item.facts).filter(([key]) => !['extraction_source', 'summary'].includes(key)).slice(0, 3).map(([k, v]) => `${k.replaceAll('_', ' ')}: ${v}`).join(' · ') || 'Awaiting extraction'}</p></div><span className="open-file">Open ›</span></button>)}</div>
                </section>
                <section id="case-timeline" className="panel timeline-card"><div className="panel-heading"><div><p className="eyebrow">AUDIT TRAIL</p><h2>Case timeline</h2></div></div><div className="timeline">{caseDetail.timeline.slice().reverse().map((event, i) => <div className="timeline-item" key={`${event.created_at}-${i}`}><span className="timeline-dot"/><div><strong>{event.event_type.replaceAll('_', ' ')}</strong><p>{event.message}</p></div></div>)}</div></section>
              </div>
            </section>
          </>}
        </div>
      </section>
    </main>
    {previewEvidence && <div className="modal-backdrop" onClick={() => setPreviewEvidence(null)}><section className="file-modal" onClick={event => event.stopPropagation()}><div className="modal-heading"><div><p className="eyebrow">EVIDENCE PREVIEW</p><h2>{previewEvidence.filename}</h2><span>{previewEvidence.source.replace('_', ' ')} · {previewEvidence.evidence_type.replace('_', ' ')}</span></div><button onClick={() => setPreviewEvidence(null)}>×</button></div><pre>{previewEvidence.content}</pre><div className="modal-actions"><button className="secondary" onClick={() => setPreviewEvidence(null)}>Close</button><button className="primary" onClick={() => downloadEvidence(previewEvidence)}>Download file</button></div></section></div>}
    {showPolicy && <div className="modal-backdrop" onClick={() => setShowPolicy(false)}><section className="file-modal policy-modal" onClick={event => event.stopPropagation()}><div className="modal-heading"><div><p className="eyebrow">SUPPORTED POLICY RULES</p><h2>Reason-code library</h2><span>Rules govern the final recommendation; AI extracts and explains evidence.</span></div><button onClick={() => setShowPolicy(false)}>×</button></div><div className="policy-list">{POLICY_RULES.map(([code, title, description]) => <article key={code}><span>{code}</span><div><strong>{title}</strong><p>{description}</p></div></article>)}</div><div className="modal-actions"><button className="primary" onClick={() => setShowPolicy(false)}>Done</button></div></section></div>}
  </div>
}

export default App
