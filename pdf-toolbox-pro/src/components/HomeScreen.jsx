import { useEffect, useMemo, useState } from 'react';
import { ArrowRight, Clock3, LockKeyhole, MousePointer2, Sparkles, WandSparkles } from 'lucide-react';
import { CATS, TOOLS } from '../data/tools';
import { CatIcon, ToolIcon } from '../data/icons';
import ShowcaseCard from './ShowcaseCard';

const CATEGORY_ACCENTS = {
  页面编辑: '#7c3aed',
  水印标记: '#f59e0b',
  安全保护: '#ef4444',
  格式转换: '#10b981',
  压缩修复: '#06b6d4',
  提取分析: '#3b82f6',
  效率工具: '#84cc16',
};

const BACKGROUND_PARTICLES = [
  { x: '8%', y: '18%', size: '4px', duration: '17s', delay: '-3s', drift: '34px' },
  { x: '15%', y: '76%', size: '6px', duration: '23s', delay: '-12s', drift: '-22px' },
  { x: '24%', y: '42%', size: '3px', duration: '19s', delay: '-8s', drift: '18px' },
  { x: '34%', y: '87%', size: '5px', duration: '25s', delay: '-17s', drift: '42px' },
  { x: '43%', y: '25%', size: '4px', duration: '21s', delay: '-6s', drift: '-31px' },
  { x: '52%', y: '68%', size: '7px', duration: '28s', delay: '-20s', drift: '28px' },
  { x: '61%', y: '12%', size: '3px', duration: '18s', delay: '-11s', drift: '-18px' },
  { x: '69%', y: '81%', size: '5px', duration: '24s', delay: '-15s', drift: '37px' },
  { x: '76%', y: '36%', size: '4px', duration: '20s', delay: '-4s', drift: '-26px' },
  { x: '84%', y: '63%', size: '6px', duration: '27s', delay: '-19s', drift: '24px' },
  { x: '91%', y: '20%', size: '3px', duration: '22s', delay: '-9s', drift: '-35px' },
  { x: '95%', y: '88%', size: '5px', duration: '26s', delay: '-14s', drift: '19px' },
];

function ToolCard({ tool, onClick, order = 0 }) {
  const onPointerMove = event => {
    const card = event.currentTarget;
    const rect = card.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;
    const rx = ((y / rect.height) - 0.5) * -4;
    const ry = ((x / rect.width) - 0.5) * 5;
    card.style.setProperty('--spot-x', `${x}px`);
    card.style.setProperty('--spot-y', `${y}px`);
    card.style.setProperty('--tilt-x', `${rx}deg`);
    card.style.setProperty('--tilt-y', `${ry}deg`);
  };

  const resetTilt = event => {
    event.currentTarget.style.setProperty('--tilt-x', '0deg');
    event.currentTarget.style.setProperty('--tilt-y', '0deg');
  };

  return (
    <button
      className="tool-card"
      style={{ '--tool-accent': CATEGORY_ACCENTS[tool.cat] || 'var(--blue)', '--card-order': order }}
      onClick={onClick}
      onPointerMove={onPointerMove}
      onPointerLeave={resetTilt}
    >
      <span className="tool-card__spot" aria-hidden="true" />
      <span className="tool-card__topline" aria-hidden="true" />
      <span className="tool-card__icon">
        <ToolIcon id={tool.id} size={23} color="currentColor" />
      </span>
      <span className="tool-card__copy">
        <strong>{tool.name}</strong>
        <small>{tool.desc}</small>
      </span>
      <span className="tool-card__arrow"><ArrowRight size={16} /></span>
      {tool.async && <span className="tool-card__badge">后台任务</span>}
    </button>
  );
}

function RecentTools({ tools, onSelect }) {
  if (!tools.length) return null;
  return (
    <div className="recent-tools">
      <div className="recent-tools__title"><Clock3 size={14} /> 最近使用</div>
      <div className="recent-tools__list">
        {tools.map(tool => (
          <button key={tool.id} onClick={() => onSelect(tool)}>
            <span><ToolIcon id={tool.id} size={15} color="currentColor" /></span>
            {tool.name}
          </button>
        ))}
      </div>
    </div>
  );
}

