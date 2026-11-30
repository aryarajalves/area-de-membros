import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

/** Barra de paginação dos comentários da aula (20 comentários raiz por página). */
export default function LessonCommentsPagination({
  currentPage,
  totalPages,
  startIndex,
  pageSize,
  totalCount,
  onPrev,
  onNext,
  isLightBg = false
}) {
  if (totalPages <= 1) return null;

  const textColor = isLightBg ? '#1e293b' : '#f8fafc';
  const subTextColor = isLightBg ? '#64748b' : '#94a3b8';
  const paginationBg = isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.04)';
  const paginationBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';

  return (
    <div
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        padding: '12px 16px',
        marginTop: '10px',
        backgroundColor: paginationBg,
        border: paginationBorder,
        borderRadius: '8px',
        flexWrap: 'wrap',
        gap: '12px'
      }}
      data-testid="comments-pagination"
    >
      <span style={{ fontSize: '12.5px', color: subTextColor }}>
        Exibindo {startIndex + 1}–{Math.min(startIndex + pageSize, totalCount)} de {totalCount} comentários
      </span>

      <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
        <button
          type="button"
          className="secondary-btn"
          disabled={currentPage === 1}
          onClick={onPrev}
          data-testid="prev-comments-page-btn"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '4px',
            padding: '6px 12px',
            fontSize: '12px',
            opacity: currentPage === 1 ? 0.5 : 1,
            cursor: currentPage === 1 ? 'not-allowed' : 'pointer'
          }}
        >
          <ChevronLeft size={14} />
          <span>Anterior</span>
        </button>

        <span style={{ fontSize: '12.5px', fontWeight: 600, color: textColor, padding: '0 6px' }}>
          Página {currentPage} de {totalPages}
        </span>

        <button
          type="button"
          className="secondary-btn"
          disabled={currentPage === totalPages}
          onClick={onNext}
          data-testid="next-comments-page-btn"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '4px',
            padding: '6px 12px',
            fontSize: '12px',
            opacity: currentPage === totalPages ? 0.5 : 1,
            cursor: currentPage === totalPages ? 'not-allowed' : 'pointer'
          }}
        >
          <span>Próxima</span>
          <ChevronRight size={14} />
        </button>
      </div>
    </div>
  );
}
