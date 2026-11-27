import { motion } from 'framer-motion';
import {
  CheckCircle2, AlertTriangle, Info, ExternalLink, Database,
  Dna, BookOpen, ShieldCheck, Cpu, Sparkles
} from 'lucide-react';
import ReactMarkdown from 'react-markdown';
import { SpotlightCard } from './MotionPrimitives';
import AcmgPointGauge from './AcmgPointGauge';
import AncestryAfChart from './AncestryAfChart';
import VusActionPanel from './VusActionPanel';
import ProteinLollipopTrack from './ProteinLollipopTrack';

function getVerdictTokens(cls) {
  const c = (cls || '').toLowerCase();
  if (c === 'pathogenic')        return { ink: 'var(--path-ink)', bg: 'var(--path-bg)', border: 'var(--path-border)', pill: 'gg-pill-path' };
  if (c === 'likely pathogenic') return { ink: 'var(--lpath-ink)', bg: 'var(--lpath-bg)', border: 'var(--lpath-border)', pill: 'gg-pill-lpath' };
  if (c.includes('uncertain'))   return { ink: 'var(--vus-ink)', bg: 'var(--vus-bg)', border: 'var(--vus-border)', pill: 'gg-pill-vus' };
  return { ink: 'var(--ben-ink)', bg: 'var(--ben-bg)', border: 'var(--ben-border)', pill: 'gg-pill-ben' };
}

function getCritPillClass(crit) {
  if (crit.startsWith('PVS')) return 'gg-pill-path';
  if (crit.startsWith('PS') || crit.startsWith('PM')) return 'gg-pill-lpath';
  if (crit.startsWith('PP')) return 'gg-pill-vus';
  return 'gg-pill-ben';
}

function StarRating({ stars = 0, max = 4 }) {
  return (
    <div style={{ display: 'flex', gap: 2, marginTop: 4 }}>
      {Array.from({ length: max }).map((_, i) => (
        <span key={i} style={{ fontSize: '0.85rem', color: i < stars ? '#D97706' : 'var(--border-strong)' }}>★</span>
      ))}
    </div>
  );
}

function FreqBar({ af }) {
  let pct = 0;
  if (af > 0) {
    pct = Math.max(3, Math.min(100, ((Math.log10(af) + 6) / 6) * 100));
  }
  const color = af > 0.05 ? '#059669' : af > 0.001 ? '#D97706' : '#0D9488';
  return (
    <div style={{ marginTop: '0.6rem' }}>
      <div style={{ height: 6, background: 'var(--bg-subtle)', borderRadius: 999, overflow: 'hidden', border: '1px solid var(--border)' }}>
        <motion.div
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.85, ease: [0.22, 1, 0.36, 1] }}
          style={{ height: '100%', background: color, borderRadius: 999 }}
        />
      </div>
      <div className="mono" style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.66rem', color: 'var(--ink-400)', marginTop: 4 }}>
        <span>PM2 (&lt;0.01%)</span>
        <span>BA1 (&gt;5%)</span>
      </div>
    </div>
  );
}

