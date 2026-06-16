import { useCallback, useEffect, useMemo, useRef, useState } from 'react';

import Cover from './components/Cover';
import Sidebar from './components/Sidebar';
import Workspace from './components/Workspace';
import PipelinePanel from './components/PipelinePanel';
import MessagePanel from './components/MessagePanel';
import TaskCenter from './components/TaskCenter';
import HomeScreen from './components/HomeScreen';
import { TOOLS } from './data/tools';

const RECENT_KEY = 'fantasycube:recent-tools';

function readRecentTools() {
  try {
    const value = JSON.parse(localStorage.getItem(RECENT_KEY) || '[]');
    return Array.isArray(value) ? value.filter(Boolean).slice(0, 5) : [];
  } catch {
    return [];
  }
}

export default function App() {
  const [activeTool, setActiveTool] = useState(null);
  const [showPipeline, setShowPipeline] = useState(false);
  const [showMessages, setShowMessages] = useState(false);
  const [showTasks, setShowTasks] = useState(false);
  const [search, setSearch] = useState('');
  const [phase, setPhase] = useState('cover');
  const [recentIds, setRecentIds] = useState(readRecentTools);
  const shellRef = useRef(null);


  const filteredTools = useMemo(() => {
    const query = search.trim().toLowerCase();
    if (!query) return TOOLS;
    return TOOLS.filter(tool => [tool.name, tool.desc, tool.cat]
      .some(value => value.toLowerCase().includes(query)));
  }, [search]);

  const recentTools = useMemo(
    () => recentIds.map(id => TOOLS.find(tool => tool.id === id)).filter(Boolean),
    [recentIds],
  );

  const selectTool = useCallback((tool) => {
    setActiveTool(tool);
    setShowPipeline(false);
    setShowTasks(false);
    setRecentIds(current => {
      const next = [tool.id, ...current.filter(id => id !== tool.id)].slice(0, 5);
      localStorage.setItem(RECENT_KEY, JSON.stringify(next));
      return next;
    });
  }, []);

  const openPipeline = useCallback(() => {
    setShowPipeline(true);
    setShowTasks(false);
    setActiveTool(null);
  }, []);

  const openTasks = useCallback(() => {
    setShowTasks(true);
    setShowPipeline(false);
    setActiveTool(null);
  }, []);

  const goHome = useCallback(() => {
    setActiveTool(null);
    setShowPipeline(false);
    setShowTasks(false);
  }, []);

  useEffect(() => {
    const onKeyDown = event => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault();
        window.dispatchEvent(new CustomEvent('fc:focus-search'));
        return;
      }
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'j') {
        event.preventDefault();
        openTasks();
        return;
      }
      if (event.key === 'Escape') {
        if (showMessages) setShowMessages(false);
        else if (activeTool || showPipeline || showTasks) goHome();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeTool, goHome, openTasks, showMessages, showPipeline, showTasks]);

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

  const viewKey = showTasks
    ? 'tasks'
    : showPipeline
      ? 'pipeline'
      : activeTool
        ? `tool-${activeTool.id}`
        : 'home';

  const content = showTasks
    ? <TaskCenter onClose={goHome} />
    : showPipeline
      ? <PipelinePanel onClose={goHome} onOpenTasks={openTasks} />
      : activeTool
        ? <Workspace tool={activeTool} onBack={goHome} onOpenTasks={openTasks} />
        : <HomeScreen tools={filteredTools} recentTools={recentTools} onSelect={selectTool} />;

  return (
    <div className="fc-root">
      {phase !== 'cover' && (
        <div
          ref={shellRef}
          className={`fc-app-shell ${phase === 'crossing' ? 'is-entering' : ''}`}
        >
          <div className="fc-ambient" aria-hidden="true">
            <span className="fc-ambient__mesh" />
            <span className="fc-ambient__pointer" />
          </div>
          <Sidebar
            tools={filteredTools}
            activeTool={activeTool}
            onSelect={selectTool}
            search={search}
            onSearch={setSearch}
            onHome={goHome}
            onPipeline={openPipeline}
            onTasks={openTasks}
            showMessages={showMessages}
            onToggleMessages={() => setShowMessages(value => !value)}
          />
          <main className="fc-main">
            <div className="fc-view" key={viewKey}>{content}</div>
          </main>
          <MessagePanel visible={showMessages} onClose={() => setShowMessages(false)} />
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
