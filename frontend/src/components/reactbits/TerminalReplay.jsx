// Local stand-in for React Bits Pro "Terminal Replay" (terminal-replay-tw).
// Accepts the same script format: { type: 'command' | 'output' | 'spinner' | 'pause' | 'clear', ... }
// and inline tags [success] [error] [warning] [info] [accent] [muted] [dim] [bold].
import { forwardRef, useEffect, useImperativeHandle, useRef, useState } from 'react';

const TAG_CLASS = {
  success: 'text-[#0b4f5c]', error: 'text-[#c25a1c]', warning: 'text-[#b8701a]', info: 'text-[#00809a]',
  accent: 'text-[#00809a]', muted: 'text-[#7f8a95]', dim: 'text-[#9aa3ad]', bold: 'font-semibold',
};

function Rich({ text }) {
  const out = [];
  const re = /\[(\w+)\]([\s\S]*?)\[\/\1\]/g;
  let last = 0;
  let m;
  while ((m = re.exec(text))) {
    if (m.index > last) out.push(text.slice(last, m.index));
    out.push(<span key={m.index} className={TAG_CLASS[m[1]] ?? ''}>{m[2]}</span>);
    last = re.lastIndex;
  }
  if (last < text.length) out.push(text.slice(last));
  return <>{out}</>;
}

const TerminalReplay = forwardRef(function TerminalReplay(
  {
    script = [],
    title = '',
    prompt = '>',
    chrome = 'window',
    height = 360,
    typingSpeed = 26,
    variance = 0.5,
    lineDelay = 70,
    startDelay = 400,
    loop = false,
    autoplay = true,
    fontSize = 13,
    lineHeight = 1.7,
    className = '',
    style,
    onComplete,
  },
  ref,
) {
  const [lines, setLines] = useState([]);
  const [typing, setTyping] = useState(null);
  const [run, setRun] = useState(autoplay ? 1 : 0);
  const bodyRef = useRef(null);
  const skipRef = useRef(false);

  useImperativeHandle(ref, () => ({
    restart: () => setRun(r => r + 1),
    play: () => setRun(r => r || 1),
    skip: () => { skipRef.current = true; },
    pause: () => {},
  }));

  useEffect(() => {
    if (!run) return undefined;
    let cancelled = false;
    skipRef.current = false;
    const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    const wait = ms => new Promise(r => setTimeout(r, skipRef.current || reduce ? 0 : ms));
    setLines([]);
    setTyping(null);

    (async () => {
      await wait(startDelay);
      for (const step of script) {
        if (cancelled) return;
        if (step.type === 'command') {
          for (let i = 1; i <= step.text.length; i++) {
            if (cancelled) return;
            setTyping(step.text.slice(0, i));
            const jitter = 1 + (Math.random() - 0.5) * variance;
            await wait((1000 / typingSpeed) * jitter);
          }
          setTyping(null);
          setLines(l => [...l, { kind: 'command', text: step.text }]);
          await wait(lineDelay * 2);
        } else if (step.type === 'output') {
          await wait(step.delay ?? 0);
          for (const line of step.lines) {
            if (cancelled) return;
            setLines(l => [...l, { kind: 'output', text: line }]);
            await wait(lineDelay);
          }
        } else if (step.type === 'spinner') {
          setLines(l => [...l, { kind: 'output', text: `[muted]… ${step.text}[/muted]` }]);
          await wait(step.duration ?? 800);
          setLines(l => [...l.slice(0, -1), { kind: 'output', text: step.done ?? `[success]✓[/success] ${step.text}` }]);
        } else if (step.type === 'pause') {
          await wait(step.duration ?? 600);
        } else if (step.type === 'clear') {
          setLines([]);
        }
      }
      if (cancelled) return;
      onComplete?.();
      if (loop) setTimeout(() => !cancelled && setRun(r => r + 1), 3200);
    })();
    return () => { cancelled = true; };
  }, [run, script]); // eslint-disable-line react-hooks/exhaustive-deps

  useEffect(() => {
    const el = bodyRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [lines, typing]);

  return (
    <div
      className={`overflow-hidden rounded-xl border border-[#dfe3e8] bg-[#fbfcfd] ${className}`}
      style={style}
    >
      {chrome === 'window' && (
        <div className="flex items-center gap-2 px-3.5 h-9 border-b border-[#e8ebef] bg-white">
          <span className="flex gap-1.5" aria-hidden="true">
            <i className="block size-2.5 rounded-full bg-[#d9dde2]" />
            <i className="block size-2.5 rounded-full bg-[#d9dde2]" />
            <i className="block size-2.5 rounded-full bg-[#d9dde2]" />
          </span>
          <span className="flex-1 text-center text-[12px] text-[#7f8a95] font-mono truncate">{title}</span>
          <span className="w-10" />
        </div>
      )}
      <div
        ref={bodyRef}
        className="overflow-auto px-4 py-3 font-mono text-[#26313c]"
        style={{ height, fontSize, lineHeight }}
        role="log"
        aria-live="polite"
      >
        {lines.map((l, i) => (
          <div key={i} className="whitespace-pre-wrap break-words">
            {l.kind === 'command' ? (
              <><span className="text-[#00809a] select-none">{prompt} </span>{l.text}</>
            ) : (
              <Rich text={l.text} />
            )}
          </div>
        ))}
        {typing !== null && (
          <div className="whitespace-pre-wrap break-words">
            <span className="text-[#00809a] select-none">{prompt} </span>{typing}
            <span className="inline-block w-[0.55em] h-[1.1em] align-[-0.2em] bg-[#26313c] ml-px" style={{ animation: 'blink 1s steps(1) infinite' }} />
          </div>
        )}
      </div>
    </div>
  );
});

export default TerminalReplay;
