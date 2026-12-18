import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

export default function SupportPaginationBar({
  page = 1,
  pageSize = 10,
  total = 0,
  loading = false,
  onPageChange,
}) {
  const totalPages = Math.max(1, Math.ceil(total / pageSize));
  if (total <= 0) return null;

  const btnStyle = (disabled) => ({
    display: 'inline-flex',
    alignItems: 'center',
    gap: '4px',
    padding: '7px 14px',
    borderRadius: '8px',
    fontSize: '13px',
    fontWeight: 600,
    backgroundColor: disabled ? 'rgba(30, 41, 59, 0.35)' : 'rgba(56, 189, 248, 0.14)',
    color: disabled ? '#64748b' : '#38bdf8',
    border: `1px solid ${disabled ? 'rgba(255, 255, 255, 0.08)' : 'rgba(56, 189, 248, 0.35)'}`,
    cursor: disabled ? 'not-allowed' : 'pointer',
    opacity: disabled ? 0.6 : 1,
    transition: 'all 0.15s ease',
  });

  return (
    <div
      data-testid="support-pagination-bar"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '12px',
        marginTop: '18px',
        padding: '12px 16px',
        borderRadius: '12px',
        backgroundColor: 'rgba(15, 23, 42, 0.65)',
        border: '1px solid rgba(255, 255, 255, 0.08)',
      }}
    >
      <span style={{ fontSize: '13px', color: '#94a3b8' }}>
        Mostrando página <strong style={{ color: '#f8fafc' }}>{page}</strong> de{' '}
        <strong style={{ color: '#f8fafc' }}>{totalPages}</strong> ({total}{' '}
        {total === 1 ? 'dúvida' : 'dúvidas'})
      </span>

      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <button
          type="button"
          data-testid="support-pagination-prev"
          disabled={loading || page <= 1}
          onClick={() => onPageChange(Math.max(1, page - 1))}
          style={btnStyle(loading || page <= 1)}
        >
          <ChevronLeft size={15} />
          <span>Anterior</span>
        </button>
        <button
          type="button"
          data-testid="support-pagination-next"
          disabled={loading || page >= totalPages}
          onClick={() => onPageChange(Math.min(totalPages, page + 1))}
          style={btnStyle(loading || page >= totalPages)}
        >
          <span>Próxima</span>
          <ChevronRight size={15} />
        </button>
      </div>
    </div>
  );
}
