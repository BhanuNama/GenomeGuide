import { useState } from 'react';
import { motion } from 'framer-motion';
import { Layers, Loader2, Upload, AlertTriangle, ArrowUpRight, Sparkles } from 'lucide-react';
import { triageBatchVariants } from '../api/genomeguide';
import { SpotlightCard } from './MotionPrimitives';

const SAMPLE_BATCH = [
  'BRCA1 c.68_69delAG',
  'NM_007294.4(BRCA1):c.5152+6del',
  'CFTR c.1521_1523delCTT',
  'BRCA1 c.3306T>A',
  'BRCA1 c.1314G>A',
].join('\n');

function getTierPillClass(tier) {
  const t = (tier || '').toLowerCase();
  if (t === 'pathogenic') return 'gg-pill-path';
  if (t === 'likely pathogenic') return 'gg-pill-lpath';
  if (t === 'hot vus') return 'gg-pill-hvus';
  if (t === 'vus') return 'gg-pill-vus';
  if (t === 'likely benign' || t === 'benign') return 'gg-pill-ben';
  return 'gg-pill-neutral';
}

export default function BatchVcfTriage({ onSelectVariant }) {
  const [rawText, setRawText] = useState(SAMPLE_BATCH);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [data, setData] = useState(null);
  const [tierFilter, setTierFilter] = useState('All');

  const lines = rawText
    .split('\n')
    .map((l) => l.trim())
    .filter((l) => l && !l.startsWith('#'));

  const handleFileUpload = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = (ev) => {
      const content = String(ev.target?.result || '');
      const filtered = content
        .split('\n')
        .map((l) => l.trim())
        .filter((l) => l && !l.startsWith('#'))
        .slice(0, 25);
      setRawText(filtered.join('\n'));
    };
    reader.readAsText(file);
  };

  const handleRunTriage = async (e) => {
    e.preventDefault();
    if (lines.length === 0) return;
    if (lines.length > 25) {
      setError('Maximum 25 variants allowed per batch triage.');
      return;
    }

    setLoading(true);
    setError(null);
    setTierFilter('All');
    try {
      const res = await triageBatchVariants(lines);
      setData(res);
    } catch (err) {
      setError(err.message || 'Batch triage failed');
    } finally {
      setLoading(false);
    }
  };

  const filteredRows = (data?.results || []).filter((r) => {
    if (tierFilter === 'All') return true;
    if (tierFilter === 'Benign/LB') return r.triage_tier === 'Benign' || r.triage_tier === 'Likely Benign';
    return r.triage_tier === tierFilter;
  });

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1.25rem' }}>
      <SpotlightCard style={{ padding: '1.4rem 1.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.7rem' }}>
            <div style={{ width: 34, height: 34, borderRadius: 9, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
              <Layers size={17} />
            </div>
            <div>
              <div style={{ fontWeight: 700, fontSize: '0.95rem', color: 'var(--ink-900)' }}>Batch VCF / HGVS Clinical Triage</div>
              <div style={{ fontSize: '0.78rem', color: 'var(--ink-500)' }}>
                Paste up to 25 <code>.vcf</code> lines (<code>chr pos id ref alt</code>) or HGVS notations for deterministic priority ranking
              </div>
            </div>
          </div>

          <label className="gg-btn gg-btn-outline" style={{ padding: '0.45rem 0.9rem', fontSize: '0.8rem', cursor: 'pointer' }}>
            <Upload size={14} /> Upload .vcf
            <input type="file" accept=".vcf,.txt,.tsv" onChange={handleFileUpload} style={{ display: 'none' }} />
          </label>
        </div>

        <form onSubmit={handleRunTriage}>
          <textarea
            value={rawText}
            onChange={(e) => setRawText(e.target.value)}
            rows={6}
            placeholder={'BRCA1 c.68_69delAG\n17 43094464 . G A\nNM_007294.4(BRCA1):c.5152+6del'}
            spellCheck={false}
            className="mono"
            style={{
              width: '100%',
              fontSize: '0.82rem',
              padding: '0.9rem 1rem',
              borderRadius: 'var(--r-sm)',
              border: '1px solid var(--border-strong)',
              background: 'var(--bg-canvas)',
              color: 'var(--ink-900)',
              resize: 'vertical',
              lineHeight: 1.65,
              outline: 'none',
            }}
          />

          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginTop: '0.9rem', flexWrap: 'wrap', gap: '0.75rem' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.7rem', fontSize: '0.78rem', color: 'var(--ink-500)' }}>
              <span className="mono-num" style={{ fontWeight: 600 }}>{lines.length} / 25 queued</span>
              <button
                type="button"
                className="gg-chip"
                onClick={() => setRawText(SAMPLE_BATCH)}
              >
                <Sparkles size={12} /> 5-Variant Clinical Demo
              </button>
            </div>

            <button
              type="submit"
              className="gg-btn gg-btn-accent"
              disabled={loading || lines.length === 0 || lines.length > 25}
            >
              {loading ? <><Loader2 size={15} className="spinning" /> Triaging Batch...</> : <><Layers size={15} /> Run Priority Triage</>}
            </button>
          </div>
        </form>

        {error && (
          <div style={{ marginTop: '0.9rem', padding: '0.75rem 0.95rem', background: 'var(--path-bg)', border: '1px solid var(--path-border)', borderRadius: 'var(--r-sm)', fontSize: '0.82rem', color: 'var(--path-ink)', display: 'flex', gap: '0.5rem', alignItems: 'center' }}>
            <AlertTriangle size={15} /> {error}
          </div>
        )}
      </SpotlightCard>

      {data && (
        <motion.div initial={{ opacity: 0, y: 12 }} animate={{ opacity: 1, y: 0 }} className="gg-card" style={{ padding: '1.4rem 1.5rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1rem' }}>
            <div>
              <h4 style={{ fontSize: '0.95rem' }}>Ranked Clinical Triage Queue ({data.total} variants)</h4>
              <div className="mono-num" style={{ fontSize: '0.75rem', color: 'var(--ink-500)', marginTop: 2 }}>
                Completed in {data.latency_ms} ms · ClinGen Bayesian scoring
              </div>
            </div>

            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem' }}>
              {[
                { key: 'All', label: `All (${data.total})` },
                { key: 'Pathogenic', label: `Pathogenic (${data.summary?.pathogenic || 0})` },
                { key: 'Likely Pathogenic', label: `Likely Path (${data.summary?.likely_pathogenic || 0})` },
                { key: 'Hot VUS', label: `Hot VUS (${data.summary?.hot_vus || 0})` },
                { key: 'VUS', label: `VUS (${data.summary?.vus || 0})` },
                { key: 'Benign/LB', label: `Benign/LB (${(data.summary?.benign || 0) + (data.summary?.likely_benign || 0)})` },
              ].map((tab) => {
                const active = tierFilter === tab.key;
                return (
                  <button
                    key={tab.key}
                    type="button"
                    onClick={() => setTierFilter(tab.key)}
                    className="gg-chip"
                    style={{
                      background: active ? 'var(--ink-900)' : 'var(--bg-subtle)',
                      color: active ? '#FFFFFF' : 'var(--ink-700)',
                      borderColor: active ? 'var(--ink-900)' : 'var(--border)',
                    }}
                  >
                    {tab.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div style={{ overflowX: 'auto' }}>
            <table className="gg-table">
              <thead>
                <tr>
                  <th>Rank</th>
                  <th>Gene &amp; Variant</th>
                  <th>Tier</th>
                  <th style={{ textAlign: 'center' }}>Points</th>
                  <th style={{ textAlign: 'center' }}>Posterior</th>
                  <th>ACMG Criteria</th>
                  <th>GrpMax AF</th>
                  <th style={{ textAlign: 'right' }}>Action</th>
                </tr>
              </thead>
              <tbody>
                {filteredRows.map((row, idx) => (
                  <tr key={idx}>
                    <td className="mono-num" style={{ color: 'var(--ink-400)', fontWeight: 600 }}>#{idx + 1}</td>
                    <td>
                      <div style={{ fontWeight: 700, color: 'var(--ink-900)' }}>{row.gene}</div>
                      <div className="mono" style={{ fontSize: '0.74rem', color: 'var(--ink-500)' }}>{row.hgvs_c}</div>
                    </td>
                    <td>
                      <span className={`gg-pill ${getTierPillClass(row.triage_tier)}`}>{row.triage_tier}</span>
                    </td>
                    <td className="mono-num" style={{ textAlign: 'center', fontWeight: 700, color: 'var(--ink-900)' }}>
                      {row.bayesian_points >= 0 ? `+${row.bayesian_points}` : row.bayesian_points}
                    </td>
                    <td className="mono-num" style={{ textAlign: 'center' }}>
                      {((row.bayesian_posterior || 0) * 100).toFixed(1)}%
                    </td>
                    <td>
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.25rem' }}>
                        {(row.triggered_criteria || []).map((c) => (
                          <span key={c} className="gg-pill gg-pill-neutral mono" style={{ fontSize: '0.67rem', padding: '0.12rem 0.45rem' }}>
                            {c}
                          </span>
                        ))}
                      </div>
                    </td>
                    <td className="mono-num" style={{ fontSize: '0.75rem' }}>
                      {row.grpmax_af != null
                        ? `${(row.grpmax_af * 100).toFixed(3)}%${row.grpmax_pop ? ` (${row.grpmax_pop})` : ''}`
                        : (row.gnomad_af != null ? `${(row.gnomad_af * 100).toFixed(3)}%` : 'Absent')}
                    </td>
                    <td style={{ textAlign: 'right' }}>
                      {onSelectVariant && row.gene !== '—' && (
                        <button
                          type="button"
                          className="gg-chip"
                          onClick={() => onSelectVariant(`${row.gene} ${row.hgvs_c}`)}
                        >
                          Deep Report <ArrowUpRight size={12} />
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </motion.div>
      )}
    </div>
  );
}
