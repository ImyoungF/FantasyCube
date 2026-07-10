import { useEffect, useRef, useState } from 'react';
import { ArrowRight, ShieldCheck } from 'lucide-react';
import BrandLogo from './BrandLogo';

export default function Cover({ onEnter, leaving }) {
  const [ready, setReady] = useState(false);
  const rootRef = useRef(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setReady(true), 60);
    const onKeyDown = event => {
      if (event.key === 'Enter' && !leaving) onEnter();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => {
      window.clearTimeout(timer);
      window.removeEventListener('keydown', onKeyDown);
    };
  }, [leaving, onEnter]);

  useEffect(() => {
    const root = rootRef.current;
    if (!root) return undefined;
    let frame = 0;
    const move = event => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const rect = root.getBoundingClientRect();
        root.style.setProperty('--cover-x', `${event.clientX - rect.left}px`);
        root.style.setProperty('--cover-y', `${event.clientY - rect.top}px`);
        root.style.setProperty('--cover-rx', `${((event.clientY / rect.height) - 0.5) * -2.5}deg`);
        root.style.setProperty('--cover-ry', `${((event.clientX / rect.width) - 0.5) * 3}deg`);
      });
    };
    root.addEventListener('pointermove', move, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      root.removeEventListener('pointermove', move);
    };
  }, []);

  return (
    <div ref={rootRef} className={`cover-screen ${ready ? 'is-ready' : ''} ${leaving ? 'is-leaving' : ''}`}>
      <div className="cover-screen__grid" aria-hidden="true" />
      <div className="cover-screen__pointer" aria-hidden="true" />
      <span className="cover-aurora cover-aurora--one" aria-hidden="true" />
      <span className="cover-aurora cover-aurora--two" aria-hidden="true" />
      <div className="cover-orbit cover-orbit--one" aria-hidden="true"><i /><i /></div>

      <main className="cover-content">
        <div className="cover-logo-wrap">
          <span className="cover-logo-ring cover-logo-ring--one" />
          <span className="cover-logo-ring cover-logo-ring--two" />
          <BrandLogo size={92} animated className="cover-brand-logo" />
        </div>
        <h1>Fantasy<span>Cube</span></h1>
        <p>目标是成为万能的工具箱</p>
        <button className="cover-enter" onClick={onEnter}>
          <span>进入工作台</span><ArrowRight size={18} />
          <i aria-hidden="true" />
        </button>
        <div className="cover-key-hint"><ShieldCheck size={13} /> 会话隔离 · <kbd>Enter</kbd> 开始</div>
      </main>

      <footer className="cover-footer">FantasyCube 1.0.0</footer>
    </div>
  );
}
