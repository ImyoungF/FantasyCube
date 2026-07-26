import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import Cover from './components/Cover';
import Sidebar from './components/Sidebar';
import Workspace from './components/Workspace';
import MessagePanel from './components/MessagePanel';
import AssistantPanel from './components/AssistantPanel';
import AssistantPet from './components/AssistantPet';
import { TOOLS } from './data/tools';

const DEFAULT_TOOL = TOOLS.find(tool => tool.id === 'merge') ?? TOOLS[0];

export default function App() {
  const [activeTool, setActiveTool] = useState(DEFAULT_TOOL);
  const [showMessages, setShowMessages] = useState(false);
  const [showAssistant, setShowAssistant] = useState(false);
  const [search, setSearch] = useState('');
  const [phase, setPhase] = useState('cover');
  const shellRef = useRef(null);


  const filteredTools = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return TOOLS;
    return TOOLS.filter(tool => [tool.name, tool.desc, tool.cat]
      .some(value => value.toLowerCase().includes(query)));
  }, [search]);

  const selectTool = useCallback((tool) => {
    setActiveTool(tool);
  }, []);

  const focusUploadArea = useCallback(() => {
    window.setTimeout(() => {
      const target = document.querySelector('.workspace-dropzone, .hero-dropzone, .visual-dropzone, .fc-upload-prompt');
      if (!target) return;
      target.setAttribute('tabindex', '-1');
      target.scrollIntoView({ behavior: 'smooth', block: 'center' });
      target.focus({ preventScroll: true });
    }, 80);
  }, []);

  const returnToDefaultTool = useCallback(() => {
    setActiveTool(DEFAULT_TOOL);
  }, []);

  useEffect(() => {
    const onKeyDown = event => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        window.dispatchEvent(new CustomEvent('fc:focus-search'));
        return;
      }
      if (event.key === 'Escape') {
        if (showAssistant) setShowAssistant(false);
        else if (showMessages) setShowMessages(false);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [showAssistant, showMessages]);

  useEffect(() => {
    const element = shellRef.current;
    if (!element || phase === 'cover') return undefined;
    let frame = 0;
    const onPointerMove = event => {
      cancelAnimationFrame(frame);
      frame = requestAnimationFrame(() => {
        const rect = element.getBoundingClientRect();
        const localX = event.clientX - rect.left;
        const localY = event.clientY - rect.top;
        const normalizedX = (localX / rect.width) - 0.5;
        const normalizedY = (localY / rect.height) - 0.5;
        element.style.setProperty('--pointer-x', `${localX}px`);
        element.style.setProperty('--pointer-y', `${localY}px`);
        element.style.setProperty('--motion-x-sm', `${normalizedX * 9}px`);
        element.style.setProperty('--motion-y-sm', `${normalizedY * 9}px`);
        element.style.setProperty('--motion-x-md', `${normalizedX * 18}px`);
        element.style.setProperty('--motion-y-md', `${normalizedY * 18}px`);
      });
    };
    element.addEventListener('pointermove', onPointerMove, { passive: true });
    return () => {
      cancelAnimationFrame(frame);
      element.removeEventListener('pointermove', onPointerMove);
    };
  }, [phase]);

  const handleEnter = () => {
    setPhase('crossing');
    window.setTimeout(() => setPhase('app'), 760);
  };

  const viewKey = `tool-${activeTool?.id ?? DEFAULT_TOOL.id}`;

  const content = <Workspace tool={activeTool ?? DEFAULT_TOOL} onBack={returnToDefaultTool} />;

  return (
    <div className="fc-root">
      {phase !== 'cover' && (
        <div
          ref={shellRef}
          className={`fc-app-shell ${phase === 'crossing' ? 'is-entering' : ''}`}
        >
          <div className="fc-ambient" aria-hidden="true">
            <span className="fc-ambient__mesh" />
            <span className="fc-ambient__halo fc-ambient__halo--one" />
            <span className="fc-ambient__halo fc-ambient__halo--two" />
            <span className="fc-ambient__halo fc-ambient__halo--three" />
            <span className="fc-ambient__pointer" />
          </div>
          <Sidebar
            tools={filteredTools}
            activeTool={activeTool}
            onSelect={selectTool}
            search={search}
            onSearch={setSearch}
            onDefaultTool={returnToDefaultTool}
            showMessages={showMessages}
            onToggleMessages={() => setShowMessages(value => !value)}
          />
          <main className="fc-main">
            <div className="fc-view" key={viewKey}>{content}</div>
          </main>
          <MessagePanel visible={showMessages} onClose={() => setShowMessages(false)} />
          <AssistantPanel
            visible={showAssistant}
            onClose={() => setShowAssistant(false)}
            currentTool={activeTool}
            tools={TOOLS}
            onSelectTool={selectTool}
            onFocusUpload={focusUploadArea}
          />
          <AssistantPet open={showAssistant} onToggle={() => setShowAssistant(value => !value)} />
        </div>
      )}

      {phase !== 'app' && (
        <div className={`fc-cover-layer ${phase === 'crossing' ? 'is-leaving' : ''}`}>
          <Cover onEnter={handleEnter} leaving={phase === 'crossing'} />
        </div>
      )}
    </div>
  );
}
