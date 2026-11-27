import { motion } from 'framer-motion';
import { Users } from 'lucide-react';
import { SpotlightCard } from './MotionPrimitives';

const POP_NAMES = {
  AFR: 'African / African American',
  AMR: 'Admixed American',
  ASJ: 'Ashkenazi Jewish',
  EAS: 'East Asian',
  FIN: 'Finnish',
  NFE: 'Non-Finnish European',
  SAS: 'South Asian',
};

const POP_ORDER = ['AFR', 'AMR', 'ASJ', 'EAS', 'FIN', 'NFE', 'SAS'];

export default function AncestryAfChart({ gnomad }) {
  if (!gnomad || !gnomad.populations || Object.keys(gnomad.populations).length === 0) {
    return null;
  }

  const pops = gnomad.populations;
  const grpmaxPop = gnomad.grpmax_pop;
  const grpmaxAf = gnomad.grpmax_af ?? 0;
  const maxVal = Math.max(0.0001, ...Object.values(pops));

  return (
    <SpotlightCard style={{ padding: '1.35rem 1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.6rem', marginBottom: '1rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
          <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
            <Users size={14} />
          </div>
          <div>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--ink-900)' }}>
              7-Ancestry gnomAD v4 Frequency Profile
            </div>
            <div style={{ fontSize: '0.71rem', color: 'var(--ink-500)' }}>
              GrpMax ancestry equity check for BA1/BS1
            </div>
          </div>
        </div>
        {grpmaxPop && (
          <span className="gg-pill gg-pill-lpath mono-num">
            GrpMax: {grpmaxPop} ({(grpmaxAf * 100).toFixed(4)}%)
          </span>
        )}
      </div>

      <div style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
        {POP_ORDER.map((code, idx) => {
          const af = pops[code] ?? 0;
          const isMax = code === grpmaxPop && af > 0;
          const pctWidth = af > 0 ? Math.max(3, (af / maxVal) * 100) : 0;

          const barColor = isMax
            ? (af > 0.05 ? '#059669' : af > 0.001 ? '#D97706' : '#0D9488')
            : '#94A3B8';

          return (
            <div key={code} style={{ display: 'grid', gridTemplateColumns: '175px 1fr 84px', alignItems: 'center', gap: '0.7rem', fontSize: '0.77rem' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', minWidth: 0 }}>
                <span className="mono" style={{
                  fontSize: '0.7rem',
                  fontWeight: 700,
                  padding: '0.12rem 0.38rem',
                  borderRadius: 5,
                  background: isMax ? 'var(--ink-900)' : 'var(--bg-subtle)',
                  color: isMax ? '#FFFFFF' : 'var(--ink-600)',
                  flexShrink: 0,
                }}>
                  {code}
                </span>
                <span style={{ color: isMax ? 'var(--ink-900)' : 'var(--ink-500)', fontWeight: isMax ? 600 : 400, whiteSpace: 'nowrap', overflow: 'hidden', textOverflow: 'ellipsis' }}>
                  {POP_NAMES[code]}
                </span>
              </div>

              <div style={{ height: 8, background: 'var(--bg-subtle)', borderRadius: 999, overflow: 'hidden', border: '1px solid var(--border)' }}>
                <motion.div
                  initial={{ width: 0 }}
                  animate={{ width: `${pctWidth}%` }}
                  transition={{ duration: 0.65, delay: idx * 0.04, ease: [0.22, 1, 0.36, 1] }}
                  style={{ height: '100%', borderRadius: 999, background: barColor }}
                />
              </div>

              <div className="mono-num" style={{ textAlign: 'right', fontSize: '0.74rem', fontWeight: isMax ? 700 : 400, color: isMax ? 'var(--ink-900)' : 'var(--ink-500)' }}>
                {(af * 100).toFixed(4)}%
              </div>
            </div>
          );
        })}
      </div>
    </SpotlightCard>
  );
}
