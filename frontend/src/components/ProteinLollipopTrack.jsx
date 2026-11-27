import { useState } from 'react';
import { motion } from 'framer-motion';
import { Dna, ExternalLink } from 'lucide-react';
import { SpotlightCard } from './MotionPrimitives';

const DOMAIN_PALETTE = [
  '#0D9488',
  '#2563EB',
  '#D97706',
  '#475569',
  '#059669',
];

export default function ProteinLollipopTrack({ acmg, parsed }) {
  const pd = acmg?.protein_domains;
  const [activeDomain, setActiveDomain] = useState(null);

  if (!pd || (!pd.domains?.length && !pd.protein_length)) {
    return null;
  }

  const length = pd.protein_length || Math.max(500, ...(pd.domains || []).map((d) => d.end || 0), (pd.protein_pos || 0) + 50);
  const domains = pd.domains || [];
  const mutPos = pd.protein_pos;

  const width = 720;
  const padX = 40;
  const usableW = width - padX * 2;
  const trackY = 66;
  const toX = (aa) => padX + (Math.max(0, Math.min(length, aa)) / length) * usableW;

  const isPath = (acmg?.classification || '').toLowerCase().includes('pathogenic');
  const isBen = (acmg?.classification || '').toLowerCase().includes('benign');
  const pinColor = isPath ? '#DC2626' : isBen ? '#059669' : '#2563EB';

  return (
    <SpotlightCard style={{ padding: '1.35rem 1.5rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '0.6rem', marginBottom: '0.8rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem' }}>
          <div style={{ width: 28, height: 28, borderRadius: 8, background: 'var(--accent-soft)', border: '1px solid var(--accent-border)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--accent-hover)' }}>
            <Dna size={14} />
          </div>
          <div>
            <div style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--ink-900)' }}>
              UniProt Protein Domain Lollipop Track
            </div>
            <div style={{ fontSize: '0.71rem', color: 'var(--ink-500)' }}>
              {parsed?.gene || 'Gene'} · {length} amino acids
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '0.45rem' }}>
          {pd.uniprot_id && (
            <a
              href={`https://www.uniprot.org/uniprotkb/${pd.uniprot_id}/entry`}
              target="_blank"
              rel="noopener noreferrer"
              className="gg-pill gg-pill-neutral mono"
            >
              {pd.uniprot_id} <ExternalLink size={10} />
            </a>
          )}
          {pd.matched_domain && (
            <span className="gg-pill gg-pill-lpath">
              PM1 Hotspot: {pd.matched_domain}
            </span>
          )}
        </div>
      </div>

      <div style={{ overflowX: 'auto', background: 'var(--bg-canvas)', border: '1px solid var(--border)', borderRadius: 'var(--r-sm)', padding: '0.5rem 0.25rem' }}>
        <svg viewBox={`0 0 ${width} 110`} style={{ width: '100%', minWidth: '480px', height: 'auto', display: 'block' }}>
          <text x={padX - 8} y={trackY + 4} textAnchor="end" fontSize="10" fontFamily="JetBrains Mono, monospace" fill="#64748B">
            N
          </text>
          <text x={width - padX + 8} y={trackY + 4} textAnchor="start" fontSize="10" fontFamily="JetBrains Mono, monospace" fill="#64748B">
            {length}aa
          </text>

          <rect
            x={padX}
            y={trackY - 4}
            width={usableW}
            height={8}
            rx={4}
            fill="#E2E8F0"
          />

          {domains.map((dom, idx) => {
            const x1 = toX(dom.start);
            const x2 = toX(dom.end);
            const w = Math.max(6, x2 - x1);
            const fill = DOMAIN_PALETTE[idx % DOMAIN_PALETTE.length];
            const isSel = activeDomain?.name === dom.name && activeDomain?.start === dom.start;

            return (
              <g
                key={`${dom.name}-${dom.start}-${idx}`}
                style={{ cursor: 'pointer' }}
                onMouseEnter={() => setActiveDomain(dom)}
                onMouseLeave={() => setActiveDomain(null)}
              >
                <rect
                  x={x1}
                  y={trackY - 10}
                  width={w}
                  height={20}
                  rx={4}
                  fill={fill}
                  opacity={isSel ? 1 : 0.88}
                  stroke={isSel ? '#0F172A' : '#FFFFFF'}
                  strokeWidth={isSel ? 1.5 : 1}
                />
                {w > 52 && (
                  <text
                    x={x1 + w / 2}
                    y={trackY + 3.5}
                    textAnchor="middle"
                    fontSize="9"
                    fontWeight="600"
                    fill="#FFFFFF"
                  >
                    {dom.name.length > 15 ? `${dom.name.slice(0, 13)}…` : dom.name}
                  </text>
                )}
              </g>
            );
          })}

          {mutPos && (
            <motion.g
              initial={{ opacity: 0, y: -10 }}
              animate={{ opacity: 1, y: 0 }}
              transition={{ type: 'spring', stiffness: 260, damping: 20, delay: 0.15 }}
            >
              <line x1={toX(mutPos)} y1={trackY - 10} x2={toX(mutPos)} y2={25} stroke={pinColor} strokeWidth={2} />
              <circle cx={toX(mutPos)} cy={20} r={6.5} fill={pinColor} stroke="#FFFFFF" strokeWidth={2} />
              <text
                x={toX(mutPos)}
                y={10}
                textAnchor="middle"
                fontSize="10"
                fontWeight="700"
                fontFamily="JetBrains Mono, monospace"
                fill={pinColor}
              >
                {parsed?.hgvs_p || `aa ${mutPos}`}
              </text>
            </motion.g>
          )}
        </svg>
      </div>

      <div style={{ marginTop: '0.55rem', fontSize: '0.75rem', color: 'var(--ink-500)', minHeight: '1.2rem' }}>
        {activeDomain ? (
          <span>
            <strong style={{ color: 'var(--ink-900)' }}>{activeDomain.name}</strong> ({activeDomain.type}) · residues{' '}
            <span className="mono-num">{activeDomain.start}–{activeDomain.end}</span>
          </span>
        ) : (
          <span>
            Hover any domain block to inspect amino-acid coordinates.
            {mutPos ? ` Mutation pin located at residue ${mutPos}.` : ''}
          </span>
        )}
      </div>
    </SpotlightCard>
  );
}
