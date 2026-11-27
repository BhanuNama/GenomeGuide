import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { motion, AnimatePresence } from 'framer-motion';
import {
  ArrowRight, Dna, Microscope, Database, Scale, FileEdit,
  ShieldCheck, RefreshCw, Compass, Users, Layers, Sparkles, Lock, HelpCircle
} from 'lucide-react';
import DnaCanvas from '../components/DnaCanvas';
import MetricsDashboard from '../components/MetricsDashboard';
import { SpotlightCard, PulseBeacon } from '../components/MotionPrimitives';

const STAGES = [
  {
    id: 'parser',
    num: '01',
    title: 'HGVS & Splice Parser',
    tag: 'LLM + Regex',
    Icon: Microscope,
    summary: 'Normalizes raw HGVS strings and extracts signed intronic offsets (±1,2 canonical vs >2bp intronic).',
    detail: 'Stops non-canonical intronic deletions such as NM_007294.4(BRCA1):c.5152+6del from falsely triggering PVS1.',
  },
  {
    id: 'lookup',
    num: '02',
    title: '5-API Concurrent RAG',
    tag: 'Async httpx',
    Icon: Database,
    summary: 'Queries ClinVar, gnomAD v4 (7 populations), PubMed, Ensembl VEP, and MyVariant/UniProt in parallel.',
    detail: 'Zero LLM involvement during evidence retrieval; every AF, star rating, PMID, domain boundary, and NMD flag comes from live biomedical servers.',
  },
  {
    id: 'classifier',
    num: '03',
    title: 'Bayesian ACMG Engine',
    tag: 'Deterministic',
    Icon: Scale,
    summary: 'Evaluates 14+ ClinGen criteria (+8/+4/+2/+1 vs -8/-4/-1) with NMD-escape, GrpMax, and VUS gap solver.',
    detail: 'Computes Tavtigian net score (-10 to +12+) and calibrated Bayesian posterior P(Path | E) in pure Python (~14 ms).',
  },
  {
    id: 'explainer',
    num: '04',
    title: 'Clinical Synthesizer',
    tag: 'Groq LPU',
    Icon: FileEdit,
    summary: 'Translates the authoritative verdict, evidence, and VUS next steps into clear patient-friendly English.',
    detail: 'Strictly constrained to the deterministic verdict—cannot alter classifications or invent risk statistics.',
  },
  {
    id: 'critic',
    num: '05',
    title: 'Auditor & Retry Loop',
    tag: 'Regex + LLM',
    Icon: ShieldCheck,
    summary: 'Verifies NM_* transcripts, gnomAD AF precision (±10%), and PMID membership before semantic red-flag audit.',
    detail: 'Rejections route cleanly back to the Synthesizer via LangGraph conditional edges (max 2 retries).',
  },
];

const CAPABILITIES = [
  {
    Icon: ShieldCheck,
    badge: 'Algorithm 1',
    title: 'Canonical ±1,2 Splice & 3\' NMD-Escape Guard',
    desc: 'Ensembl VEP exon indexing + signed HGVS offset checks prevent false PVS1 calls on non-canonical intronic variants and downgrade terminal-exon truncations automatically.',
  },
  {
    Icon: Users,
    badge: 'Algorithm 2',
    title: '7-Ancestry gnomAD GrpMax Equity',
    desc: 'Evaluates BA1 and BS1 against max(ac_p / an_p) across AFR, AMR, ASJ, EAS, FIN, NFE, and SAS so ancestry-enriched benign alleles are never misclassified as rare.',
  },
  {
    Icon: Compass,
    badge: 'Algorithm 3',
    title: 'Counterfactual VUS Gap Solver',
    desc: 'Replaces dead-end VUS reports with an exact zero-LLM clinical checklist (e.g., "+4 pts via PS2 de novo trio or PS3 functional assay") to reach Likely Pathogenic or Benign.',
  },
  {
    Icon: Layers,
    badge: 'Batch Triage',
    title: '25-Variant VCF Priority Queue',
    desc: 'Paste or upload up to 25 .vcf coordinates or HGVS notations. Ensembl VEP batch resolution + ClinGen Bayesian scoring ranks Pathogenic → Hot VUS → Benign in seconds.',
  },
];

const QUICK_LAUNCH = [
  { label: 'BRCA1 c.68_69delAG', variant: 'BRCA1 c.68_69delAG', tag: 'Pathogenic' },
  { label: 'BRCA1 c.5152+6del', variant: 'NM_007294.4(BRCA1):c.5152+6del', tag: 'Splice Trap → VUS' },
  { label: 'CFTR delF508', variant: 'CFTR c.1521_1523delCTT', tag: 'Pathogenic' },
];

