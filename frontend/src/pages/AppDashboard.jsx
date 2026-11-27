import { useState, useEffect, useRef } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Dna, FlaskConical, BarChart3, Cpu, Clock, ChevronDown, ChevronUp,
  AlertTriangle, ExternalLink, Loader2, Check, X, ArrowLeft, Search,
  Layers, Database, Copy, CheckCheck
} from 'lucide-react';
import { useVariantAnalysis } from '../hooks/useVariantAnalysis';
import { fetchExamples, healthCheck } from '../api/genomeguide';
import ResultsReport from '../components/ResultsReport';
import BatchVcfTriage from '../components/BatchVcfTriage';
import MetricsDashboard from '../components/MetricsDashboard';
import { PulseBeacon, SpotlightCard } from '../components/MotionPrimitives';

const NAV = [
  { id: 'analyzer', icon: FlaskConical, label: 'Variant Analyzer' },
  { id: 'triage',   icon: Layers,       label: 'Batch VCF Triage' },
  { id: 'traces',   icon: Cpu,          label: 'Pipeline Traces' },
  { id: 'eval',     icon: BarChart3,    label: 'Eval Metrics' },
];

function TracesTab({ result }) {
  const [expandedStep, setExpandedStep] = useState(0);
  const [copiedIdx, setCopiedIdx] = useState(null);
  const traces = result?.traces || [];
  const totalDuration = traces.reduce((acc, t) => acc + (t.duration_ms || 0), 0) || 1;

  const handleCopy = (e, idx, obj) => {
    e.stopPropagation();
    navigator.clipboard?.writeText(JSON.stringify(obj, null, 2));
    setCopiedIdx(idx);
    setTimeout(() => setCopiedIdx(null), 1500);
  };

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      {/* LangSmith Observatory Strip */}
      <div style={{
        background: 'var(--ink-950)',
        color: '#FFFFFF',
        borderRadius: 'var(--r-md)',
        padding: '1.35rem 1.6rem',
        border: '1px solid rgba(255,255,255,0.08)',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '1rem',
      }}>
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: 4 }}>
            <PulseBeacon color="#2DD4BF" />
            <span style={{ fontWeight: 700, fontSize: '1rem' }}>LangSmith V2 &amp; State Machine Telemetry</span>
            <span className="gg-pill gg-pill-dark mono" style={{ fontSize: '0.68rem', color: '#5EEAD4' }}>Active</span>
          </div>
          <div className="mono" style={{ fontSize: '0.75rem', color: '#94A3B8', display: 'flex', flexWrap: 'wrap', gap: '1.25rem', marginTop: 6 }}>
            <span>Project: <strong style={{ color: '#F8FAFC' }}>GenomeGuide</strong></span>
            <span>Endpoint: <strong style={{ color: '#F8FAFC' }}>api.smith.langchain.com</strong></span>
          </div>
        </div>

        <a
          href="https://smith.langchain.com"
          target="_blank"
          rel="noopener noreferrer"
          className="gg-btn gg-btn-outline"
          style={{ background: '#111827', color: '#F8FAFC', borderColor: 'rgba(255,255,255,0.16)', fontSize: '0.8rem' }}
        >
          Open LangSmith <ExternalLink size={13} />
        </a>
      </div>

      {traces.length > 0 ? (
        <>
          {/* Proportional Latency Waterfall */}
          <SpotlightCard style={{ padding: '1.35rem 1.5rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1rem' }}>
              <div>
                <h4 style={{ fontSize: '0.92rem' }}>Agent Latency Waterfall</h4>
                <div className="mono-num" style={{ fontSize: '0.74rem', color: 'var(--ink-500)', marginTop: 2 }}>
                  {traces.length} execution nodes · Total stage sum: {totalDuration} ms
                </div>
              </div>
              <span className="gg-pill gg-pill-accent mono">
                {result?.parsed?.gene} {result?.parsed?.hgvs_c}
              </span>
            </div>

            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              {traces.map((t, i) => {
                const pct = Math.max(4, ((t.duration_ms || 0) / totalDuration) * 100);
                return (
                  <div key={i} style={{ display: 'grid', gridTemplateColumns: '150px 1fr 72px', alignItems: 'center', gap: '0.75rem', fontSize: '0.77rem' }}>
                    <span style={{ fontWeight: 600, color: 'var(--ink-800)' }}>{t.agent}</span>
                    <div style={{ height: 9, background: 'var(--bg-subtle)', borderRadius: 999, overflow: 'hidden', border: '1px solid var(--border)' }}>
                      <motion.div
                        initial={{ width: 0 }}
                        animate={{ width: `${pct}%` }}
                        transition={{ duration: 0.6, delay: i * 0.05 }}
                        style={{
                          height: '100%',
                          borderRadius: 999,
                          background: t.type?.includes('Deterministic') ? '#0D9488' : t.type?.includes('API') ? '#2563EB' : '#334155',
                        }}
                      />
                    </div>
                    <span className="mono-num" style={{ textAlign: 'right', color: 'var(--ink-600)' }}>{t.duration_ms} ms</span>
                  </div>
                );
              })}
            </div>
          </SpotlightCard>

          {/* Expandable Step Inspector */}
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.7rem' }}>
            {traces.map((trace, idx) => {
              const isOpen = expandedStep === idx;
              return (
                <div key={idx} className="gg-card" style={{ overflow: 'hidden' }}>
                  <div
                    onClick={() => setExpandedStep(isOpen ? null : idx)}
                    style={{
                      display: 'flex',
                      justifyContent: 'space-between',
                      alignItems: 'center',
                      padding: '0.9rem 1.2rem',
                      cursor: 'pointer',
                      background: isOpen ? 'var(--bg-subtle)' : 'var(--bg-surface)',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', flexWrap: 'wrap' }}>
                      <span className="mono-num" style={{ fontSize: '0.72rem', color: 'var(--ink-400)', fontWeight: 700 }}>
                        0{idx + 1}
                      </span>
                      <span style={{ fontWeight: 700, fontSize: '0.88rem', color: 'var(--ink-900)' }}>{trace.agent}</span>
                      <span className="gg-pill gg-pill-neutral">{trace.step}</span>
                    </div>

                    <div style={{ display: 'flex', alignItems: 'center', gap: '0.65rem' }}>
                      <span className="gg-pill gg-pill-neutral mono-num">
                        <Clock size={11} /> {trace.duration_ms} ms
                      </span>
                      {isOpen ? <ChevronUp size={16} color="var(--ink-500)" /> : <ChevronDown size={16} color="var(--ink-500)" />}
                    </div>
                  </div>

                  <AnimatePresence>
                    {isOpen && (
                      <motion.div
                        initial={{ opacity: 0, height: 0 }}
                        animate={{ opacity: 1, height: 'auto' }}
                        exit={{ opacity: 0, height: 0 }}
                        transition={{ duration: 0.2 }}
                        style={{ overflow: 'hidden', borderTop: '1px solid var(--border)' }}
                      >
                        <div style={{ padding: '1rem 1.2rem', display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1rem', background: 'var(--bg-canvas)' }}>
                          {[
                            { label: 'Input Context', val: trace.inputs },
                            { label: 'Output State Emitted', val: trace.outputs },
                          ].map((box, bi) => (
                            <div key={bi}>
                              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 6 }}>
                                <span className="mono" style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--ink-500)' }}>
                                  {box.label}
                                </span>
                                {bi === 1 && (
                                  <button
                                    type="button"
                                    className="gg-chip"
                                    style={{ padding: '0.15rem 0.5rem', fontSize: '0.66rem' }}
                                    onClick={(e) => handleCopy(e, idx, trace.outputs)}
                                  >
                                    {copiedIdx === idx ? <><CheckCheck size={11} /> Copied</> : <><Copy size={11} /> Copy JSON</>}
                                  </button>
                                )}
                              </div>
                              <pre className="mono" style={{
                                background: 'var(--ink-950)',
                                color: '#E2E8F0',
                                padding: '0.85rem',
                                borderRadius: 'var(--r-sm)',
                                fontSize: '0.73rem',
                                lineHeight: 1.55,
                                maxHeight: 220,
                                overflow: 'auto',
                              }}>
                                {JSON.stringify(box.val, null, 2)}
                              </pre>
                            </div>
                          ))}
                        </div>
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>
              );
            })}
          </div>
        </>
      ) : (
        <div className="gg-card" style={{ padding: '3.5rem 2rem', textAlign: 'center' }}>
          <Cpu size={32} color="var(--ink-400)" style={{ margin: '0 auto 0.75rem' }} />
          <h4>No Execution Traces Yet</h4>
          <p style={{ fontSize: '0.88rem', color: 'var(--ink-500)', maxWidth: 380, margin: '0.4rem auto 0' }}>
            Run an analysis in the <strong>Variant Analyzer</strong> tab to stream per-agent latencies and JSON state transitions here.
          </p>
        </div>
      )}
    </div>
  );
}

export default function AppDashboard() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [activeTab, setActiveTab] = useState('analyzer');
  const [apiOnline, setApiOnline] = useState(null);
  const [input, setInput] = useState('');
  const [examples, setExamples] = useState([]);
  const autoLaunchedRef = useRef(false);

  const { status, result, error, analyze, reset, getStepStatus, PIPELINE_STEPS } = useVariantAnalysis();

  useEffect(() => {
    fetchExamples().then(setExamples);
    healthCheck()
      .then((d) => setApiOnline(d.status === 'ok'))
      .catch(() => setApiOnline(false));
  }, []);

  // Support deep-link ?variant=... from Landing Page quick-launch chips
  useEffect(() => {
    const q = searchParams.get('variant');
    if (q && !autoLaunchedRef.current) {
      autoLaunchedRef.current = true;
      setInput(q);
      setActiveTab('analyzer');
      analyze(q);
      setSearchParams({}, { replace: true });
    }
  }, [searchParams, analyze, setSearchParams]);

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!input.trim()) return;
    analyze(input.trim());
  };

  const handleExample = (v) => {
    setInput(v);
    analyze(v);
  };

  const topbarMeta = {
    analyzer: { title: 'Variant Analyzer', sub: 'HGVS → ClinVar + gnomAD 7-Pop + Ensembl VEP + MyVariant + ClinGen Bayesian ACMG' },
    triage:   { title: 'Batch VCF / HGVS Triage', sub: 'Prioritize up to 25 variants from Pathogenic → Hot VUS → Benign' },
    traces:   { title: 'Pipeline Traces', sub: 'LangSmith v2 observability & per-agent execution latency waterfall' },
    eval:     { title: 'Empirical Benchmarks', sub: '300-variant 4-bucket stress test · Calibration ECE · Directional safety' },
  };

  return (
    <div className="ws-shell">
      {/* Left Architectural Sidebar */}
      <aside className="ws-sidebar">
        <div
          onClick={() => navigate('/')}
          style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', padding: '0.25rem 0.5rem', cursor: 'pointer' }}
        >
          <div className="gg-brand-mark">
            <Dna size={18} strokeWidth={2.2} />
          </div>
          <div>
            <div style={{ fontWeight: 800, fontSize: '0.98rem', color: 'var(--ink-900)', letterSpacing: '-0.02em' }}>
              GenomeGuide
            </div>
            <div className="mono" style={{ fontSize: '0.66rem', color: 'var(--ink-400)' }}>
              V2.0 WORKSTATION
            </div>
          </div>
        </div>

        <div className="ws-nav-group">
          <div className="ws-section-label">Workspace</div>
          {NAV.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className={`ws-nav-btn ${isActive ? 'active' : ''}`}
              >
                {isActive && (
                  <motion.div
                    layoutId="ws-active-pill"
                    className="ws-nav-pill"
                    transition={{ type: 'spring', stiffness: 420, damping: 34 }}
                  />
                )}
                <Icon size={16} />
                <span>{item.label}</span>
              </button>
            );
          })}

          <div className="ws-section-label" style={{ marginTop: '1.25rem' }}>Live Sources</div>
          {[
            { label: 'NCBI ClinVar', href: 'https://www.ncbi.nlm.nih.gov/clinvar/' },
            { label: 'gnomAD v4', href: 'https://gnomad.broadinstitute.org' },
            { label: 'Ensembl VEP', href: 'https://rest.ensembl.org' },
            { label: 'UniProtKB', href: 'https://www.uniprot.org' },
          ].map((link) => (
            <a
              key={link.label}
              href={link.href}
              target="_blank"
              rel="noopener noreferrer"
              className="ws-nav-btn"
              style={{ fontSize: '0.8rem' }}
            >
              <Database size={14} />
              <span style={{ flex: 1 }}>{link.label}</span>
              <ExternalLink size={11} style={{ opacity: 0.45 }} />
            </a>
          ))}
        </div>

        <div style={{ marginTop: 'auto', paddingTop: '1rem', borderTop: '1px solid var(--border)', display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', padding: '0 0.5rem', fontSize: '0.78rem', color: 'var(--ink-600)' }}>
            <PulseBeacon color={apiOnline ? '#059669' : (apiOnline === false ? '#DC2626' : '#94A3B8')} />
            <span>API {apiOnline === null ? 'checking...' : apiOnline ? 'connected' : 'offline'}</span>
          </div>
          <button
            type="button"
            onClick={() => navigate('/')}
            className="gg-btn gg-btn-outline"
            style={{ width: '100%', justifyContent: 'flex-start', padding: '0.5rem 0.75rem', fontSize: '0.8rem' }}
          >
            <ArrowLeft size={14} /> Back to Overview
          </button>
        </div>
      </aside>

      {/* Main Column */}
      <div className="ws-main">
        {/* Topbar */}
        <header className="ws-topbar">
          <div>
            <div style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--ink-900)' }}>
              {topbarMeta[activeTab].title}
            </div>
            <div style={{ fontSize: '0.75rem', color: 'var(--ink-500)' }}>
              {topbarMeta[activeTab].sub}
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
            {activeTab === 'analyzer' && status !== 'idle' && (
              <button
                type="button"
                className="gg-btn gg-btn-outline"
                style={{ padding: '0.4rem 0.8rem', fontSize: '0.78rem' }}
                onClick={() => { reset(); setInput(''); }}
              >
                <X size={13} /> Clear
              </button>
            )}
            <span className="gg-pill gg-pill-accent mono">ClinGen Bayesian V2</span>
          </div>
        </header>

        {/* Mobile Tab Strip */}
        <div className="ws-mobile-tabs">
          {NAV.map((item) => {
            const Icon = item.icon;
            const active = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => setActiveTab(item.id)}
                className="gg-chip"
                style={{
                  background: active ? 'var(--ink-900)' : 'var(--bg-subtle)',
                  color: active ? '#FFFFFF' : 'var(--ink-700)',
                  borderColor: active ? 'var(--ink-900)' : 'var(--border)',
                }}
              >
                <Icon size={13} /> {item.label}
              </button>
            );
          })}
        </div>

        {/* Tab Body */}
        <main className="ws-content">
          <AnimatePresence mode="wait">
            {activeTab === 'analyzer' && (
              <motion.div
                key="analyzer"
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                transition={{ duration: 0.25 }}
                style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}
              >
                {/* Command Search Box */}
                <div className="gg-command-box">
                  <form onSubmit={handleSubmit} className="gg-input-row">
                    <div className="gg-input-wrap">
                      <Search size={16} color="var(--ink-400)" style={{ position: 'absolute', left: 14, pointerEvents: 'none' }} />
                      <input
                        id="variant-inp"
                        className="gg-input"
                        type="text"
                        placeholder="Enter HGVS variant, e.g. BRCA1 c.68_69delAG or NM_007294.4(BRCA1):c.5152+6del"
                        value={input}
                        onChange={(e) => setInput(e.target.value)}
                        disabled={status === 'loading'}
                        autoComplete="off"
                        spellCheck={false}
                      />
                    </div>
                    <button
                      id="analyze-btn"
                      type="submit"
                      className="gg-btn gg-btn-accent"
                      disabled={status === 'loading' || !input.trim()}
                      style={{ height: 46, padding: '0 1.45rem' }}
                    >
                      {status === 'loading'
                        ? <><Loader2 size={15} className="spinning" /> Analyzing...</>
                        : <><FlaskConical size={15} /> Analyze Variant</>
                      }
                    </button>
                  </form>

                  {/* Quick Example Chips */}
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', flexWrap: 'wrap', marginTop: '0.9rem' }}>
                    <span className="mono" style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--ink-400)', marginRight: 4 }}>
                      Examples:
                    </span>
                    {examples.map((ex) => (
                      <button
                        key={ex.variant}
                        id={`chip-${ex.gene}`}
                        type="button"
                        className="gg-chip"
                        onClick={() => handleExample(ex.variant)}
                        title={ex.description}
                      >
                        {ex.label}
                      </button>
                    ))}
                  </div>

                  {/* Error Banner */}
                  <AnimatePresence>
                    {status === 'error' && error && (
                      <motion.div
                        initial={{ opacity: 0, height: 0, marginTop: 0 }}
                        animate={{ opacity: 1, height: 'auto', marginTop: 12 }}
                        exit={{ opacity: 0, height: 0, marginTop: 0 }}
                        style={{
                          padding: '0.8rem 1rem',
                          background: 'var(--path-bg)',
                          border: '1px solid var(--path-border)',
                          borderRadius: 'var(--r-sm)',
                          fontSize: '0.82rem',
                          color: 'var(--path-ink)',
                          display: 'flex',
                          gap: '0.55rem',
                          alignItems: 'center',
                        }}
                      >
                        <AlertTriangle size={15} style={{ flexShrink: 0 }} /> {error}
                      </motion.div>
                    )}
                  </AnimatePresence>
                </div>

                {/* Inline Real-Time Streaming Telemetry Stepper */}
                <AnimatePresence>
                  {status === 'loading' && (
                    <motion.div
                      key="live-stepper"
                      initial={{ opacity: 0, y: 8 }}
                      animate={{ opacity: 1, y: 0 }}
                      exit={{ opacity: 0, y: -8 }}
                      className="gg-card"
                      style={{ padding: '1.35rem 1.5rem' }}
                    >
                      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
                        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
                          <PulseBeacon color="#0D9488" />
                          <span style={{ fontWeight: 700, fontSize: '0.9rem', color: 'var(--ink-900)' }}>
                            Executing Live Multi-Agent Pipeline
                          </span>
                        </div>
                        <span className="mono" style={{ fontSize: '0.75rem', color: 'var(--ink-500)' }}>{input}</span>
                      </div>

                      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(175px, 1fr))', gap: '0.65rem' }}>
                        {PIPELINE_STEPS.map((step, idx) => {
                          const st = getStepStatus(step.id);
                          const isDone = st === 'done';
                          const isActive = st === 'active';
                          return (
                            <div
                              key={step.id}
                              style={{
                                padding: '0.75rem 0.85rem',
                                borderRadius: 'var(--r-sm)',
                                border: `1px solid ${isActive ? 'var(--accent-border)' : isDone ? 'var(--ben-border)' : 'var(--border)'}`,
                                background: isActive ? 'var(--accent-soft)' : isDone ? 'var(--ben-bg)' : 'var(--bg-canvas)',
                                display: 'flex',
                                alignItems: 'flex-start',
                                gap: '0.55rem',
                                transition: 'all 0.2s ease',
                              }}
                            >
                              <div style={{
                                width: 22,
                                height: 22,
                                borderRadius: '50%',
                                flexShrink: 0,
                                display: 'flex',
                                alignItems: 'center',
                                justifyContent: 'center',
                                fontSize: '0.7rem',
                                fontWeight: 700,
                                background: isDone ? '#059669' : isActive ? '#0D9488' : 'var(--bg-inset)',
                                color: isDone || isActive ? '#FFFFFF' : 'var(--ink-600)',
                              }}>
                                {isDone ? <Check size={12} strokeWidth={2.8} /> : isActive ? <Loader2 size={12} className="spinning" /> : idx + 1}
                              </div>
                              <div style={{ minWidth: 0 }}>
                                <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--ink-900)', lineHeight: 1.3 }}>
                                  {step.label}
                                </div>
                                <div style={{ fontSize: '0.68rem', color: 'var(--ink-500)', marginTop: 2 }}>
                                  {step.agent}
                                </div>
                              </div>
                            </div>
                          );
                        })}
                      </div>
                    </motion.div>
                  )}
                </AnimatePresence>

                {/* Idle Empty State */}
                {status === 'idle' && (
                  <div className="gg-card" style={{ padding: '4rem 2rem', textAlign: 'center', borderStyle: 'dashed' }}>
                    <div style={{ width: 52, height: 52, borderRadius: 14, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', margin: '0 auto 1rem', color: 'var(--accent-hover)' }}>
                      <Dna size={26} />
                    </div>
                    <h4 style={{ fontSize: '1.05rem', marginBottom: 6 }}>Ready to Interpret Genetic Variants</h4>
                    <p style={{ fontSize: '0.88rem', color: 'var(--ink-500)', maxWidth: 440, margin: '0 auto' }}>
                      Enter any HGVS notation above or select a curated clinical example to trigger live ClinVar, gnomAD 7-ancestry, Ensembl VEP, MyVariant, and PubMed RAG.
                    </p>
                  </div>
                )}

                {/* Unified Bento Results Report */}
                {status === 'success' && result && <ResultsReport result={result} />}
              </motion.div>
            )}

            {activeTab === 'triage' && (
              <motion.div key="triage" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.25 }}>
                <BatchVcfTriage
                  onSelectVariant={(variantStr) => {
                    setInput(variantStr);
                    setActiveTab('analyzer');
                    analyze(variantStr);
                  }}
                />
              </motion.div>
            )}

            {activeTab === 'traces' && (
              <motion.div key="traces" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.25 }}>
                <TracesTab result={result} />
              </motion.div>
            )}

            {activeTab === 'eval' && (
              <motion.div key="eval" initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} exit={{ opacity: 0, y: -6 }} transition={{ duration: 0.25 }}>
                <MetricsDashboard compact={true} />
              </motion.div>
            )}
          </AnimatePresence>
        </main>
      </div>
    </div>
  );
}
