import React from 'react';
import { ArrowLeft, ArrowRight, BookOpen, ChevronLeft, ChevronRight, MessageSquare } from 'lucide-react';

export default function TutorHistoryLessonsStep({
  student,
  items = [],
  pagination = { total: 0, total_pages: 1, page: 1 },
  loading = false,
  onBack,
  onSelectLesson,
  onPageChange,
  isLightBg = false,
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
  cardBg = 'rgba(255, 255, 255, 0.04)',
  cardBorder = '1px solid rgba(255, 255, 255, 0.1)'
}) {
  const currentPage = pagination.page || 1;
  const totalPages = pagination.total_pages || 1;

  return (
    <div data-testid="tutor-history-lessons-step" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
      <div
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '10px',
          backgroundColor: cardBg,
          border: cardBorder,
          borderRadius: '10px',
          padding: '10px 14px'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={onBack}
            data-testid="btn-back-to-students"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 12px',
              borderRadius: '8px',
              backgroundColor: isLightBg ? '#f1f5f9' : 'rgba(255, 255, 255, 0.08)',
              border: `1px solid ${isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.14)'}`,
              color: textColor,
              fontSize: '12px',
              fontWeight: 600,
              cursor: 'pointer'
            }}
          >
            <ArrowLeft size={14} />
            <span>Voltar para Alunos</span>
          </button>

          <div>
            <div style={{ fontSize: '13.5px', fontWeight: 700, color: textColor }}>
              {student?.student_name || student?.name}
            </div>
            <div style={{ fontSize: '11.5px', color: subTextColor }}>
              {student?.student_email || student?.email}
            </div>
          </div>
        </div>

        <span style={{ fontSize: '12px', color: subTextColor }}>
          Selecione uma aula para ver a conversa completa
        </span>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: '40px 0', color: subTextColor, fontSize: '13px' }}>
          Carregando aulas do aluno...
        </div>
      ) : items.length === 0 ? (
        <div
          data-testid="tutor-history-lessons-empty"
          style={{
            backgroundColor: cardBg,
            border: cardBorder,
            borderRadius: '12px',
            padding: '32px 20px',
            textAlign: 'center',
            color: subTextColor,
            fontSize: '13.5px'
          }}
        >
          Nenhuma aula encontrada para este aluno com os filtros selecionados.
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
          {items.map((item) => {
            const lessonKey = `${item.course_id}-${item.lesson_id ?? 'general'}`;
            return (
              <button
                key={lessonKey}
                type="button"
                onClick={() => onSelectLesson(item)}
                data-testid={`lesson-history-btn-${lessonKey}`}
                style={{
                  textAlign: 'left',
                  backgroundColor: cardBg,
                  border: cardBorder,
                  borderRadius: '12px',
                  padding: '14px 16px',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'space-between',
                  gap: '12px',
                  flexWrap: 'wrap',
                  cursor: 'pointer'
                }}
              >
                <div style={{ display: 'flex', flexDirection: 'column', gap: '4px', minWidth: '220px', flex: 1 }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11.5px', color: '#a855f7', fontWeight: 600 }}>
                    <BookOpen size={13} />
                    <span>
                      {item.course_title}
                      {item.module_title ? ` • ${item.module_title}` : ''}
                    </span>
                  </div>
                  <div style={{ fontSize: '14px', fontWeight: 700, color: textColor }}>
                    {item.lesson_title}
                  </div>
                  {item.last_message_at && (
                    <div style={{ fontSize: '11px', color: subTextColor }}>
                      Última mensagem: {new Date(item.last_message_at).toLocaleString('pt-BR')}
                    </div>
                  )}
                </div>

                <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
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
                    <span>{item.messages_count} msgs</span>
                  </span>

                  {item.total_cost_brl > 0 && (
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
                      R$ {Number(item.total_cost_brl).toFixed(4)}
                    </span>
                  )}

                  <ArrowRight size={15} color="#a855f7" />
                </div>
              </button>
            );
          })}
        </div>
      )}

      {totalPages > 1 && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingTop: '6px' }}>
          <span style={{ fontSize: '12px', color: subTextColor }}>
            Página {currentPage} de {totalPages} ({pagination.total} aulas)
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
