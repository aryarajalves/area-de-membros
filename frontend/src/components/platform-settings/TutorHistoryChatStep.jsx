import React from 'react';
import { ArrowLeft, BookOpen, ChevronLeft, ChevronRight, ThumbsUp, ThumbsDown } from 'lucide-react';

export default function TutorHistoryChatStep({
  student,
  lesson,
  items = [],
  pagination = { total: 0, total_pages: 1, page: 1 },
  loading = false,
  onBack,
  onPageChange,
  isLightBg = false,
  textColor = '#f8fafc',
  subTextColor = '#94a3b8',
  cardBg = 'rgba(255, 255, 255, 0.04)',
  cardBorder = '1px solid rgba(255, 255, 255, 0.1)'
}) {
  const currentPage = pagination.page || 1;
  const totalPages = pagination.total_pages || 1;
  const studentName = student?.student_name || student?.name || 'Aluno';

  return (
    <div data-testid="tutor-history-chat-step" style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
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
            data-testid="btn-back-to-lessons"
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
            <span>Voltar para Aulas</span>
          </button>

          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '11.5px', color: '#a855f7', fontWeight: 600 }}>
              <BookOpen size={12} />
              <span>
                {lesson?.course_title}
                {lesson?.module_title ? ` • ${lesson.module_title}` : ''}
              </span>
            </div>
            <div style={{ fontSize: '13.5px', fontWeight: 700, color: textColor }}>
              {lesson?.lesson_title} — {studentName}
            </div>
          </div>
        </div>

        <span style={{ fontSize: '11.5px', color: subTextColor }}>
          Ordem cronológica ({pagination.total} mensagens)
        </span>
      </div>

      {loading ? (
        <div style={{ textAlign: 'center', padding: '40px 0', color: subTextColor, fontSize: '13px' }}>
          Carregando conversa da aula...
        </div>
      ) : items.length === 0 ? (
        <div
          data-testid="tutor-history-chat-empty"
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
          Nenhuma mensagem encontrada nesta aula.
        </div>
      ) : (
        <div data-testid="conversations-list-container" style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
          {items.map((item) => {
            const isUser = item.role === 'user';
            return (
              <div
                key={item.id}
                data-testid={`conversation-item-${item.id}`}
                style={{
                  backgroundColor: isUser
                    ? (isLightBg ? '#eff6ff' : 'rgba(59, 130, 246, 0.08)')
                    : cardBg,
                  border: isUser
                    ? '1px solid rgba(59, 130, 246, 0.25)'
                    : cardBorder,
                  borderRadius: '12px',
                  padding: '14px 16px',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '8px'
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '8px' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    <div
                      style={{
                        width: '26px',
                        height: '26px',
                        borderRadius: '50%',
                        backgroundColor: isUser ? '#3b82f6' : '#7c3aed',
                        display: 'flex',
                        alignItems: 'center',
                        justifyContent: 'center',
                        color: '#fff',
                        fontSize: '11px',
                        fontWeight: 700
                      }}
                    >
                      {isUser ? 'U' : 'IA'}
                    </div>
                    <span style={{ fontSize: '13px', fontWeight: 700, color: textColor }}>
                      {isUser ? studentName : 'Tutor IA 24h'}
                    </span>
                  </div>

                  <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
                    {item.cost_brl > 0 && (
                      <span
                        style={{
                          padding: '2px 8px',
                          borderRadius: '6px',
                          backgroundColor: 'rgba(16, 185, 129, 0.12)',
                          color: '#10b981',
                          border: '1px solid rgba(16, 185, 129, 0.25)',
                          fontSize: '11px',
                          fontWeight: 700
                        }}
                      >
                        R$ {Number(item.cost_brl).toFixed(4)}
                      </span>
                    )}

                    {item.feedback_rating && (
                      <span
                        style={{
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '4px',
                          padding: '2px 8px',
                          borderRadius: '6px',
                          backgroundColor: item.feedback_rating === 'like' ? 'rgba(16, 185, 129, 0.12)' : 'rgba(239, 68, 68, 0.12)',
                          color: item.feedback_rating === 'like' ? '#10b981' : '#ef4444',
                          border: `1px solid ${item.feedback_rating === 'like' ? 'rgba(16, 185, 129, 0.25)' : 'rgba(239, 68, 68, 0.25)'}`,
                          fontSize: '11px',
                          fontWeight: 600
                        }}
                      >
                        {item.feedback_rating === 'like' ? <ThumbsUp size={11} /> : <ThumbsDown size={11} />}
                        <span>{item.feedback_rating === 'like' ? 'Útil' : 'Negativo'}</span>
                      </span>
                    )}

                    <span style={{ fontSize: '11px', color: subTextColor }}>
                      {item.created_at ? new Date(item.created_at).toLocaleString('pt-BR') : ''}
                    </span>
                  </div>
                </div>

                <div
                  style={{
                    backgroundColor: isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.02)',
                    borderRadius: '8px',
                    padding: '10px 12px',
                    fontSize: '13px',
                    color: textColor,
                    lineHeight: 1.5,
                    whiteSpace: 'pre-wrap',
                    wordBreak: 'break-word',
                    border: `1px solid ${isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.05)'}`
                  }}
                >
                  {item.content}
                </div>

                {item.feedback_text && (
                  <div style={{ fontSize: '11.5px', color: '#ef4444', fontStyle: 'italic', paddingLeft: '4px' }}>
                    Motivo da avaliação: "{item.feedback_text}"
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {totalPages > 1 && (
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', paddingTop: '6px' }}>
          <span style={{ fontSize: '12px', color: subTextColor }}>
            Página {currentPage} de {totalPages} ({pagination.total} mensagens)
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
