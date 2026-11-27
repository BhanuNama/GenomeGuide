import { useEffect, useRef, useState } from 'react';
import { motion } from 'framer-motion';

/**
 * SpotlightCard — Clean architectural card with subtle cursor-following radial luminance
 * Zero React re-renders on mousemove (updates CSS custom properties directly).
 */
export function SpotlightCard({ children, className = '', style = {}, delay = 0, hoverLift = false }) {
  const cardRef = useRef(null);

  const handleMouseMove = (e) => {
    const el = cardRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    el.style.setProperty('--mx', `${e.clientX - rect.left}px`);
    el.style.setProperty('--my', `${e.clientY - rect.top}px`);
  };

  return (
    <motion.div
      ref={cardRef}
      onMouseMove={handleMouseMove}
      initial={{ opacity: 0, y: 14 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ duration: 0.42, delay, ease: [0.22, 1, 0.36, 1] }}
      whileHover={hoverLift ? { y: -3 } : undefined}
      className={`spotlight-card ${className}`}
      style={style}
    >
      {children}
    </motion.div>
  );
}

/**
 * AnimatedNumber — Buttery 60fps cubic-out RAF number counter
 */
export function AnimatedNumber({ value, decimals = 0, prefix = '', suffix = '', duration = 700 }) {
  const [display, setDisplay] = useState(0);
  const target = Number(value) || 0;

  useEffect(() => {
    let rafId;
    const start = performance.now();
    const from = 0;

    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - t, 3);
      setDisplay(from + (target - from) * eased);
      if (t < 1) {
        rafId = requestAnimationFrame(tick);
      }
    };

    rafId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(rafId);
  }, [target, duration]);

  const formatted = decimals > 0 ? display.toFixed(decimals) : Math.round(display).toString();
  return (
    <span className="mono-num">
      {prefix}{formatted}{suffix}
    </span>
  );
}

/**
 * PulseBeacon — Clean live telemetry beacon dot
 */
export function PulseBeacon({ color = '#0D9488' }) {
  return (
    <span className="pulse-ring" style={{ color }}>
      <span className="pulse-ring-dot" />
    </span>
  );
}
