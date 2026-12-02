// Local stand-in for React Bits Pro "Staggered Text" (staggered-text-tw).
// Same core props (text, as, segmentBy, delay, duration, direction, blur), so it can be swapped
// for the Pro component once REACTBITS_LICENSE_KEY is configured.
import { useEffect, useRef, useState } from 'react';

const OFFSET = { top: 'translateY(-0.4em)', bottom: 'translateY(0.45em)', left: 'translateX(-0.4em)', right: 'translateX(0.4em)' };

export default function StaggeredText({
  text = '',
  as: Tag = 'p',
  className = '',
  segmentBy = 'words',
  delay = 80,
  duration = 0.6,
  direction = 'bottom',
  blur = true,
  threshold = 0.1,
  onAnimationComplete,
}) {
  const ref = useRef(null);
  const [shown, setShown] = useState(false);

  useEffect(() => {
    const el = ref.current;
    if (!el) return undefined;
    const io = new IntersectionObserver(([entry]) => entry.isIntersecting && setShown(true), { threshold });
    io.observe(el);
    return () => io.disconnect();
  }, [threshold]);

  const parts = segmentBy === 'chars' ? [...text] : segmentBy === 'lines' ? text.split('\n') : text.split(/(\s+)/);
  let index = 0;

  useEffect(() => {
    if (!shown || !onAnimationComplete) return undefined;
    const t = setTimeout(onAnimationComplete, index * delay + duration * 1000);
    return () => clearTimeout(t);
  }, [shown]); // eslint-disable-line react-hooks/exhaustive-deps

  return (
    <Tag ref={ref} className={className} aria-label={text}>
      {parts.map((part, i) => {
        if (/^\s+$/.test(part)) return <span key={i}>{part}</span>;
        const d = index++ * delay;
        return (
          <span
            key={i}
            aria-hidden="true"
            style={{
              display: segmentBy === 'lines' ? 'block' : 'inline-block',
              whiteSpace: 'pre',
              opacity: shown ? 1 : 0,
              transform: shown ? 'none' : OFFSET[direction],
              filter: shown || !blur ? 'none' : 'blur(6px)',
              transition: `opacity ${duration}s cubic-bezier(.2,.7,.2,1) ${d}ms, transform ${duration}s cubic-bezier(.2,.7,.2,1) ${d}ms, filter ${duration}s ease ${d}ms`,
            }}
          >
            {part}
          </span>
        );
      })}
    </Tag>
  );
}
