import mascot from '../assets/assistant-mascot-base.png';
import { useEffect, useRef, useState } from 'react';

export default function AssistantPet({ open, onToggle }) {
  const petRef = useRef(null);
  const drag = useRef(null);
  const [dragging, setDragging] = useState(false);
  const [hintIndex, setHintIndex] = useState(0);
  const [showHint, setShowHint] = useState(false);
  const [hovering, setHovering] = useState(false);
  const [position, setPosition] = useState(() => {
    try {
      const saved = JSON.parse(window.localStorage.getItem('fantasycube:assistant-pet-position'));
      if (Number.isFinite(saved?.left) && Number.isFinite(saved?.top)) return saved;
    } catch { /* Use the default corner position. */ }
    return { left: Math.max(12, window.innerWidth - 142), top: Math.max(12, window.innerHeight - 150) };
  });

  const clampPosition = (left, top) => {
    const bounds = petRef.current?.getBoundingClientRect();
    const width = bounds?.width || 118;
    const height = bounds?.height || 132;
    return {
      left: Math.min(Math.max(8, left), Math.max(8, window.innerWidth - width - 8)),
      top: Math.min(Math.max(8, top), Math.max(8, window.innerHeight - height - 8)),
    };
  };

  useEffect(() => {
    const keepOnScreen = () => setPosition(current => clampPosition(current.left, current.top));
    keepOnScreen();
    window.addEventListener('resize', keepOnScreen);
    return () => window.removeEventListener('resize', keepOnScreen);
  }, []);

  useEffect(() => {
    let timer;
    let cancelled = false;
    const wait = milliseconds => new Promise(resolve => { timer = window.setTimeout(resolve, milliseconds); });
    const play = async () => {
      while (!cancelled) {
        setShowHint(true);
        await wait(3600);
        if (cancelled) break;
        setShowHint(false);
        await wait(hovering ? 1200 : 3200);
        if (cancelled) break;
        setHintIndex(current => (current + 1) % 2);
        if (!hovering) {
          setShowHint(true);
          await wait(3600);
          if (cancelled) break;
          setShowHint(false);
          await wait(10_000);
        }
      }
    };
    if (hovering) play();
    else timer = window.setTimeout(play, 10_000);
    return () => { cancelled = true; window.clearTimeout(timer); };
  }, [hovering]);

  const startDrag = event => {
    drag.current = { x: event.clientX, y: event.clientY, left: position.left, top: position.top, moved: false };
    event.currentTarget.setPointerCapture(event.pointerId);
  };
  const moveDrag = event => {
    if (!drag.current) return;
    const deltaX = event.clientX - drag.current.x;
    const deltaY = event.clientY - drag.current.y;
    if (Math.abs(deltaX) + Math.abs(deltaY) > 4) { drag.current.moved = true; setDragging(true); }
    const next = clampPosition(drag.current.left + deltaX, drag.current.top + deltaY);
    drag.current.position = next;
    setPosition(next);
  };
  const endDrag = event => {
    if (!drag.current) return;
    const { moved, position: finalPosition } = drag.current;
    if (event.currentTarget.hasPointerCapture?.(event.pointerId)) event.currentTarget.releasePointerCapture(event.pointerId);
    if (moved) {
      try { window.localStorage.setItem('fantasycube:assistant-pet-position', JSON.stringify(finalPosition || position)); } catch { /* Position persistence is optional. */ }
    } else {
      onToggle();
    }
    drag.current = null; setDragging(false);
  };
  const cancelDrag = () => { drag.current = null; setDragging(false); };

  return (
    <div ref={petRef} className={`assistant-pet ${open ? 'is-awake' : ''} ${dragging ? 'is-dragging' : ''} ${showHint || open ? 'is-hint' : ''}`} style={{ left: position.left, top: position.top }} role="button" tabIndex={0} aria-label={open ? '关闭方方 AI 助手' : '打开方方 AI 助手'} onKeyDown={event => { if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); onToggle(); } }} onPointerEnter={() => { setHovering(true); setShowHint(true); }} onPointerLeave={() => { setHovering(false); setShowHint(false); }} onPointerDown={startDrag} onPointerMove={moveDrag} onPointerUp={endDrag} onPointerCancel={cancelDrag}>
      <div className="assistant-pet__button">
        <span className="assistant-pet__bubble">{open ? '方方在听' : ['有问题？方方来帮你', '试试点击方方吧'][hintIndex]}</span>
        <span className="assistant-pet__aura" aria-hidden="true" />
        <span className="assistant-pet__sprite"><img src={mascot} alt="方方，FantasyCube AI 助手" /><b aria-hidden="true" /></span>
        <span className="assistant-pet__pixels" aria-hidden="true"><i /><i /><i /><i /><i /><i /><i /><i /></span>
        <span className="assistant-pet__shadow" aria-hidden="true" />
      </div>
    </div>
  );
}