export default function ResultsReport({ result }) {
  if (!result) return null;

  const { parsed, clinvar, gnomad, ensembl, literature, acmg, explanation, critic } = result;
  const tok = getVerdictTokens(acmg?.classification);
  const inSilico = acmg?.in_silico_scores;
  const hasInSilico = inSilico && (inSilico.alphamissense != null || inSilico.revel != null || inSilico.spliceai != null);
  const confPct = acmg?.confidence === 'High' ? 92 : acmg?.confidence === 'Moderate' ? 58 : 28;

  return (
    <div className="bento-grid">
      {/* 1. Verdict Hero Strip (Full Width) */}
      <motion.div
        className="col-span-12 gg-card"
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.38, ease: [0.22, 1, 0.36, 1] }}
        style={{
          padding: '1.5rem 1.75rem',
          borderLeft: `4px solid ${tok.ink}`,
          display: 'flex',
          flexDirection: 'column',
          gap: '1rem',
        }}
      >
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', flexWrap: 'wrap', gap: '1rem' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.35rem' }}>
              <span className="mono" style={{ fontSize: '0.7rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.08em', color: 'var(--ink-500)' }}>
                Authoritative ACMG/AMP Classification
              </span>
              <span className="gg-pill gg-pill-neutral">Deterministic Engine</span>
            </div>
            <div style={{ fontSize: 'clamp(1.6rem, 2.5vw, 2.15rem)', fontWeight: 800, fontFamily: 'Plus Jakarta Sans, sans-serif', color: tok.ink, letterSpacing: '-0.03em' }}>
              {acmg?.classification || 'Unknown'}
            </div>
          </div>

          <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'flex-end', gap: '0.45rem', minWidth: 180 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontSize: '0.78rem', color: 'var(--ink-600)' }}>
              <span>Confidence</span>
              <span className={`gg-pill ${tok.pill}`}>{acmg?.confidence || 'Low'}</span>
            </div>
            <div style={{ width: 180, height: 6, background: 'var(--bg-subtle)', borderRadius: 999, overflow: 'hidden', border: '1px solid var(--border)' }}>
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${confPct}%` }}
                transition={{ duration: 0.75, ease: [0.22, 1, 0.36, 1] }}
                style={{ height: '100%', background: tok.ink, borderRadius: 999 }}
              />
            </div>
          </div>
        </div>

        {/* Notation + Criteria Pills */}
        <div style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem', paddingTop: '0.75rem', borderTop: '1px solid var(--border)' }}>
          <div className="mono" style={{ display: 'flex', flexWrap: 'wrap', alignItems: 'center', gap: '0.45rem', fontSize: '0.82rem', color: 'var(--ink-700)' }}>
            <span style={{ fontWeight: 700, color: 'var(--ink-900)', background: 'var(--bg-subtle)', padding: '0.2rem 0.55rem', borderRadius: 6, border: '1px solid var(--border)' }}>
              {parsed?.gene}
            </span>
            <span>{parsed?.hgvs_c}</span>
            {parsed?.hgvs_p && <span style={{ color: 'var(--ink-500)' }}>({parsed.hgvs_p})</span>}
            <span className="gg-pill gg-pill-neutral" style={{ textTransform: 'capitalize' }}>{parsed?.variant_type}</span>
            {ensembl?.canonical_transcript && (
              <span className="gg-pill gg-pill-accent">{ensembl.canonical_transcript}</span>
            )}
            {ensembl?.nmd_escape && (
              <span className="gg-pill gg-pill-lpath">3' NMD-Escape Region</span>
            )}
          </div>

          {acmg?.triggered_criteria?.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
              {acmg.triggered_criteria.map((crit) => (
                <span key={crit} className={`gg-pill mono ${getCritPillClass(crit)}`} title={acmg.criteria_details?.[crit]}>
                  {crit}
                </span>
              ))}
            </div>
          )}
        </div>
      </motion.div>

      {/* 2. V2 Bayesian Point Gauge (Full Width when present) */}
      {acmg?.bayesian_points !== undefined && acmg?.bayesian_points !== null && (
        <div className="col-span-12">
          <AcmgPointGauge acmg={acmg} />
        </div>
      )}

      {/* 3. V2 Counterfactual VUS Checklist (when VUS) */}
      {acmg?.vus_resolution_paths?.length > 0 && (
        <div className="col-span-12">
          <VusActionPanel acmg={acmg} />
        </div>
      )}

      {/* 4. ClinVar & gnomAD Evidence Card (7 cols) + In-Silico & Criteria Summary (5 cols) */}
      <SpotlightCard className="col-span-7" style={{ padding: '1.35rem 1.5rem' }} delay={0.05}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', marginBottom: '1.1rem' }}>
          <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
            <Database size={14} />
          </div>
          <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--ink-900)' }}>Live Clinical &amp; Population Databases</div>
        </div>

        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '1.25rem' }}>
          {/* ClinVar */}
          <div style={{ background: 'var(--bg-canvas)', border: '1px solid var(--border)', borderRadius: 'var(--r-sm)', padding: '1rem' }}>
            <div className="mono" style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--ink-500)', marginBottom: '0.45rem' }}>
              NCBI ClinVar
            </div>
            {clinvar?.found ? (
              <>
                <div style={{ fontWeight: 700, fontSize: '0.98rem', color: 'var(--ink-900)' }}>
                  {clinvar.classification || 'Found'}
                </div>
                <StarRating stars={clinvar.star_rating} />
                <div style={{ fontSize: '0.76rem', color: 'var(--ink-500)', marginTop: 6 }}>
                  {clinvar.submitters} submitter{clinvar.submitters !== 1 ? 's' : ''}
                  {clinvar.conflicting && <span style={{ color: 'var(--lpath-ink)', fontWeight: 600 }}> · Conflicting</span>}
                </div>
                {clinvar.review_status && (
                  <div style={{ fontSize: '0.72rem', color: 'var(--ink-400)', marginTop: 3, fontStyle: 'italic' }}>
                    {clinvar.review_status}
                  </div>
                )}
                {clinvar.variation_id && (
                  <a
                    href={`https://www.ncbi.nlm.nih.gov/clinvar/variation/${clinvar.variation_id}/`}
                    target="_blank"
                    rel="noopener noreferrer"
                    style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontSize: '0.74rem', fontWeight: 600, marginTop: 8 }}
                  >
                    ClinVar Record <ExternalLink size={11} />
                  </a>
                )}
              </>
            ) : (
              <>
                <div style={{ fontWeight: 700, color: 'var(--ink-400)' }}>Not Found</div>
                <div style={{ fontSize: '0.76rem', color: 'var(--ink-500)', marginTop: 4 }}>No prior ClinVar submission</div>
              </>
            )}
          </div>

          {/* gnomAD */}
          <div style={{ background: 'var(--bg-canvas)', border: '1px solid var(--border)', borderRadius: 'var(--r-sm)', padding: '1rem' }}>
            <div className="mono" style={{ fontSize: '0.68rem', fontWeight: 700, textTransform: 'uppercase', letterSpacing: '0.06em', color: 'var(--ink-500)', marginBottom: '0.45rem' }}>
              Broad gnomAD v4
            </div>
            {gnomad?.found ? (
              <>
                <div className="mono-num" style={{ fontWeight: 700, fontSize: '1.05rem', color: 'var(--ink-900)' }}>
                  {gnomad.allele_frequency != null ? `${(gnomad.allele_frequency * 100).toFixed(4)}%` : '0.0000%'}
                </div>
                <FreqBar af={gnomad.allele_frequency || 0} />
                <div className="mono-num" style={{ fontSize: '0.72rem', color: 'var(--ink-500)', marginTop: 8 }}>
                  AC: {gnomad.allele_count?.toLocaleString() ?? '—'} / AN: {gnomad.allele_number?.toLocaleString() ?? '—'}
                </div>
                {gnomad.grpmax_af != null && gnomad.grpmax_pop && (
                  <div className="mono-num" style={{ fontSize: '0.72rem', color: 'var(--lpath-ink)', fontWeight: 600, marginTop: 3 }}>
                    GrpMax ({gnomad.grpmax_pop}): {(gnomad.grpmax_af * 100).toFixed(4)}%
                  </div>
                )}
              </>
            ) : (
              <>
                <div style={{ fontWeight: 700, fontSize: '1rem', color: 'var(--ben-ink)' }}>Absent</div>
                <div style={{ fontSize: '0.76rem', color: 'var(--ink-500)', marginTop: 4 }}>
                  Absent in gnomAD v4 · Supports PM2
                </div>
              </>
            )}
          </div>
        </div>

        {/* In-silico predictors strip */}
        {hasInSilico && (
          <div style={{ marginTop: '1rem', paddingTop: '0.85rem', borderTop: '1px solid var(--border)', display: 'flex', flexWrap: 'wrap', gap: '0.45rem', alignItems: 'center' }}>
            <span className="mono" style={{ fontSize: '0.69rem', fontWeight: 700, textTransform: 'uppercase', color: 'var(--ink-500)' }}>
              In-Silico:
            </span>
            {inSilico.alphamissense != null && (
              <span className="gg-pill gg-pill-neutral mono-num">
                AlphaMissense: {inSilico.alphamissense} {inSilico.alphamissense_class ? `(${inSilico.alphamissense_class})` : ''}
              </span>
            )}
            {inSilico.revel != null && (
              <span className="gg-pill gg-pill-neutral mono-num">REVEL: {inSilico.revel}</span>
            )}
            {inSilico.spliceai != null && (
              <span className="gg-pill gg-pill-neutral mono-num">SpliceAI: {inSilico.spliceai}</span>
            )}
          </div>
        )}
      </SpotlightCard>

      {/* 5. ACMG Rule Breakdown (5 cols) */}
      <SpotlightCard className="col-span-5" style={{ padding: '1.35rem 1.5rem' }} delay={0.08}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', marginBottom: '1rem' }}>
          <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
            <Cpu size={14} />
          </div>
          <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--ink-900)' }}>Triggered ACMG Rationale</div>
        </div>

        {acmg?.criteria_details && Object.keys(acmg.criteria_details).length > 0 ? (
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.65rem' }}>
            {Object.entries(acmg.criteria_details).map(([crit, detail]) => (
              <div key={crit} style={{ padding: '0.65rem 0.8rem', background: 'var(--bg-canvas)', border: '1px solid var(--border)', borderRadius: 'var(--r-sm)' }}>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 4 }}>
                  <span className={`gg-pill mono ${getCritPillClass(crit)}`}>{crit}</span>
                  {acmg.criteria_points?.[crit] !== undefined && (
                    <span className="mono-num" style={{ fontSize: '0.72rem', fontWeight: 700, color: 'var(--ink-600)' }}>
                      {acmg.criteria_points[crit] > 0 ? `+${acmg.criteria_points[crit]}` : acmg.criteria_points[crit]} pts
                    </span>
                  )}
                </div>
                <div style={{ fontSize: '0.78rem', color: 'var(--ink-600)', lineHeight: 1.52 }}>{detail}</div>
              </div>
            ))}
          </div>
        ) : (
          <div style={{ fontSize: '0.82rem', color: 'var(--ink-500)' }}>No specific criteria triggered — defaulted to VUS.</div>
        )}
      </SpotlightCard>

      {/* 6. 7-Ancestry Chart (6 cols or 12 cols) */}
      {gnomad?.populations && (
        <div className={acmg?.protein_domains ? 'col-span-6' : 'col-span-12'}>
          <AncestryAfChart gnomad={gnomad} />
        </div>
      )}

      {/* 7. Protein Lollipop Track (6 cols or 12 cols) */}
      {acmg?.protein_domains && (
        <div className={gnomad?.populations ? 'col-span-6' : 'col-span-12'}>
          <ProteinLollipopTrack acmg={acmg} parsed={parsed} />
        </div>
      )}

      {/* 8. PubMed Literature RAG (when present) */}
      {literature && literature.length > 0 && (
        <SpotlightCard className="col-span-12" style={{ padding: '1.35rem 1.5rem' }} delay={0.1}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '0.9rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
              <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
                <BookOpen size={14} />
              </div>
              <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--ink-900)' }}>
                Peer-Reviewed Literature (PubMed RAG)
              </div>
            </div>
            <span className="gg-pill gg-pill-accent">{literature.length} PMID{literature.length !== 1 ? 's' : ''} verified</span>
          </div>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '0.85rem' }}>
            {literature.map((paper, idx) => (
              <a
                key={paper.pmid || idx}
                href={paper.url}
                target="_blank"
                rel="noopener noreferrer"
                style={{
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  gap: '0.5rem',
                  padding: '0.95rem 1rem',
                  background: 'var(--bg-canvas)',
                  border: '1px solid var(--border)',
                  borderRadius: 'var(--r-sm)',
                  color: 'inherit',
                }}
              >
                <div style={{ fontSize: '0.83rem', fontWeight: 600, color: 'var(--ink-900)', lineHeight: 1.45 }}>
                  {paper.title}
                </div>
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.5rem', fontSize: '0.73rem', color: 'var(--ink-500)' }}>
                  <span>{paper.authors}{paper.journal ? ` · ${paper.journal}` : ''}</span>
                  <span className="gg-pill gg-pill-accent mono">PMID {paper.pmid} <ExternalLink size={10} /></span>
                </div>
              </a>
            ))}
          </div>
        </SpotlightCard>
      )}

      {/* 9. Patient-Facing Explanation + Critic Verification */}
      {explanation && (
        <SpotlightCard className="col-span-12" style={{ padding: '1.5rem 1.75rem' }} delay={0.12}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.65rem', marginBottom: '1rem', paddingBottom: '0.85rem', borderBottom: '1px solid var(--border)' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
              <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
                <Sparkles size={14} />
              </div>
              <span style={{ fontSize: '0.9rem', fontWeight: 700, color: 'var(--ink-900)' }}>Patient-Centered Clinical Summary</span>
              <span className="gg-pill gg-pill-neutral">Groq LPU</span>
            </div>

            <div className={`gg-pill ${critic?.passed ? 'gg-pill-ben' : 'gg-pill-lpath'}`}>
              {critic?.passed
                ? <><CheckCircle2 size={13} /> Critic Verified (Numeric, Transcript &amp; PMID Audit)</>
                : <><AlertTriangle size={13} /> {critic?.retry_count || 1} Revision(s) Enforced</>
              }
            </div>
          </div>

          <div className="gg-prose">
            <ReactMarkdown>{explanation}</ReactMarkdown>
          </div>
        </SpotlightCard>
      )}

      {/* 10. Clinical Safety Footer */}
      <div className="col-span-12" style={{
        background: 'var(--bg-subtle)',
        border: '1px solid var(--border)',
        borderRadius: 'var(--r-sm)',
        padding: '0.9rem 1.15rem',
        fontSize: '0.78rem',
        color: 'var(--ink-600)',
        display: 'flex',
        gap: '0.65rem',
        alignItems: 'center',
        lineHeight: 1.55,
      }}>
        <ShieldCheck size={16} color="var(--accent-hover)" style={{ flexShrink: 0 }} />
        <span>
          <strong>Educational &amp; Research Use Only:</strong> GenomeGuide V2 applies a deterministic 14+-rule ClinGen Bayesian ACMG/AMP engine with Ensembl NMD/splice guards, 7-population gnomAD GrpMax, and in-silico predictors. Discuss results with a certified genetic counselor before clinical decisions.
        </span>
      </div>
    </div>
  );
}
