import React, { useState, useRef, useEffect } from 'react';
import { DollarSign, MessageSquare, ChevronDown, MoreHorizontal } from 'lucide-react';

const EXTRA_TABS = [
  {
    id: 'financial',
    label: '💰 Custos & Financeiro',
    testId: 'tab-tutor-financial',
    activeBgDark: 'rgba(16, 185, 129, 0.18)',
    activeBgLight: '#dcfce7',
    activeBorder: '1px solid rgba(16, 185, 129, 0.4)',
    activeColorDark: '#34d399',
    activeColorLight: '#15803d',
    Icon: DollarSign,
  },
  {
    id: 'conversations',
    label: '💬 Histórico',
    testId: 'tab-tutor-conversations',
    activeBgDark: 'rgba(124, 58, 237, 0.18)',
    activeBgLight: '#e0e7ff',
    activeBorder: '1px solid rgba(124, 58, 237, 0.4)',
    activeColorDark: '#c084fc',
    activeColorLight: '#4338ca',
    Icon: MessageSquare,
  },
];

/**
 * Botão dropdown "Mais opções" para as abas extras do Tutor IA (Custos & Financeiro e Histórico).
 */
export default function AiTutorMoreTabsMenu({
  activeTab,
  onSelectTab,
  isLightBg = false,
  subTextColor = '#94a3b8',
}) {
  const [isOpen, setIsOpen] = useState(false);
  const containerRef = useRef(null);

  const activeItem = EXTRA_TABS.find((t) => t.id === activeTab) || null;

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
        onClick={() => setIsOpen((prev) => !prev)}
        aria-haspopup="menu"
        aria-expanded={isOpen}
        data-testid="tab-tutor-more-options"
        style={{
          display: 'inline-flex',
          alignItems: 'center',
          gap: '8px',
          padding: '9px 16px',
          borderRadius: '9px',
          backgroundColor: activeItem
            ? (isLightBg ? activeItem.activeBgLight : activeItem.activeBgDark)
            : 'transparent',
          border: activeItem
            ? activeItem.activeBorder
            : `1px solid ${isOpen ? 'rgba(148, 163, 184, 0.35)' : 'transparent'}`,
          color: activeItem
            ? (isLightBg ? activeItem.activeColorLight : activeItem.activeColorDark)
            : subTextColor,
          fontSize: '13.5px',
          fontWeight: activeItem ? 700 : 500,
          cursor: 'pointer',
          transition: 'all 0.15s ease',
        }}
      >
        <ActiveIcon size={15} />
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
          data-testid="tab-tutor-more-options-menu"
          style={{
            position: 'absolute',
            top: 'calc(100% + 8px)',
            right: 0,
            minWidth: '215px',
            padding: '6px',
            borderRadius: '12px',
            backgroundColor: isLightBg ? '#ffffff' : 'rgba(15, 23, 42, 0.98)',
            border: isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(148, 163, 184, 0.24)',
            boxShadow: '0 14px 34px rgba(0, 0, 0, 0.45)',
            backdropFilter: 'blur(12px)',
            display: 'flex',
            flexDirection: 'column',
            gap: '4px',
            zIndex: 45,
          }}
        >
          {EXTRA_TABS.map(({ id, label, testId, activeBgDark, activeBgLight, activeColorDark, activeColorLight, Icon }) => {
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
                  gap: '8px',
                  padding: '9px 12px',
                  borderRadius: '8px',
                  border: 'none',
                  backgroundColor: isSelected
                    ? (isLightBg ? activeBgLight : activeBgDark)
                    : 'transparent',
                  color: isSelected
                    ? (isLightBg ? activeColorLight : activeColorDark)
                    : (isLightBg ? '#334155' : '#cbd5e1'),
                  fontSize: '13.5px',
                  fontWeight: isSelected ? 700 : 500,
                  textAlign: 'left',
                  cursor: 'pointer',
                  transition: 'background-color 0.15s ease',
                }}
              >
                <Icon size={15} />
                <span>{label}</span>
              </button>
            );
          })}
        </div>
      )}
    </div>
  );
}
