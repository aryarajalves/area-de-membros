import React, { useState, useRef, useEffect } from 'react';
import { Download, Upload, ChevronDown, Send, Tag, MoreVertical } from 'lucide-react';

export default function StudentHeaderActions({
  textColor,
  isLightBg,
  exporting,
  isExportDropdownOpen,
  setIsExportDropdownOpen,
  onExport,
  onOpenImport,
  onOpenBroadcast,
  onOpenTags,
}) {
  const [moreOpen, setMoreOpen] = useState(false);
  const menuRef = useRef(null);

  const isMenuVisible = moreOpen || isExportDropdownOpen;
  const closeMenu = () => {
    setMoreOpen(false);
    setIsExportDropdownOpen?.(false);
  };

  useEffect(() => {
    const onOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) closeMenu();
    };
    const onEsc = (e) => {
      if (e.key === 'Escape') closeMenu();
    };
    document.addEventListener('mousedown', onOutside);
    document.addEventListener('keydown', onEsc);
    return () => {
      document.removeEventListener('mousedown', onOutside);
      document.removeEventListener('keydown', onEsc);
    };
  }, []);

  const itemStyle = {
    width: '100%',
    padding: '10px 14px',
    textAlign: 'left',
    backgroundColor: 'transparent',
    border: 'none',
    color: '#f8fafc',
    fontSize: '0.85rem',
    cursor: 'pointer',
    display: 'flex',
    alignItems: 'center',
    gap: '9px',
  };

  return (
    <div style={{ display: 'flex', alignItems: 'center', gap: '10px', position: 'relative', flexWrap: 'wrap' }}>
      {/* Ação principal em destaque */}
      {onOpenBroadcast && (
        <button
          type="button"
          onClick={onOpenBroadcast}
          style={{
            padding: '9px 18px',
            borderRadius: '8px',
            background: 'linear-gradient(135deg, #8b5cf6 0%, #6366f1 100%)',
            color: '#ffffff',
            border: 'none',
            fontSize: '0.88rem',
            fontWeight: 600,
            cursor: 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '8px',
            boxShadow: '0 2px 12px rgba(139, 92, 246, 0.35)',
            transition: 'all 0.2s ease',
          }}
          data-testid="open-broadcast-modal-btn"
        >
          <Send size={16} />
          Disparo em Massa
        </button>
      )}

      {/* Dropdown unificado Mais opções */}
      <div ref={menuRef} style={{ position: 'relative' }}>
        <button
          type="button"
          onClick={() => {
            const next = !isMenuVisible;
            setMoreOpen(next);
            setIsExportDropdownOpen?.(next);
          }}
          disabled={exporting}
          style={{
            padding: '9px 15px',
            borderRadius: '8px',
            border: isLightBg ? '1px solid #cbd5e1' : '1px solid rgba(255, 255, 255, 0.15)',
            backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.05)',
            color: textColor,
            fontSize: '0.88rem',
            fontWeight: 600,
            cursor: exporting ? 'not-allowed' : 'pointer',
            display: 'flex',
            alignItems: 'center',
            gap: '7px',
            transition: 'all 0.2s ease',
          }}
          data-testid="student-more-options-btn"
        >
          <MoreVertical size={15} />
          <span>{exporting ? 'Exportando...' : 'Mais opções'}</span>
          <ChevronDown size={14} style={{ transform: isMenuVisible ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s ease' }} />
        </button>

        {isMenuVisible && (
          <div
            style={{
              position: 'absolute',
              top: 'calc(100% + 6px)',
              right: 0,
              backgroundColor: '#0f172a',
              border: '1px solid rgba(255, 255, 255, 0.14)',
              borderRadius: '10px',
              boxShadow: '0 14px 30px rgba(0, 0, 0, 0.55)',
              zIndex: 60,
              minWidth: '210px',
              overflow: 'hidden',
              padding: '4px 0',
            }}
            data-testid="student-more-options-menu"
          >
            {onOpenTags && (
              <button
                type="button"
                onClick={() => { closeMenu(); onOpenTags(); }}
                style={itemStyle}
                data-testid="open-student-tags-modal-btn"
              >
                <Tag size={15} color="#3b82f6" />
                <span>Etiquetas</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => { closeMenu(); onOpenImport(); }}
              style={{ ...itemStyle, borderTop: '1px solid rgba(255, 255, 255, 0.06)' }}
              data-testid="open-import-modal-btn"
            >
              <Upload size={15} color="#38bdf8" />
              <span>Importar Alunos</span>
            </button>
            <button
              type="button"
              onClick={() => { closeMenu(); onExport('csv'); }}
              style={{ ...itemStyle, borderTop: '1px solid rgba(255, 255, 255, 0.06)' }}
              data-testid="export-csv-option"
            >
              <Download size={15} color="#34d399" />
              <span>Exportar CSV (.csv)</span>
            </button>
            <button
              type="button"
              onClick={() => { closeMenu(); onExport('xlsx'); }}
              style={itemStyle}
              data-testid="export-xlsx-option"
            >
              <Download size={15} color="#34d399" />
              <span>Exportar Excel (.xlsx)</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
