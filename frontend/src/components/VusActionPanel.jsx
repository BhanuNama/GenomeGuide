import { Compass, ArrowUpRight, ArrowDownRight } from 'lucide-react';
import { SpotlightCard } from './MotionPrimitives';

export default function VusActionPanel({ acmg }) {
  const paths = acmg?.vus_resolution_paths;
  if (!paths || paths.length === 0) {
    return null;
  }

  return (
    <SpotlightCard style={{ padding: '1.35rem 1.5rem', borderColor: 'var(--vus-border)' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.6rem', marginBottom: '0.85rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
          <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--vus-bg)', border: '1px solid var(--vus-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--vus-ink)' }}>
            <Compass size={15} />
          </div>
          <div>
            <div style={{ fontSize: '0.8rem', fontWeight: 700, color: 'var(--ink-900)' }}>
              Counterfactual VUS Resolution Checklist
            </div>
            <div style={{ fontSize: '0.72rem', color: 'var(--ink-500)' }}>
              Minimal clinical/lab evidence needed to move from{' '}
              <span className="mono-num" style={{ fontWeight: 600, color: 'var(--ink-800)' }}>
                {acmg.bayesian_points >= 0 ? `+${acmg.bayesian_points}` : acmg.bayesian_points} pts
              </span>
            </div>
          </div>
        </div>
        <span className="gg-pill gg-pill-vus">Zero-LLM Gap Solver</span>
      </div>

      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '1rem' }}>
        {paths.map((path, idx) => {
          const isPath = path.direction === 'pathogenic';
          return (
            <div
              key={idx}
              style={{
                background: 'var(--bg-canvas)',
                border: `1px solid ${isPath ? 'var(--lpath-border)' : 'var(--ben-border)'}`,
                borderRadius: 'var(--r-sm)',
                padding: '0.95rem 1.1rem',
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '0.6rem' }}>
                <span style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '0.35rem',
                  fontWeight: 700,
                  fontSize: '0.82rem',
                  color: isPath ? 'var(--lpath-ink)' : 'var(--ben-ink)',
                }}>
                  {isPath ? <ArrowUpRight size={15} /> : <ArrowDownRight size={15} />}
                  To reach {path.target}
                </span>
                <span className={`gg-pill mono-num ${isPath ? 'gg-pill-lpath' : 'gg-pill-ben'}`}>
                  {path.points_needed > 0 ? `+${path.points_needed}` : path.points_needed} pts
                </span>
              </div>

              <ul style={{ margin: 0, paddingLeft: '1.1rem', fontSize: '0.8rem', color: 'var(--ink-700)', lineHeight: 1.6 }}>
                {(path.options || []).map((opt, oi) => (
                  <li key={oi} style={{ marginBottom: '0.28rem' }}>{opt}</li>
                ))}
              </ul>
            </div>
          );
        })}
      </div>
    </SpotlightCard>
  );
}
