import React from 'react';
import { ChevronLeft, ChevronRight, BookOpen, MessageSquare, ArrowRight } from 'lucide-react';

export default function TutorHistoryStudentsStep({
  items = [],
  pagination = { total: 0, total_pages: 1, page: 1 },
  loading = false,
  onSelectStudent,
  onPageChange,
  isLightBg = false,
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
  cardBg = 'rgba(255, 255, 255, 0.04)',
  cardBorder = '1px solid rgba(255, 255, 255, 0.1)'
}) {
  if (loading) {
    return (
      <div style={{ textAlign: 'center', padding: '40px 0', color: subTextColor, fontSize: '13px' }}>
        Carregando alunos...
      </div>
    );
  }

  if (items.length === 0) {
    return (
      <div
        data-testid="tutor-conversations-empty"
        style={{
          backgroundColor: cardBg,
          border: cardBorder,
          borderRadius: '12px',
          padding: '36px 20px',
          textAlign: 'center',
          color: subTextColor,
          fontSize: '13.5px'
        }}
      >
        Nenhum aluno encontrado com conversas para os filtros selecionados.
      </div>
    );
  }

  const currentPage = pagination.page || 1;
  const totalPages = pagination.total_pages || 1;

  return (
    <div data-testid="tutor-history-students-step" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))',
          gap: '12px'
        }}
      >
        {items.map((student) => {
          const initial = (student.student_name || student.student_email || 'A').charAt(0).toUpperCase();
          return (
            <button
              key={student.student_id}
              type="button"
              onClick={() => onSelectStudent(student)}
              data-testid={`student-history-btn-${student.student_id}`}
              style={{
                textAlign: 'left',
                backgroundColor: cardBg,
                border: cardBorder,
                borderRadius: '12px',
                padding: '14px 16px',
                display: 'flex',
                flexDirection: 'column',
                gap: '10px',
                cursor: 'pointer',
                transition: 'border-color 0.15s ease, transform 0.15s ease'
              }}
            >
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '10px' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '10px', minWidth: 0 }}>
                  <div
                    style={{
                      width: '34px',
                      height: '34px',
                      borderRadius: '50%',
                      background: 'linear-gradient(135deg, #3b82f6 0%, #7c3aed 100%)',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      color: '#fff',
                      fontSize: '13px',
                      fontWeight: 700,
                      flexShrink: 0
                    }}
                  >
                    {initial}
                  </div>
                  <div style={{ minWidth: 0 }}>
                    <div
                      style={{
                        fontSize: '13.5px',
                        fontWeight: 700,
                        color: textColor,
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap'
                      }}
                    >
                      {student.student_name}
                    </div>
                    <div
                      style={{
                        fontSize: '11.5px',
                        color: subTextColor,
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        whiteSpace: 'nowrap'
                      }}
                    >
                      {student.student_email}
                    </div>
                  </div>
                </div>
                <ArrowRight size={15} color="#a855f7" style={{ flexShrink: 0 }} />
              </div>

              <div style={{ display: 'flex', alignItems: 'center', flexWrap: 'wrap', gap: '6px' }}>
                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '4px',
                    padding: '3px 8px',
                    borderRadius: '6px',
                    backgroundColor: 'rgba(168, 85, 247, 0.14)',
                    color: '#c084fc',
                    border: '1px solid rgba(168, 85, 247, 0.28)',
                    fontSize: '11px',
                    fontWeight: 600
                  }}
                >
                  <BookOpen size={11} />
                  <span>{student.lessons_count} {student.lessons_count === 1 ? 'aula' : 'aulas'}</span>
                </span>

                <span
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '4px',
                    padding: '3px 8px',
                    borderRadius: '6px',
                    backgroundColor: 'rgba(59, 130, 246, 0.14)',
                    color: '#60a5fa',
                    border: '1px solid rgba(59, 130, 246, 0.28)',
                    fontSize: '11px',
                    fontWeight: 600
                  }}
                >
                  <MessageSquare size={11} />
                  <span>{student.messages_count} msgs</span>
                </span>

                {student.total_cost_brl > 0 && (
                  <span
                    style={{
                      padding: '3px 8px',
                      borderRadius: '6px',
                      backgroundColor: 'rgba(16, 185, 129, 0.12)',
                      color: '#10b981',
                      border: '1px solid rgba(16, 185, 129, 0.25)',
                      fontSize: '11px',
                      fontWeight: 700
                    }}
                  >
                    R$ {Number(student.total_cost_brl).toFixed(4)}
                  </span>
                )}
              </div>

              {student.last_message_at && (
                <div style={{ fontSize: '11px', color: subTextColor }}>
                  Última interação: {new Date(student.last_message_at).toLocaleString('pt-BR')}
                </div>
              )}
            </button>
          );
        })}
      </div>

      {totalPages > 1 && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingTop: '6px' }}>
          <span style={{ fontSize: '12px', color: subTextColor }}>
            Página {currentPage} de {totalPages} ({pagination.total} alunos)
          </span>
          <div style={{ display: 'flex', gap: '8px' }}>
            <button
              type="button"
              disabled={currentPage <= 1 || loading}
              onClick={() => onPageChange(Math.max(1, currentPage - 1))}
              data-testid="btn-prev-page"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '4px',
                padding: '6px 12px',
                borderRadius: '6px',
                backgroundColor: isLightBg ? '#f1f5f9' : 'rgba(255, 255, 255, 0.06)',
                border: `1px solid ${isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.1)'}`,
                color: textColor,
                fontSize: '12px',
                cursor: currentPage <= 1 ? 'not-allowed' : 'pointer'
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
                padding: '6px 12px',
                borderRadius: '6px',
                backgroundColor: isLightBg ? '#f1f5f9' : 'rgba(255, 255, 255, 0.06)',
                border: `1px solid ${isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.1)'}`,
                color: textColor,
                fontSize: '12px',
                cursor: currentPage >= totalPages ? 'not-allowed' : 'pointer'
              }}
            >
              <span>Próxima</span>
              <ChevronRight size={14} />
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
