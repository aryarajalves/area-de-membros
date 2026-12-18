import React, { useState, useRef, useEffect } from 'react';
import { ChevronDown, Check, X } from 'lucide-react';

function normalizeText(str = '') {
  return String(str)
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .toLowerCase();
}

export default function SearchableSelect({
  options = [],
  value = '',
  onChange,
  placeholder = 'Selecione...',
  emptyText = 'Nenhuma opção encontrada',
  testId,
  name,
}) {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const wrapperRef = useRef(null);

  const selectedOption = options.find((opt) => String(opt.value) === String(value));

  useEffect(() => {
    const handleOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setIsOpen(false);
        setQuery('');
      }
    };
    document.addEventListener('mousedown', handleOutside);
    return () => document.removeEventListener('mousedown', handleOutside);
  }, []);

  const normalizedQuery = normalizeText(query.trim());
  const filteredOptions = normalizedQuery
    ? options.filter((opt) =>
        normalizeText(opt.label).includes(normalizedQuery) ||
        normalizeText(opt.searchText || '').includes(normalizedQuery)
      )
    : options;

  const handleSelect = (val) => {
    onChange(val);
    setQuery('');
    setIsOpen(false);
  };

  const handleKeyDown = (e) => {
    if (e.key === 'Escape' && isOpen) {
      e.stopPropagation();
      setIsOpen(false);
      setQuery('');
    } else if (e.key === 'Enter' && isOpen) {
      e.preventDefault();
      if (filteredOptions.length > 0) {
        handleSelect(String(filteredOptions[0].value));
      }
    }
  };

  const displayValue = isOpen ? query : (selectedOption ? selectedOption.label : '');
  const hasValue = value !== '' && value !== null && value !== undefined && Boolean(selectedOption);

  return (
    <div ref={wrapperRef} style={{ position: 'relative', width: '100%' }}>
      <input
        type="text"
        name={name}
        value={displayValue}
        placeholder={selectedOption ? selectedOption.label : placeholder}
        autoComplete="off"
        data-testid={testId}
        onFocus={() => {
          setIsOpen(true);
          setQuery('');
        }}
        onClick={() => {
          if (!isOpen) setIsOpen(true);
        }}
        onChange={(e) => {
          setQuery(e.target.value);
          if (!isOpen) setIsOpen(true);
        }}
        onKeyDown={handleKeyDown}
        style={{
          width: '100%',
          padding: '9px 12px',
          paddingRight: hasValue ? '54px' : '32px',
          borderRadius: '8px',
          backgroundColor: '#1e293b',
          border: isOpen ? '1px solid #8b5cf6' : '1px solid rgba(255, 255, 255, 0.1)',
          boxShadow: isOpen ? '0 0 0 3px rgba(139, 92, 246, 0.18)' : 'none',
          color: '#f8fafc',
          fontSize: '0.86rem',
          outline: 'none',
          textOverflow: 'ellipsis',
          transition: 'border-color 0.15s ease, box-shadow 0.15s ease',
        }}
      />

      {hasValue && (
        <button
          type="button"
          onClick={() => handleSelect('')}
          title="Limpar seleção"
          aria-label="Limpar seleção"
          style={{
            position: 'absolute',
            right: '28px',
            top: '50%',
            transform: 'translateY(-50%)',
            background: 'transparent',
            border: 'none',
            color: '#94a3b8',
            cursor: 'pointer',
            padding: '2px',
            display: 'flex',
          }}
        >
          <X size={14} />
        </button>
      )}

      <ChevronDown
        size={15}
        onClick={() => {
          setIsOpen((prev) => {
            if (!prev) setQuery('');
            return !prev;
          });
        }}
        style={{
          position: 'absolute',
          right: '10px',
          top: '50%',
          transform: `translateY(-50%) rotate(${isOpen ? '180deg' : '0deg'})`,
          color: '#94a3b8',
          cursor: 'pointer',
          transition: 'transform 0.15s ease',
        }}
      />

      {isOpen && (
        <div
          data-testid={testId ? `${testId}-menu` : undefined}
          style={{
            position: 'absolute',
            top: 'calc(100% + 6px)',
            left: 0,
            right: 0,
            zIndex: 120,
            maxHeight: '220px',
            overflowY: 'auto',
            padding: '6px',
            borderRadius: '10px',
            backgroundColor: '#0f172a',
            border: '1px solid rgba(139, 92, 246, 0.35)',
            boxShadow: '0 16px 32px rgba(0, 0, 0, 0.55)',
          }}
        >
          <button
            type="button"
            onClick={() => handleSelect('')}
            style={{
              width: '100%',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '8px',
              padding: '8px 10px',
              borderRadius: '7px',
              border: 'none',
              textAlign: 'left',
              fontSize: '0.84rem',
              cursor: 'pointer',
              backgroundColor: !hasValue ? 'rgba(139, 92, 246, 0.16)' : 'transparent',
              color: !hasValue ? '#c4b5fd' : '#94a3b8',
              fontWeight: !hasValue ? 600 : 400,
            }}
          >
            <span>{placeholder}</span>
            {!hasValue && <Check size={14} />}
          </button>

          {filteredOptions.length === 0 ? (
            <div style={{ padding: '10px', textAlign: 'center', fontSize: '0.82rem', color: '#64748b' }}>
              {emptyText}
            </div>
          ) : (
            filteredOptions.map((opt) => {
              const isSel = String(opt.value) === String(value);
              return (
                <button
                  key={String(opt.value)}
                  type="button"
                  data-testid={testId ? `${testId}-option-${opt.value}` : undefined}
                  onClick={() => handleSelect(String(opt.value))}
                  style={{
                    width: '100%',
                    display: 'flex',
                    alignItems: 'center',
                    justifyContent: 'space-between',
                    gap: '8px',
                    padding: '8px 10px',
                    borderRadius: '7px',
                    border: 'none',
                    textAlign: 'left',
                    fontSize: '0.84rem',
                    cursor: 'pointer',
                    backgroundColor: isSel ? 'rgba(139, 92, 246, 0.22)' : 'transparent',
                    color: isSel ? '#ddd6fe' : '#f1f5f9',
                    fontWeight: isSel ? 600 : 400,
                  }}
                >
                  <span style={{ overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                    {opt.label}
                  </span>
                  {isSel && <Check size={14} style={{ flexShrink: 0 }} />}
                </button>
              );
            })
          )}
        </div>
      )}
    </div>
  );
}
