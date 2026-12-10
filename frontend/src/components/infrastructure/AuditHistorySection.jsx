import React from 'react';
import { Trash2, ChevronLeft, ChevronRight, RefreshCw } from 'lucide-react';

export default function AuditHistorySection({
  history,
  total,
  page,
  totalPages,
  loadingHistory,
  activeAudit,
  onSelectAudit,
  onRefresh,
  onPageChange,
  onPromptDelete,
  statusBadgeMap,
  cardBg,
  cardBorder,
  textColor,
  subTextColor,
}) {
  const pageSize = 10;
  const startItem = total === 0 ? 0 : (page - 1) * pageSize + 1;
  const endItem = Math.min(page * pageSize, total);

  return (
    <div style={{ backgroundColor: cardBg, border: cardBorder, borderRadius: '14px', padding: '18px 20px' }} data-testid="audit-history-section">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
        <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, color: textColor }}>
          Histórico de Auditorias ({total})
        </h3>
        <button
          type="button"
          onClick={onRefresh}
          style={{ background: 'transparent', border: cardBorder, color: subTextColor, borderRadius: '8px', padding: '6px 10px', cursor: 'pointer', display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '12px' }}
        >
          <RefreshCw size={13} />
          <span>Atualizar</span>
        </button>
      </div>

      {loadingHistory ? (
        <div style={{ padding: '20px', textAlign: 'center', color: subTextColor }}>Carregando histórico...</div>
      ) : history.length === 0 ? (
        <div style={{ padding: '20px', textAlign: 'center', color: subTextColor, fontSize: '13px' }}>
          Nenhuma auditoria executada ainda. Clique em "Executar Auditoria Agora".
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          {history.map((item) => {
            const st = statusBadgeMap[item.status] || statusBadgeMap.ok;
            const isSelected = activeAudit?.id === item.id;
            return (
              <div
                key={item.id}
                onClick={() => onSelectAudit(item)}
                data-testid={`audit-history-row-${item.id}`}
                style={{
                  padding: '10px 14px', borderRadius: '10px', cursor: 'pointer',
                  border: isSelected ? '1px solid #10b981' : cardBorder,
                  backgroundColor: isSelected ? 'rgba(16, 185, 129, 0.08)' : 'transparent',
                  display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '12px', flexWrap: 'wrap',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
                  <span style={{ backgroundColor: st.bg, color: st.color, padding: '2px 9px', borderRadius: '999px', fontSize: '11px', fontWeight: 700 }}>
                    {st.label}
                  </span>
                  <span style={{ fontSize: '13px', fontWeight: 600 }}>
                    #{item.id} • {item.trigger_type === 'scheduled' ? 'Agendada (24h)' : 'Manual'} • {item.scope === 'all' ? 'Todos os cursos' : item.target_course_title}
                  </span>
                  <span style={{ fontSize: '12px', color: subTextColor }}>
                    {item.total_lessons} aulas • {item.duration_ms} ms
                  </span>
                </div>

                <button
                  type="button"
                  onClick={(e) => { e.stopPropagation(); onPromptDelete(item); }}
                  title="Excluir registro"
                  data-testid={`delete-audit-btn-${item.id}`}
                  style={{ background: 'transparent', border: 'none', color: '#ef4444', cursor: 'pointer', padding: '4px' }}
                >
                  <Trash2 size={15} />
                </button>
              </div>
            );
          })}
        </div>
      )}

      {!loadingHistory && history.length > 0 && (
        <div
          style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginTop: '14px', paddingTop: '12px', borderTop: cardBorder, flexWrap: 'wrap', gap: '10px' }}
          data-testid="audit-history-pagination"
        >
          <span style={{ fontSize: '12.5px', color: subTextColor }}>
            Exibindo {startItem}–{endItem} de {total} • Página {page} de {totalPages}
          </span>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => onPageChange(page - 1)}
              data-testid="audit-prev-page-btn"
              className="secondary-btn"
              style={{ padding: '5px 10px', fontSize: '12px' }}
            >
              <ChevronLeft size={14} /> Anterior
            </button>
            <button
              type="button"
              disabled={page >= totalPages}
              onClick={() => onPageChange(page + 1)}
              data-testid="audit-next-page-btn"
              className="secondary-btn"
              style={{ padding: '5px 10px', fontSize: '12px' }}
            >
              Próxima <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
