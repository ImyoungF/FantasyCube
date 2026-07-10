import { useEffect, useMemo, useRef, useState } from 'react';
import {
  ChevronLeft,
  ChevronRight,
  LayoutGrid,
  ListTodo,
  MessageCircleMore,
  Search,
  ShieldCheck,
  Sparkles,
  Workflow,
  X,
} from 'lucide-react';
import { ToolIcon } from '../data/icons';
import { CAT_ORDER } from '../data/tools';
import BrandLogo from './BrandLogo';

export default function Sidebar({
  tools,
  activeTool,
  onSelect,
  search,
  onSearch,
  onHome,
  onPipeline,
  onTasks,
  showMessages,
  onToggleMessages,
}) {
  const [collapsed, setCollapsed] = useState(false);
  const inputRef = useRef(null);

  const grouped = useMemo(() => {
    const value = {};
    tools.forEach(tool => {
      if (!value[tool.cat]) value[tool.cat] = [];
      value[tool.cat].push(tool);
    });
    return value;
  }, [tools]);

  useEffect(() => {
    const focusSearch = () => {
      setCollapsed(false);
      window.setTimeout(() => inputRef.current?.focus(), 80);
    };
    window.addEventListener('fc:focus-search', focusSearch);
    return () => window.removeEventListener('fc:focus-search', focusSearch);
  }, []);

  return (
    <aside className={`fc-sidebar ${collapsed ? 'is-collapsed' : ''}`}>
      <div className="sidebar-head">
        <button className="sidebar-logo" onClick={onHome} title="返回首页">
          <BrandLogo size={42} className="sidebar-logo__mark" />
          {!collapsed && (
            <span className="sidebar-logo__text">
              <strong>FantasyCube</strong>
              <small>PDF workspace</small>
            </span>
          )}
        </button>
        <button
          className="sidebar-collapse"
          onClick={() => setCollapsed(value => !value)}
          aria-label={collapsed ? '展开侧栏' : '收起侧栏'}
          title={collapsed ? '展开侧栏' : '收起侧栏'}
        >
          {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
        </button>
      </div>

      <div className="sidebar-actions">
        <button className="sidebar-action is-primary" onClick={onPipeline} title="流水线">
          <Workflow size={17} />
          {!collapsed && <><span>流水线</span><kbd>⌘P</kbd></>}
        </button>
        <button className="sidebar-action" onClick={onTasks} title="任务中心">
          <ListTodo size={17} />
          {!collapsed && <><span>任务中心</span><kbd>⌘J</kbd></>}
        </button>
        <button
          className={`sidebar-action ${showMessages ? 'is-active' : ''}`}
          onClick={onToggleMessages}
          title="留言板"
        >
          <MessageCircleMore size={17} />
          {!collapsed && <><span>留言板</span>{showMessages && <i className="sidebar-live-dot" />}</>}
        </button>
      </div>

      {!collapsed && (
        <div className="sidebar-search-wrap">
          <Search className="sidebar-search-icon" size={15} />
          <input
            ref={inputRef}
            value={search}
            onChange={event => onSearch(event.target.value)}
            className="sidebar-search"
            placeholder="搜索工具、能力或分类"
            aria-label="搜索工具"
          />
          {search ? (
            <button className="sidebar-search-clear" onClick={() => onSearch('')} aria-label="清空搜索">
              <X size={13} />
            </button>
          ) : <kbd className="sidebar-search-key">⌘K</kbd>}
        </div>
      )}

      <nav className="sidebar-nav" aria-label="PDF 工具">
        <button className="sidebar-home-link" onClick={onHome} title="工具首页">
          <LayoutGrid size={17} />
          {!collapsed && <span>工具首页</span>}
        </button>

        {CAT_ORDER.map(category => {
          const categoryTools = grouped[category];
          if (!categoryTools?.length) return null;
          return (
            <div className="sidebar-group" key={category}>
              {!collapsed && (
                <div className="sidebar-group__label">
                  <span>{category}</span>
                  <em>{categoryTools.length}</em>
                </div>
              )}
              <div className="sidebar-group__tools">
                {categoryTools.map(tool => {
                  const active = activeTool?.id === tool.id;
                  return (
                    <button
                      key={tool.id}
                      className={`sidebar-tool ${active ? 'is-active' : ''}`}
                      onClick={() => onSelect(tool)}
                      title={tool.name}
                      aria-current={active ? 'page' : undefined}
                    >
                      <span className="sidebar-tool__indicator" />
                      <span className="sidebar-tool__icon">
                        <ToolIcon id={tool.id} size={17} color="currentColor" />
                      </span>
                      {!collapsed && (
                        <span className="sidebar-tool__copy">
                          <strong>{tool.name}</strong>
                        </span>
                      )}
                    </button>
                  );
                })}
              </div>
            </div>
          );
        })}

        {!tools.length && !collapsed && (
          <div className="sidebar-empty-search">
            <Search size={18} />
            <span>没有匹配的工具</span>
            <button onClick={() => onSearch('')}>清空搜索</button>
          </div>
        )}
      </nav>

      <div className="sidebar-foot">
        <div className="sidebar-local-status" title="在线站点会上传服务器临时处理">
          <span className="sidebar-local-status__icon"><ShieldCheck size={16} /></span>
          {!collapsed && (
            <span>
              <strong>会话隔离</strong>
              <small>服务器临时处理并自动过期</small>
            </span>
          )}
        </div>
        {!collapsed && (
          <div className="sidebar-version">
            <Sparkles size={13} />
            <span>v1.0.0 · Public Hardening</span>
          </div>
        )}
      </div>
    </aside>
  );
}
