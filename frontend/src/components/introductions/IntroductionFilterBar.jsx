import React, { useState, useRef, useEffect } from 'react';
import { Search, Plus, Filter, X, ChevronDown, Check } from 'lucide-react';

function normalizeNicheText(str = '') {
  return String(str)
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

export default function IntroductionFilterBar({
  searchTerm,
  onSearchChange,
  selectedNiche,
  onNicheChange,
  availableNiches = [],
  totalCount = 0,
  onOpenCreateModal,
}) {
  const [isNicheOpen, setIsNicheOpen] = useState(false);
  const [nicheQuery, setNicheQuery] = useState('');
  const nicheRef = useRef(null);

  useEffect(() => {
    const handleOutside = (e) => {
      if (nicheRef.current && !nicheRef.current.contains(e.target)) {
        setIsNicheOpen(false);
        setNicheQuery('');
      }
    };
    const handleEsc = (e) => {
      if (e.key === 'Escape') {
        setIsNicheOpen(false);
        setNicheQuery('');
      }
    };
    document.addEventListener('mousedown', handleOutside);
    document.addEventListener('keydown', handleEsc);
    return () => {
      document.removeEventListener('mousedown', handleOutside);
      document.removeEventListener('keydown', handleEsc);
    };
  }, []);

  const filteredNiches = nicheQuery.trim()
    ? availableNiches.filter((n) => normalizeNicheText(n).includes(normalizeNicheText(nicheQuery)))
    : availableNiches;

  const handleSelectNiche = (val) => {
    onNicheChange(val);
    setNicheQuery('');
    setIsNicheOpen(false);
  };

  const handleNicheInputChange = (e) => {
    const val = e.target.value;
    const exactMatch = availableNiches.find((n) => n === val);
    if (exactMatch && !isNicheOpen) {
      handleSelectNiche(exactMatch);
      return;
    }
    setNicheQuery(val);
    if (!isNicheOpen) setIsNicheOpen(true);
  };

  return (
    <div className="intro-filter-bar-container" data-testid="intro-filter-bar">
      <div className="intro-filter-left">
        <h2 className="section-title">Apresente-se</h2>
        <span className="section-subtitle-badge" data-testid="intro-posts-count-badge">
          {totalCount} {totalCount === 1 ? 'apresentação' : 'apresentações'}
        </span>
      </div>

      <div className="intro-filter-center">
        {/* Input de Busca */}
        <div className="intro-search-input-wrapper">
          <Search size={15} className="intro-search-icon" />
          <input
            type="text"
            value={searchTerm}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Buscar por nome, nicho, cidade ou palavra-chave..."
            className="intro-search-input"
            data-testid="intro-search-input"
            autoComplete="off"
          />
          {searchTerm && (
            <button
              type="button"
              className="intro-clear-search-btn"
              onClick={() => onSearchChange('')}
              title="Limpar busca"
              aria-label="Limpar busca"
            >
              <X size={14} />
            </button>
          )}
        </div>

        {/* Dropdown pesquisável dark premium por Área / Profissão */}
        {availableNiches.length > 0 && (
          <div
            ref={nicheRef}
            className="intro-niche-select-wrapper"
            style={{ position: 'relative', minWidth: '220px', maxWidth: '100%' }}
          >
            <Filter size={14} className="intro-filter-icon" style={{ pointerEvents: 'none', zIndex: 2 }} />
            <input
              type="text"
              value={isNicheOpen ? nicheQuery : (selectedNiche || '')}
              onFocus={() => { setIsNicheOpen(true); setNicheQuery(''); }}
              onChange={handleNicheInputChange}
              placeholder={selectedNiche || 'Todas as áreas / profissões'}
              autoComplete="off"
              className="intro-niche-select"
              data-testid="intro-niche-select"
              style={{
                width: '100%',
                minWidth: 0,
                paddingRight: selectedNiche ? '50px' : '30px',
                textOverflow: 'ellipsis',
                backgroundColor: 'rgba(15, 23, 42, 0.85)',
                color: '#f8fafc',
                border: isNicheOpen ? '1px solid rgba(56, 189, 248, 0.6)' : '1px solid rgba(148, 163, 184, 0.2)',
                boxShadow: isNicheOpen ? '0 0 0 3px rgba(56, 189, 248, 0.14)' : 'none',
                transition: 'all 0.15s ease',
              }}
            />
            {selectedNiche && (
              <button
                type="button"
                onClick={() => handleSelectNiche('')}
                title="Limpar área"
                aria-label="Limpar área"
                style={{ position: 'absolute', right: '26px', top: '50%', transform: 'translateY(-50%)', background: 'transparent', border: 'none', color: '#94a3b8', cursor: 'pointer', padding: '2px', display: 'flex' }}
              >
                <X size={13} />
              </button>
            )}
            <ChevronDown
              size={14}
              onClick={() => setIsNicheOpen((prev) => !prev)}
              style={{
                position: 'absolute',
                right: '10px',
                top: '50%',
                transform: `translateY(-50%) rotate(${isNicheOpen ? '180deg' : '0deg'})`,
                color: '#94a3b8',
                cursor: 'pointer',
                transition: 'transform 0.15s ease',
              }}
            />

            {isNicheOpen && (
              <div
                data-testid="intro-niche-dropdown-menu"
                style={{
                  position: 'absolute',
                  top: 'calc(100% + 6px)',
                  left: 0,
                  right: 0,
                  zIndex: 80,
                  maxHeight: '240px',
                  overflowY: 'auto',
                  padding: '6px',
                  borderRadius: '12px',
                  backgroundColor: '#0b1220',
                  border: '1px solid rgba(56, 189, 248, 0.3)',
                  boxShadow: '0 18px 36px rgba(0, 0, 0, 0.6)',
                  backdropFilter: 'blur(12px)',
                }}
              >
                <button
                  type="button"
                  data-testid="intro-niche-option-all"
                  onClick={() => handleSelectNiche('')}
                  style={{
                    width: '100%',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '8px',
                    padding: '8px 10px',
                    borderRadius: '8px',
                    border: 'none',
                    textAlign: 'left',
                    fontSize: '13px',
                    cursor: 'pointer',
                    backgroundColor: !selectedNiche ? 'rgba(56, 189, 248, 0.16)' : 'transparent',
                    color: !selectedNiche ? '#38bdf8' : '#cbd5e1',
                    fontWeight: !selectedNiche ? 600 : 400,
                  }}
                >
                  <span>Todas as áreas / profissões</span>
                  {!selectedNiche && <Check size={14} />}
                </button>

                {filteredNiches.length === 0 ? (
                  <div style={{ padding: '10px', textAlign: 'center', fontSize: '12.5px', color: '#64748b' }}>
                    Nenhuma profissão encontrada
                  </div>
                ) : (
                  filteredNiches.map((n) => {
                    const isSel = selectedNiche === n;
                    return (
                      <button
                        key={n}
                        type="button"
                        data-testid={`intro-niche-option-${n}`}
                        onClick={() => handleSelectNiche(n)}
                        style={{
                          width: '100%',
                          display: 'flex',
                          alignItems: 'center',
                          justifyContent: 'space-between',
                          gap: '8px',
                          padding: '8px 10px',
                          borderRadius: '8px',
                          border: 'none',
                          textAlign: 'left',
                          fontSize: '13px',
                          cursor: 'pointer',
                          backgroundColor: isSel ? 'rgba(56, 189, 248, 0.18)' : 'transparent',
                          color: isSel ? '#38bdf8' : '#f1f5f9',
                          fontWeight: isSel ? 600 : 400,
                        }}
                      >
                        <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{n}</span>
                        {isSel && <Check size={14} style={{ flexShrink: 0 }} />}
                      </button>
                    );
                  })
                )}
              </div>
            )}
          </div>
        )}
      </div>

      <div className="intro-filter-right">
        <button
          type="button"
          className="intro-new-post-btn"
          onClick={onOpenCreateModal}
          data-testid="intro-new-post-btn"
        >
          <Plus size={16} />
          <span>Novo post</span>
        </button>
      </div>
    </div>
  );
}
