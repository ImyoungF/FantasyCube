import { Activity, CheckCircle2, FileText, ScanText, ShieldCheck } from 'lucide-react';
import CountUp from './CountUp';
import BrandLogo from './BrandLogo';

export default function ShowcaseCard({ visible }) {
  const onPointerMove = event => {
    const card = event.currentTarget;
    const rect = card.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    card.style.setProperty('--showcase-x', `${x}px`);
    card.style.setProperty('--showcase-y', `${y}px`);
    card.style.setProperty('--showcase-rx', `${((y / rect.height) - 0.5) * -6}deg`);
    card.style.setProperty('--showcase-ry', `${((x / rect.width) - 0.5) * 7}deg`);
  };

  const reset = event => {
    event.currentTarget.style.setProperty('--showcase-rx', '0deg');
    event.currentTarget.style.setProperty('--showcase-ry', '0deg');
  };

  return (
    <div className={`showcase-wrap ${visible ? 'is-visible' : ''}`}>
      <div className="showcase-card" onPointerMove={onPointerMove} onPointerLeave={reset}>
        <span className="showcase-card__glow" aria-hidden="true" />
        <div className="showcase-card__header">
          <BrandLogo size={40} className="showcase-card__logo" />
          <div>
            <strong>Workspace overview</strong>
            <small><i /> 系统就绪 · 本地运行</small>
          </div>
          <span className="showcase-card__live"><Activity size={14} /> LIVE</span>
        </div>

        <div className="showcase-card__preview">
          <div className="showcase-document">
            <span className="showcase-document__fold" />
            <FileText size={32} />
            <i /><i /><i />
          </div>
          <div className="showcase-flow">
            <span /><span /><span />
          </div>
          <div className="showcase-result"><CheckCircle2 size={28} /><small>完成</small></div>
        </div>

        <div className="showcase-stats">
          <div><strong>{visible ? <CountUp end={23} duration={1200} /> : 23}</strong><span>工具</span></div>
          <div><strong>{visible ? <CountUp end={7} duration={1000} /> : 7}</strong><span>分类</span></div>
          <div><strong>{visible ? <CountUp end={100} suffix="%" duration={1400} /> : '100%'}</strong><span>本地</span></div>
        </div>

        <div className="showcase-card__chips">
          <span><ScanText size={13} /> OCR</span>
          <span><ShieldCheck size={13} /> 隐私保护</span>
          <span><Activity size={13} /> 后台任务</span>
        </div>
      </div>
    </div>
  );
}