export default function HomeScreen({ tools, recentTools = [], onSelect }) {
  const [ready, setReady] = useState(false);

  useEffect(() => {
    const frame = requestAnimationFrame(() => setReady(true));
    return () => cancelAnimationFrame(frame);
  }, []);

  const grouped = useMemo(() => {
    const value = {};
    tools.forEach(tool => {
      if (!value[tool.cat]) value[tool.cat] = [];
      value[tool.cat].push(tool);
    });
    return value;
  }, [tools]);

  const scrollToTools = () => document.getElementById('tool-gallery')?.scrollIntoView({ behavior: 'smooth' });
  const scrollToCategory = category => document.getElementById(`category-${category}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });

  return (
    <div className={`home-screen ${ready ? 'is-ready' : ''}`}>
      <div className="home-motion-bg" aria-hidden="true">
        <span className="home-motion-bg__grid" />
        <span className="home-motion-bg__aurora home-motion-bg__aurora--blue" />
        <span className="home-motion-bg__aurora home-motion-bg__aurora--violet" />
        <span className="home-motion-bg__aurora home-motion-bg__aurora--cyan" />
        <span className="home-motion-bg__beam home-motion-bg__beam--one" />
        <span className="home-motion-bg__beam home-motion-bg__beam--two" />
        <span className="home-motion-bg__orbit home-motion-bg__orbit--one" />
        <span className="home-motion-bg__orbit home-motion-bg__orbit--two" />
        <span className="home-motion-bg__scan" />
        <span className="home-motion-bg__particles">
          {BACKGROUND_PARTICLES.map((particle, index) => (
            <i
              key={index}
              style={{
                '--particle-x': particle.x,
                '--particle-y': particle.y,
                '--particle-size': particle.size,
                '--particle-duration': particle.duration,
                '--particle-delay': particle.delay,
                '--particle-drift': particle.drift,
              }}
            />
          ))}
        </span>
      </div>

      <header className="home-hero">
        <div className="home-hero__grid" aria-hidden="true" />
        <span className="home-orb home-orb--one" aria-hidden="true" />
        <span className="home-orb home-orb--two" aria-hidden="true" />
        <span className="home-orb home-orb--three" aria-hidden="true" />

        <div className="home-hero__content">
          <div className="home-hero__copy">
            <div className="home-kicker"><Sparkles size={14} /> FantasyCube 1.0.0 · Complete Edition</div>
            <h1>
              PDF 工作流，<br />
              <span>从复杂变得轻盈。</span>
            </h1>
            <p>编辑、转换、OCR、修复与自动化流水线，全部在本机完成。更快的反馈，更清晰的操作，更安心的数据边界。</p>

            <div className="home-hero__actions">
              <button className="fc-button fc-button--primary fc-button--large" onClick={scrollToTools}>
                <WandSparkles size={17} /> 探索全部工具 <ArrowRight size={16} />
              </button>
              <button className="fc-button fc-button--ghost fc-button--large" onClick={() => onSelect(TOOLS[0])}>
                <MousePointer2 size={17} /> 快速开始
              </button>
            </div>

            <div className="home-trust-row">
              <span><LockKeyhole size={14} /> 100% 本地处理</span>
              <span><Sparkles size={14} /> 27 个专业工具</span>
              <span><Clock3 size={14} /> 支持后台任务</span>
            </div>
          </div>
          <ShowcaseCard visible={ready} />
        </div>
      </header>

      <main id="tool-gallery" className="tool-gallery">
        <div className="tool-gallery__head">
          <div>
            <span className="section-eyebrow">TOOL LIBRARY</span>
            <h2>选择一个能力，立即开始</h2>
            <p>按场景组织的 PDF 工具集，也可以使用左侧搜索快速定位。</p>
          </div>
          <div className="category-pills" aria-label="工具分类">
            {CATS.map(category => grouped[category.id]?.length ? (
              <button key={category.id} onClick={() => scrollToCategory(category.id)}>
                <CatIcon cat={category.id} size={14} /> {category.id}
              </button>
            ) : null)}
          </div>
        </div>

        <RecentTools tools={recentTools} onSelect={onSelect} />

        {!tools.length && (
          <div className="home-empty-state">
            <span><MousePointer2 size={25} /></span>
            <h3>没有找到匹配工具</h3>
            <p>尝试换一个关键词，或者按 Esc 返回完整工具列表。</p>
          </div>
        )}

        {CATS.map((category, categoryIndex) => {
          const categoryTools = grouped[category.id];
          if (!categoryTools?.length) return null;
          return (
            <section
              id={`category-${category.id}`}
              className="tool-section"
              key={category.id}
              style={{ '--section-accent': CATEGORY_ACCENTS[category.id], '--section-order': categoryIndex }}
            >
              <div className="tool-section__head">
                <span className="tool-section__icon"><CatIcon cat={category.id} size={18} /></span>
                <div>
                  <h3>{category.id}</h3>
                  <span>{categoryTools.length} 个工具</span>
                </div>
                <span className="tool-section__line" />
              </div>
              <div className="tool-grid">
                {categoryTools.map((tool, index) => (
                  <ToolCard
                    key={tool.id}
                    tool={tool}
                    order={index}
                    onClick={() => onSelect(tool)}
                  />
                ))}
              </div>
            </section>
          );
        })}
      </main>

      <footer className="home-footer">
        <div>
          <strong>FantasyCube</strong>
          <span>Python + React · Local-first PDF workspace</span>
        </div>
        <a href="/api/docs" target="_blank" rel="noopener noreferrer">API 文档 <ArrowRight size={13} /></a>
      </footer>
    </div>
  );
}
