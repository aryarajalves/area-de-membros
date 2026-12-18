import React, { useState, useRef, useEffect } from 'react';
import { Database, Bot, Sparkles, ChevronDown, MoreHorizontal } from 'lucide-react';

const MORE_TABS = [
  {
    id: 'knowledge_base',
    label: 'Base de Conhecimento RAG',
    testId: 'tab-knowledge-base-btn',
    activeColor: '#0d9488',
    Icon: Database,
  },
  {
    id: 'tutor_ia',
    label: 'Tutor IA & Prompts',
    testId: 'tab-tutor-ia-btn',
    activeColor: '#7c3aed',
    Icon: Bot,
  },
  {
    id: 'whitelabel',
    label: 'WhiteLabel',
    testId: 'tab-whitelabel-btn',
    activeColor: '#0284c7',
    Icon: Sparkles,
  },
];

/**
 * Botão dropdown "Mais opções" para agrupar as abas avançadas (Base de Conhecimento RAG,
 * Tutor IA & Prompts e WhiteLabel) mantendo a barra principal limpa.
 */
export default function PlatformSettingsMoreTabsMenu({
  activeTab,
  onSelectTab,
  isLightBg = false,
  subTextColor = '#94a3b8',
}) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef(null);

  const activeItem = MORE_TABS.find((t) => t.id === activeTab) || null;

  useEffect(() => {
    if (!isOpen) return undefined;

    const handleOutsideClick = (e) => {
      if (containerRef.current && !containerRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };

    const handleKeyDown = (e) => {
      if (e.key === 'Escape') {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleOutsideClick);
    document.addEventListener('keydown', handleKeyDown);
    return () => {
      document.removeEventListener('mousedown', handleOutsideClick);
      document.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen]);

  const ActiveIcon = activeItem ? activeItem.Icon : MoreHorizontal;

  return (
    <div ref={containerRef} style={{ position: 'relative' }}>
      <button
        type="button"
        className="platform-settings-tab-btn"
        onClick={() => setIsOpen((prev) => !prev)}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        data-testid="tab-more-options-btn"
        style={{
          display: 'flex',
          alignItems: 'center',
          gap: '8px',
          padding: '9px 18px',
          borderRadius: '10px',
          fontSize: '13.5px',
          fontWeight: activeItem ? 700 : 500,
          cursor: 'pointer',
          backgroundColor: activeItem ? activeItem.activeColor : 'transparent',
          color: activeItem ? '#ffffff' : subTextColor,
          border: activeItem
            ? 'none'
            : `1px solid ${isOpen ? 'rgba(148, 163, 184, 0.35)' : 'transparent'}`,
          boxShadow: activeItem ? `0 4px 14px ${activeItem.activeColor}66` : 'none',
          transition: 'all 0.2s ease',
        }}
      >
        <ActiveIcon size={16} />
        <span>{activeItem ? activeItem.label : 'Mais opções'}</span>
        <ChevronDown
          size={14}
          style={{
            transform: isOpen ? 'rotate(180deg)' : 'rotate(0deg)',
            transition: 'transform 0.15s ease',
          }}
        />
      </button>

      {isOpen && (
        <div
          role="menu"
          data-testid="tab-more-options-menu"
          style={{
            position: 'absolute',
            top: 'calc(100% + 8px)',
            right: 0,
            minWidth: '240px',
            padding: '6px',
            borderRadius: '12px',
            backgroundColor: isLightBg ? '#ffffff' : 'rgba(15, 23, 42, 0.98)',
            border: isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(148, 163, 184, 0.24)',
            boxShadow: '0 14px 34px rgba(0, 0, 0, 0.45)',
            backdropFilter: 'blur(12px)',
            display: 'flex',
            flexDirection: 'column',
            gap: '4px',
            zIndex: 50,
          }}
        >
          {MORE_TABS.map(({ id, label, testId, activeColor, Icon }) => {
            const isSelected = activeTab === id;
            return (
              <button
                key={id}
                type="button"
                role="menuitem"
                data-testid={testId}
                onClick={() => {
                  onSelectTab(id);
                  setIsOpen(false);
                }}
                style={{
                  width: '100%',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '10px',
                  padding: '10px 12px',
                  borderRadius: '8px',
                  border: 'none',
                  backgroundColor: isSelected ? `${activeColor}24` : 'transparent',
                  color: isSelected
                    ? isLightBg
                      ? activeColor
                      : '#f8fafc'
                    : isLightBg
                      ? '#334155'
                      : '#cbd5e1',
                  fontSize: '13.5px',
                  fontWeight: isSelected ? 700 : 500,
                  textAlign: 'left',
                  cursor: 'pointer',
                  transition: 'background-color 0.15s ease',
                }}
              >
                <Icon size={16} color={isSelected ? activeColor : undefined} />
                <span>{label}</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
