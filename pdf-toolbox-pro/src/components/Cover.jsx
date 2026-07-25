import { useEffect, useRef, useState } from 'react';
import { ArrowRight, FileText, ShieldCheck } from 'lucide-react';
import BrandLogo from './BrandLogo';

export default function Cover({ onEnter, leaving }) {
  const [ready, setReady] = useState(false);
  const rootRef = useRef(null);

  useEffect(() => {
    const timer = window.setTimeout(() => setReady(true), 60);
    return () => {
      window.clearTimeout(timer);
    };
  }, []);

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
      <div className="cover-particles" aria-hidden="true">
        {Array.from({ length: 16 }, (_, index) => <i key={index} />)}
      </div>
      <div className="cover-paper-stack" aria-hidden="true">
        <span className="cover-paper cover-paper--back" />
        <span className="cover-paper cover-paper--middle" />
        <span className="cover-paper cover-paper--front"><FileText size={54} /></span>
      </div>

      <main className="cover-content">
        <div className="cover-logo-wrap">
          <span className="cover-logo-ring cover-logo-ring--one" />
          <span className="cover-logo-ring cover-logo-ring--two" />
          <BrandLogo size={92} animated className="cover-brand-logo" />
        </div>
        <h1>Fantasy<span>Cube</span></h1>
        <p>目标是成为万能的工具箱</p>
        <div className="cover-proof" aria-label="产品特点">
          <span><ShieldCheck size={14} /> 会话隔离</span>
          <span>本地选择文件</span>
          <span>处理后直接下载</span>
        </div>
        <button className="cover-enter" onClick={onEnter}>
          <span>进入工作台</span><ArrowRight size={18} />
          <i aria-hidden="true" />
        </button>
      </main>

      <footer className="cover-footer"><span>FantasyCube</span><i /> PDF utility studio</footer>
    </div>
  );
}
