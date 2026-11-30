import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

/**
 * Controles compactos de paginação para a lista de alunos na barra lateral do chat.
 */
export default function ChatMembersPagination({
  page = 1,
  totalPages = 1,
  hasPrev = false,
  hasNext = false,
  loading = false,
  onPageChange,
}) {
  if (!totalPages || totalPages <= 1) return null;

  const buttonStyle = (disabled) => ({
    display: 'inline-flex',
    alignItems: 'center',
    justifyContent: 'center',
    gap: '3px',
    padding: '4px 8px',
    borderRadius: '6px',
    fontSize: '11px',
    fontWeight: 600,
    backgroundColor: disabled ? 'rgba(255, 255, 255, 0.02)' : 'rgba(59, 130, 246, 0.14)',
    border: `1px solid ${disabled ? 'rgba(255, 255, 255, 0.06)' : 'rgba(59, 130, 246, 0.32)'}`,
    color: disabled ? '#475569' : '#93c5fd',
    cursor: disabled ? 'not-allowed' : 'pointer',
    transition: 'all 0.15s ease',
  });

  return (
    <div
      data-testid="members-pagination"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        gap: '6px',
        marginTop: '10px',
        padding: '8px 6px 2px',
        borderTop: '1px solid rgba(255, 255, 255, 0.06)',
      }}
    >
      <button
        type="button"
        data-testid="members-pagination-prev"
        disabled={loading || !hasPrev}
        onClick={() => onPageChange && hasPrev && onPageChange(page - 1)}
        style={buttonStyle(loading || !hasPrev)}
        title="Página anterior de alunos"
      >
        <ChevronLeft size={13} />
        <span>Anterior</span>
      </button>

      <span
        data-testid="members-pagination-info"
        style={{
          fontSize: '11px',
          fontWeight: 600,
          color: '#94a3b8',
          whiteSpace: 'nowrap',
        }}
      >
        Pág. {page} / {totalPages}
      </span>

      <button
        type="button"
        data-testid="members-pagination-next"
        disabled={loading || !hasNext}
        onClick={() => onPageChange && hasNext && onPageChange(page + 1)}
        style={buttonStyle(loading || !hasNext)}
        title="Próxima página de alunos"
      >
        <span>Próxima</span>
        <ChevronRight size={13} />
      </button>
    </div>
  );
}
