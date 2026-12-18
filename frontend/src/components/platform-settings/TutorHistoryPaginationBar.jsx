import React from 'react';
import { ChevronLeft, ChevronRight } from 'lucide-react';

const PAGE_SIZE_OPTIONS = [5, 10, 15, 20, 50];

/**
 * Barra de paginação padronizada para as 3 etapas do Histórico do Tutor IA
 * (Alunos, Aulas e Conversa). Exibe sempre que houver ao menos 1 item.
 */
export default function TutorHistoryPaginationBar({
  pagination = { total: 0, total_pages: 1, page: 1, limit: 20 },
  itemLabel = 'itens',
  loading = false,
  onPageChange,
  onLimitChange,
  isLightBg = false,
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
  cardBorder = '1px solid rgba(255, 255, 255, 0.1)',
}) {
  const total = pagination.total ?? 0;
  if (total <= 0) return null;

  const currentPage = pagination.page || 1;
  const totalPages = pagination.total_pages || 1;
  const currentLimit = pagination.limit || 20;

  return (
    <div
      data-testid="tutor-history-pagination"
      style={{
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'space-between',
        flexWrap: 'wrap',
        gap: '10px',
        paddingTop: '10px',
        borderTop: `1px solid ${isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.08)'}`,
      }}
    >
      <span style={{ fontSize: '12px', color: subTextColor }}>
        Página {currentPage} de {totalPages} ({total} {itemLabel})
      </span>

      <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
        {onLimitChange && (
          <label
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '12px',
              color: subTextColor,
            }}
          >
            <span>Exibir:</span>
            <select
              value={currentLimit}
              disabled={loading}
              onChange={(e) => onLimitChange(Number(e.target.value))}
              data-testid="select-history-page-size"
              aria-label="Quantidade por página"
              style={{
                padding: '5px 8px',
                borderRadius: '6px',
                border: cardBorder,
                backgroundColor: isLightBg ? '#ffffff' : '#0f172a',
                color: textColor,
                fontSize: '12px',
                cursor: loading ? 'not-allowed' : 'pointer',
              }}
            >
              {PAGE_SIZE_OPTIONS.map((opt) => (
                <option key={opt} value={opt}>
                  {opt} por página
                </option>
              ))}
            </select>
          </label>
        )}

        <div style={{ display: 'flex', gap: '6px' }}>
          <button
            type="button"
            disabled={currentPage <= 1 || loading}
            onClick={() => onPageChange(Math.max(1, currentPage - 1))}
            data-testid="btn-prev-page"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              padding: '6px 10px',
              borderRadius: '6px',
              border: cardBorder,
              backgroundColor: 'transparent',
              color: currentPage <= 1 ? subTextColor : textColor,
              fontSize: '12px',
              opacity: currentPage <= 1 ? 0.5 : 1,
              cursor: currentPage <= 1 ? 'not-allowed' : 'pointer',
            }}
          >
            <ChevronLeft size={14} />
            <span>Anterior</span>
          </button>
          <button
            type="button"
            disabled={currentPage >= totalPages || loading}
            onClick={() => onPageChange(currentPage + 1)}
            data-testid="btn-next-page"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '4px',
              padding: '6px 10px',
              borderRadius: '6px',
              border: cardBorder,
              backgroundColor: 'transparent',
              color: currentPage >= totalPages ? subTextColor : textColor,
              fontSize: '12px',
              opacity: currentPage >= totalPages ? 0.5 : 1,
              cursor: currentPage >= totalPages ? 'not-allowed' : 'pointer',
            }}
          >
            <span>Próxima</span>
            <ChevronRight size={14} />
          </button>
        </div>
      </div>
    </div>
  );
}
