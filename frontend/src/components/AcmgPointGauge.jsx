import { useState } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Scale } from 'lucide-react';
import { SpotlightCard, AnimatedNumber } from './MotionPrimitives';

const MIN_PTS = -10;
const MAX_PTS = 12;

function toPct(val) {
  const clamped = Math.max(MIN_PTS, Math.min(MAX_PTS, val));
  return ((clamped - MIN_PTS) / (MAX_PTS - MIN_PTS)) * 100;
}

const ZONES = [
  { label: 'Benign',   from: -10, to: -7, bg: '#ECFDF5', color: '#047857' },
  { label: 'L.Benign', from: -7,  to: -1, bg: '#F0FDF4', color: '#15803D' },
  { label: 'VUS',      from: -1,  to: 6,  bg: '#EFF6FF', color: '#1D4ED8' },
  { label: 'L.Path',   from: 6,   to: 10, bg: '#FFFBEB', color: '#B45309' },
  { label: 'Path.',    from: 10,  to: 12, bg: '#FEF2F2', color: '#B91C1C' },
];

export default function AcmgPointGauge({ acmg }) {
  const [selected, setSelected] = useState(null);

  if (!acmg || acmg.bayesian_points === undefined || acmg.bayesian_points === null) {
    return null;
  }

  const pts = acmg.bayesian_points;
  const posteriorPct = (acmg.bayesian_posterior ?? 0.1) * 100;
  const criteriaPoints = acmg.criteria_points || {};
  const entries = Object.entries(criteriaPoints);
  const markerPct = toPct(pts);

  const markerColor =
    pts >= 10 ? '#B91C1C' :
    pts >= 6  ? '#B45309' :
    pts <= -7 ? '#047857' :
    pts <= -1 ? '#059669' : '#1D4ED8';

  return (
    <SpotlightCard style={{ padding: '1.35rem 1.5rem' }}>
      {/* Header */}
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '1.15rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
          <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
            <Scale size={14} />
          </div>
          <div>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--ink-900)', letterSpacing: '-0.01em' }}>
              ClinGen Bayesian Point Gauge
            </div>
            <div style={{ fontSize: '0.71rem', color: 'var(--ink-500)' }}>
              Tavtigian point summation (-10 to +12 scale)
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem' }}>
          <span className="mono-num" style={{
            fontSize: '0.84rem',
            fontWeight: 700,
            color: markerColor,
            background: 'var(--bg-subtle)',
            border: '1px solid var(--border)',
            padding: '0.24rem 0.65rem',
            borderRadius: 8,
          }}>
            {pts >= 0 ? `+${pts}` : pts} pts
          </span>
          <span style={{
            fontSize: '0.78rem',
            color: 'var(--ink-600)',
            background: 'var(--bg-subtle)',
            border: '1px solid var(--border)',
            padding: '0.24rem 0.65rem',
            borderRadius: 8,
          }}>
            P(Path): <strong style={{ color: 'var(--ink-900)' }}><AnimatedNumber value={posteriorPct} decimals={1} suffix="%" /></strong>
          </span>
        </div>
      </div>

      {/* Horizontal segmented bar */}
      <div style={{ position: 'relative', marginBottom: '1.6rem', paddingTop: '0.45rem' }}>
        <div style={{
          display: 'flex',
          height: '26px',
          borderRadius: 8,
          overflow: 'hidden',
          border: '1px solid var(--border)',
        }}>
          {ZONES.map((z) => {
            const widthPct = ((z.to - z.from) / (MAX_PTS - MIN_PTS)) * 100;
            return (
              <div
                key={z.label}
                style={{
                  width: `${widthPct}%`,
                  background: z.bg,
                  color: z.color,
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '0.68rem',
                  fontWeight: 700,
                  borderRight: '1px solid rgba(15, 23, 42, 0.06)',
                }}
              >
                {z.label}
              </div>
            );
          })}
        </div>

        {/* Spring-animated cursor */}
        <motion.div
          initial={{ left: `${toPct(0)}%` }}
          animate={{ left: `${markerPct}%` }}
          transition={{ type: 'spring', stiffness: 180, damping: 22 }}
          style={{
            position: 'absolute',
            top: 0,
            transform: 'translateX(-50%)',
            pointerEvents: 'none',
          }}
        >
          <div style={{
            width: 14,
            height: 36,
            borderRadius: 5,
            background: markerColor,
            border: '2px solid #FFFFFF',
            boxShadow: '0 3px 10px rgba(15, 23, 42, 0.25)',
          }} />
        </motion.div>

        {/* Ticks */}
        <div className="mono-num" style={{ position: 'relative', height: 16, marginTop: 6, fontSize: '0.67rem', color: 'var(--ink-400)' }}>
          {[-10, -7, -1, 0, 6, 10, 12].map((tick) => (
            <span
              key={tick}
              style={{
                position: 'absolute',
                left: `${toPct(tick)}%`,
                transform: 'translateX(-50%)',
              }}
            >
              {tick > 0 ? `+${tick}` : tick}
            </span>
          ))}
        </div>
      </div>

      {/* Interactive criteria weight pills */}
      {entries.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', alignItems: 'center' }}>
          <span style={{ fontSize: '0.72rem', fontWeight: 600, color: 'var(--ink-500)', marginRight: '0.2rem' }}>
            Evidence weights:
          </span>
          {entries.map(([code, weight]) => {
            const isPos = weight > 0;
            const isSel = selected === code;
            return (
              <motion.button
                key={code}
                type="button"
                whileHover={{ y: -1 }}
                whileTap={{ scale: 0.97 }}
                onClick={() => setSelected(isSel ? null : code)}
                onMouseEnter={() => setSelected(code)}
                className="mono-num"
                style={{
                  cursor: 'pointer',
                  fontSize: '0.73rem',
                  fontWeight: 600,
                  padding: '0.24rem 0.6rem',
                  borderRadius: 999,
                  border: `1px solid ${isSel ? 'var(--ink-800)' : (isPos ? 'var(--path-border)' : 'var(--ben-border)')}`,
                  background: isPos ? 'var(--path-bg)' : 'var(--ben-bg)',
                  color: isPos ? 'var(--path-ink)' : 'var(--ben-ink)',
                }}
              >
                {code} {weight > 0 ? `+${weight}` : weight}
              </motion.button>
            );
          })}
        </div>
      )}

      <AnimatePresence mode="wait">
        {selected && acmg.criteria_details?.[selected] && (
          <motion.div
            key={selected}
            initial={{ opacity: 0, height: 0, marginTop: 0 }}
            animate={{ opacity: 1, height: 'auto', marginTop: 12 }}
            exit={{ opacity: 0, height: 0, marginTop: 0 }}
            transition={{ duration: 0.2 }}
            style={{ overflow: 'hidden' }}
          >
            <div style={{
              padding: '0.7rem 0.9rem',
              background: 'var(--bg-subtle)',
              border: '1px solid var(--border)',
              borderRadius: 'var(--r-sm)',
              fontSize: '0.8rem',
              color: 'var(--ink-700)',
              lineHeight: 1.55,
            }}>
              <strong className="mono" style={{ color: 'var(--ink-900)' }}>{selected}:</strong> {acmg.criteria_details[selected]}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </SpotlightCard>
  );
}