export default function LandingPage() {
  const navigate = useNavigate();
  const [scrolled, setScrolled] = useState(false);
  const [activeStage, setActiveStage] = useState(0);

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 24);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  const launchVariant = (v) => {
    navigate(`/app?variant=${encodeURIComponent(v)}`);
  };

  return (
    <div style={{ background: 'var(--bg-canvas)', minHeight: '100vh' }}>
      {/* Top Navbar */}
      <nav className={`gg-nav ${scrolled ? 'scrolled' : ''}`}>
        <div className="gg-nav-inner">
          <a href="#top" className="gg-brand">
            <div className="gg-brand-mark">
              <Dna size={18} strokeWidth={2.2} />
            </div>
            <span>GenomeGuide</span>
            <span className="gg-pill gg-pill-accent mono" style={{ fontSize: '0.66rem', padding: '0.14rem 0.5rem' }}>
              V2.0
            </span>
          </a>

          <ul className="gg-nav-links">
            <li><a href="#pipeline">Pipeline</a></li>
            <li><a href="#capabilities">V2 Engine</a></li>
            <li><a href="#metrics">Benchmarks</a></li>
            <li><a href="#safety">Safety</a></li>
          </ul>

          <button
            id="nav-launch-btn"
            className="gg-btn gg-btn-primary"
            onClick={() => navigate('/app')}
          >
            Open Workstation <ArrowRight size={15} />
          </button>
        </div>
      </nav>

      {/* Split Architectural Hero */}
      <header id="top" className="gg-hero bg-grid-pattern">
        <div className="gg-container">
          <div className="gg-hero-grid">
            {/* Left Copy & Quick Launch */}
            <motion.div
              initial={{ opacity: 0, y: 18 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}
            >
              <div className="gg-eyebrow">
                <PulseBeacon color="#0D9488" />
                <span>ClinGen Bayesian ACMG V2 · Live 5-API RAG</span>
              </div>

              <h1>
                Decode Variants with{' '}
                <span style={{ color: 'var(--accent)' }}>Deterministic</span> Precision.
              </h1>

              <p className="gg-hero-sub">
                A clinical genomics workstation combining live ClinVar, 7-ancestry gnomAD v4,
                Ensembl VEP, MyVariant/UniProt, and PubMed retrieval with a zero-LLM
                Tavtigian Bayesian classifier and counterfactual VUS resolver.
              </p>

              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center' }}>
                <button
                  id="hero-try-now"
                  className="gg-btn gg-btn-accent gg-btn-lg"
                  onClick={() => navigate('/app')}
                >
                  Launch Workstation <ArrowRight size={17} />
                </button>
                <a href="#pipeline" className="gg-btn gg-btn-outline gg-btn-lg">
                  Explore Architecture
                </a>
              </div>

              {/* Instant Test Strip */}
              <div style={{ marginTop: '2rem', paddingTop: '1.35rem', borderTop: '1px solid var(--border)' }}>
                <div className="mono" style={{ fontSize: '0.7rem', fontWeight: 600, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--ink-400)', marginBottom: '0.6rem' }}>
                  Run instant live analysis:
                </div>
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
                  {QUICK_LAUNCH.map((q) => (
                    <motion.button
                      key={q.variant}
                      type="button"
                      whileHover={{ y: -2 }}
                      whileTap={{ scale: 0.98 }}
                      onClick={() => launchVariant(q.variant)}
                      className="gg-chip"
                      style={{ background: 'var(--bg-surface)', padding: '0.4rem 0.8rem' }}
                    >
                      <Sparkles size={12} color="var(--accent)" />
                      <span style={{ color: 'var(--ink-900)', fontWeight: 600 }}>{q.label}</span>
                      <span style={{ color: 'var(--ink-400)' }}>· {q.tag}</span>
                    </motion.button>
                  ))}
                </div>
              </div>
            </motion.div>

            {/* Right Obsidian 3D Molecular Stage */}
            <motion.div
              initial={{ opacity: 0, scale: 0.97 }}
              animate={{ opacity: 1, scale: 1 }}
              transition={{ duration: 0.6, delay: 0.12, ease: [0.22, 1, 0.36, 1] }}
              className="gg-dna-stage"
            >
              <div className="gg-dna-hud-top">
                <span className="gg-pill gg-pill-dark mono" style={{ fontSize: '0.67rem' }}>
                  <PulseBeacon color="#2DD4BF" /> LIVE 3D HELIX
                </span>
                <span className="gg-pill gg-pill-dark mono" style={{ fontSize: '0.67rem' }}>
                  14+ CLINGEN RULES
                </span>
              </div>

              <DnaCanvas height={460} interactive={true} />

              <div className="gg-dna-hud-bottom">
                <span className="gg-pill gg-pill-dark mono" style={{ fontSize: '0.67rem', color: '#5EEAD4' }}>
                  0 / 300 DIRECTIONAL ERRORS
                </span>
                <span className="gg-pill gg-pill-dark mono" style={{ fontSize: '0.66rem', color: '#94A3B8' }}>
                  DRAG TO ORBIT · SCROLL TO ZOOM
                </span>
              </div>
            </motion.div>
          </div>
        </div>
      </header>

      {/* Interactive 5-Stage Signal Pipeline */}
      <section id="pipeline" className="gg-section" style={{ background: 'var(--bg-surface)' }}>
        <div className="gg-container">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '1rem', marginBottom: '2.5rem' }}>
            <div>
              <div className="gg-eyebrow">LangGraph State Machine</div>
              <h2>5-Stage Auditable Pipeline</h2>
              <p style={{ marginTop: '0.6rem', maxWidth: 600 }}>
                Every clinical verdict is calculated deterministically before any LLM generates patient prose. Click any node to inspect its role.
              </p>
            </div>
            <span className="gg-pill gg-pill-neutral mono">Max 2 Reflexive Critic Retries</span>
          </div>

          {/* Connected 5-stage horizontal cards */}
          <div style={{ position: 'relative' }}>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(205px, 1fr))', gap: '0.9rem', position: 'relative', zIndex: 1 }}>
              {STAGES.map((st, idx) => {
                const isSelected = activeStage === idx;
                return (
                  <motion.button
                    key={st.id}
                    type="button"
                    whileHover={{ y: -3 }}
                    whileTap={{ scale: 0.99 }}
                    onClick={() => setActiveStage(idx)}
                    style={{
                      textAlign: 'left',
                      cursor: 'pointer',
                      padding: '1.2rem',
                      borderRadius: 'var(--r-md)',
                      background: isSelected ? 'var(--ink-950)' : 'var(--bg-canvas)',
                      color: isSelected ? '#FFFFFF' : 'var(--ink-900)',
                      border: `1px solid ${isSelected ? 'var(--ink-900)' : 'var(--border)'}`,
                      boxShadow: isSelected ? 'var(--shadow-md)' : 'var(--shadow-xs)',
                      transition: 'background 0.2s ease, border-color 0.2s ease',
                      display: 'flex',
                      flexDirection: 'column',
                      gap: '0.65rem',
                    }}
                  >
                    <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
                      <span className="mono-num" style={{ fontSize: '0.72rem', fontWeight: 700, color: isSelected ? '#2DD4BF' : 'var(--ink-400)' }}>
                        {st.num}
                      </span>
                      <span className={`gg-pill mono ${isSelected ? 'gg-pill-dark' : 'gg-pill-neutral'}`} style={{ fontSize: '0.65rem' }}>
                        {st.tag}
                      </span>
                    </div>

                    <div style={{ width: 34, height: 34, borderRadius: 9, background: isSelected ? 'rgba(45,212,191,0.14)' : 'var(--bg-surface)', border: `1px solid ${isSelected ? 'rgba(45,212,191,0.3)' : 'var(--border)'}`, display: 'flex', alignItems: 'center', justifyContent: 'center', color: isSelected ? '#2DD4BF' : 'var(--accent-hover)' }}>
                      <st.Icon size={17} />
                    </div>

                    <div>
                      <div style={{ fontWeight: 700, fontSize: '0.92rem', marginBottom: 4 }}>{st.title}</div>
                      <div style={{ fontSize: '0.78rem', lineHeight: 1.5, color: isSelected ? '#CBD5E1' : 'var(--ink-500)' }}>
                        {st.summary}
                      </div>
                    </div>
                  </motion.button>
                );
              })}
            </div>
          </div>

          {/* Active Stage Detail Drawer */}
          <AnimatePresence mode="wait">
            <motion.div
              key={STAGES[activeStage].id}
              initial={{ opacity: 0, y: 8 }}
              animate={{ opacity: 1, y: 0 }}
              exit={{ opacity: 0, y: -6 }}
              transition={{ duration: 0.2 }}
              style={{
                marginTop: '1.15rem',
                padding: '1.15rem 1.35rem',
                background: 'var(--bg-subtle)',
                border: '1px solid var(--border)',
                borderRadius: 'var(--r-md)',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'space-between',
                flexWrap: 'wrap',
                gap: '1rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.85rem' }}>
                <RefreshCw size={18} color="var(--accent-hover)" style={{ flexShrink: 0 }} />
                <div style={{ fontSize: '0.86rem', color: 'var(--ink-700)' }}>
                  <strong style={{ color: 'var(--ink-900)' }}>Node {STAGES[activeStage].num} ({STAGES[activeStage].title}):</strong>{' '}
                  {STAGES[activeStage].detail}
                </div>
              </div>
              <button type="button" className="gg-btn gg-btn-outline" style={{ fontSize: '0.78rem', padding: '0.45rem 0.9rem' }} onClick={() => navigate('/app')}>
                Inspect Live Traces <ArrowRight size={13} />
              </button>
            </motion.div>
          </AnimatePresence>
        </div>
      </section>

      {/* V2 Capabilities Bento Grid */}
      <section id="capabilities" className="gg-section" style={{ borderTop: '1px solid var(--border)' }}>
        <div className="gg-container">
          <div style={{ marginBottom: '2.25rem' }}>
            <div className="gg-eyebrow">What Makes V2 Clinical-Grade</div>
            <h2>Four Deterministic Safeguards Built In</h2>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '1.15rem' }}>
            {CAPABILITIES.map((cap, idx) => (
              <SpotlightCard key={cap.title} delay={idx * 0.06} hoverLift={true} style={{ padding: '1.5rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '1rem' }}>
                  <div style={{ width: 38, height: 38, borderRadius: 10, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
                    <cap.Icon size={19} />
                  </div>
                  <span className="gg-pill gg-pill-neutral mono">{cap.badge}</span>
                </div>
                <h4 style={{ fontSize: '1.02rem', marginBottom: '0.5rem' }}>{cap.title}</h4>
                <p style={{ fontSize: '0.86rem', color: 'var(--ink-600)', lineHeight: 1.62 }}>{cap.desc}</p>
              </SpotlightCard>
            ))}
          </div>
        </div>
      </section>

      {/* Live Empirical Benchmark */}
      <MetricsDashboard />

      {/* Clinical Safety Strip */}
      <section id="safety" style={{ background: 'var(--ink-950)', color: '#FFFFFF', padding: '4.5rem 0' }}>
        <div className="gg-container">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-end', flexWrap: 'wrap', gap: '1.5rem', marginBottom: '2.25rem' }}>
            <div>
              <span className="gg-pill gg-pill-dark mono" style={{ marginBottom: '0.75rem' }}>Responsible Genomics</span>
              <h2 style={{ color: '#FFFFFF' }}>Guardrails Before Generation</h2>
            </div>
            <button className="gg-btn gg-btn-accent gg-btn-lg" onClick={() => navigate('/app')}>
              Start Interpreting <ArrowRight size={16} />
            </button>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem' }}>
            {[
              { Icon: ShieldCheck, title: 'Zero-LLM Clinical Verdict', desc: 'Deleting Groq still leaves a working ClinVar, gnomAD, Ensembl, and MyVariant Bayesian classifier.' },
              { Icon: HelpCircle, title: 'Actionable, Never Alarmist VUS', desc: 'Uncertain Significance explicitly states insufficient evidence and surfaces exact counterfactual next steps.' },
              { Icon: Lock, title: 'Public Reference Data Only', desc: 'Queries public NCBI, Broad gnomAD, Ensembl, and UniProt endpoints—no patient-identifiable records stored.' },
            ].map((item) => (
              <div key={item.title} style={{ background: '#111827', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 'var(--r-md)', padding: '1.35rem' }}>
                <item.Icon size={20} color="#2DD4BF" style={{ marginBottom: '0.75rem' }} />
                <div style={{ fontWeight: 700, fontSize: '0.96rem', marginBottom: '0.4rem' }}>{item.title}</div>
                <div style={{ fontSize: '0.84rem', color: '#94A3B8', lineHeight: 1.6 }}>{item.desc}</div>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Footer */}
      <footer style={{ background: 'var(--bg-surface)', borderTop: '1px solid var(--border)', padding: '1.75rem 0' }}>
        <div className="gg-container" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '1rem', fontSize: '0.8rem', color: 'var(--ink-500)' }}>
          <div>GenomeGuide V2 · ClinGen Bayesian ACMG/AMP Engine · Educational &amp; Research Use Only</div>
          <div style={{ display: 'flex', gap: '1.25rem' }}>
            <a href="#pipeline">Architecture</a>
            <a href="#metrics">Benchmarks</a>
            <a href="/app" onClick={(e) => { e.preventDefault(); navigate('/app'); }}>Workstation</a>
          </div>
        </div>
      </footer>
    </div>
  );
}
