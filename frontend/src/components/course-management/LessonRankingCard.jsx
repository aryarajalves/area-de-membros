import React from 'react';
import {
  Star,
  CheckCircle2,
  MessageSquare,
  Bot,
  Flag,
  ExternalLink,
  ThumbsUp,
  ThumbsDown,
} from 'lucide-react';

export default function LessonRankingCard({
  item,
  sortBy,
  onlyAlerts,
  isLightBg,
  textColor,
  subTextColor,
  cardBg,
  cardBorder,
  onViewRatings,
  onOpenLesson,
}) {
  const isTop3 = sortBy !== 'worst' && !onlyAlerts && item.rank <= 3 && item.total_ratings > 0;
  const rankBadgeColor =
    item.rank === 1 ? '#eab308' : item.rank === 2 ? '#cbd5e1' : item.rank === 3 ? '#d97706' : '#64748b';

  return (
    <div
      data-testid={`ranking-lesson-card-${item.lesson_id}`}
      className="table-card"
      style={{
        backgroundColor: cardBg,
        border: item.is_alert ? '1px solid rgba(239, 68, 68, 0.35)' : cardBorder,
        padding: '16px',
        display: 'flex',
        flexDirection: 'column',
        gap: '12px',
      }}
    >
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', gap: '12px', flexWrap: 'wrap' }}>
        <div style={{ display: 'flex', alignItems: 'flex-start', gap: '12px', minWidth: 0, flex: 1 }}>
          <div
            style={{
              minWidth: '38px',
              height: '38px',
              borderRadius: '10px',
              backgroundColor: isTop3 ? 'rgba(234, 179, 8, 0.14)' : 'rgba(255, 255, 255, 0.05)',
              border: `1px solid ${isTop3 ? rankBadgeColor : 'rgba(255,255,255,0.1)'}`,
              color: isTop3 ? rankBadgeColor : subTextColor,
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              fontWeight: 800,
              fontSize: '13.5px',
              flexShrink: 0,
            }}
          >
            #{item.rank}
          </div>

          <div style={{ minWidth: 0 }}>
            <div style={{ fontSize: '11.5px', color: subTextColor, marginBottom: '2px' }}>
              {item.course_title} • {item.module_title}
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <h3 style={{ margin: 0, fontSize: '15px', fontWeight: 700, color: textColor }}>
                {item.lesson_title}
              </h3>
              {item.is_alert && (
                <span
                  style={{
                    fontSize: '11px',
                    fontWeight: 700,
                    padding: '2px 8px',
                    borderRadius: '999px',
                    backgroundColor: 'rgba(239, 68, 68, 0.15)',
                    color: '#f87171',
                    border: '1px solid rgba(239, 68, 68, 0.35)',
                  }}
                >
                  Atenção / Alerta
                </span>
              )}
            </div>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
          <div
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 12px',
              borderRadius: '999px',
              backgroundColor: 'rgba(234, 179, 8, 0.12)',
              border: '1px solid rgba(234, 179, 8, 0.3)',
              color: '#facc15',
              fontSize: '13px',
              fontWeight: 700,
            }}
          >
            <Star size={14} fill="#eab308" color="#eab308" />
            <span>{item.average_rating}</span>
            <span style={{ fontSize: '11.5px', color: subTextColor, fontWeight: 500 }}>
              ({item.total_ratings} {item.total_ratings === 1 ? 'voto' : 'votos'} • Score {item.weighted_score})
            </span>
          </div>

          <button
            type="button"
            className="secondary-btn"
            onClick={() => onViewRatings({ courseId: item.course_id, lessonId: item.lesson_id })}
            data-testid={`view-ratings-btn-${item.lesson_id}`}
            style={{ fontSize: '12px', padding: '6px 10px' }}
          >
            Ver avaliações
          </button>

          {onOpenLesson && (
            <button
              type="button"
              className="primary-btn"
              onClick={() =>
                onOpenLesson({
                  courseId: item.course_id,
                  moduleId: item.module_id,
                  lessonId: item.lesson_id,
                })
              }
              data-testid={`open-ranked-lesson-btn-${item.lesson_id}`}
              style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontSize: '12px', padding: '6px 12px' }}
            >
              <ExternalLink size={13} />
              <span>Abrir Aula</span>
            </button>
          )}
        </div>
      </div>

      {/* Sinais Pedagógicos */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', fontSize: '12px' }}>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', padding: '4px 10px', borderRadius: '8px', backgroundColor: 'rgba(34, 197, 94, 0.1)', color: '#4ade80' }}>
          <CheckCircle2 size={13} />
          <span>{item.completions_count} conclusões</span>
        </span>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', padding: '4px 10px', borderRadius: '8px', backgroundColor: 'rgba(56, 189, 248, 0.1)', color: '#38bdf8' }}>
          <MessageSquare size={13} />
          <span>{item.lesson_comments_count} comentários na aula</span>
        </span>
        <span style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', padding: '4px 10px', borderRadius: '8px', backgroundColor: 'rgba(139, 92, 246, 0.12)', color: '#c4b5fd' }}>
          <Bot size={13} />
          <span>{item.tutor_questions_count} dúvidas no Tutor IA</span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '3px', color: '#4ade80' }}>
            <ThumbsUp size={11} /> {item.tutor_likes_count}
          </span>
          <span style={{ display: 'inline-flex', alignItems: 'center', gap: '3px', color: '#f87171' }}>
            <ThumbsDown size={11} /> {item.tutor_dislikes_count}
          </span>
        </span>
        <span
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '5px',
            padding: '4px 10px',
            borderRadius: '8px',
            backgroundColor: item.open_reports_count > 0 ? 'rgba(239, 68, 68, 0.14)' : 'rgba(255, 255, 255, 0.05)',
            color: item.open_reports_count > 0 ? '#f87171' : subTextColor,
          }}
        >
          <Flag size={13} />
          <span>{item.open_reports_count} relatos abertos ({item.total_reports_count} total)</span>
        </span>
      </div>

      {/* Comentários Recentes das Estrelas */}
      {item.recent_rating_comments && item.recent_rating_comments.length > 0 && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '6px', paddingTop: '4px' }}>
          {item.recent_rating_comments.map((rc) => (
            <div
              key={rc.id}
              style={{
                fontSize: '12px',
                color: isLightBg ? '#334155' : '#cbd5e1',
                backgroundColor: isLightBg ? '#f8fafc' : 'rgba(15, 23, 42, 0.5)',
                border: cardBorder,
                borderRadius: '8px',
                padding: '7px 10px',
              }}
            >
              <strong style={{ color: '#facc15' }}>{rc.rating}★</strong>{' '}
              <strong>{rc.user_name}:</strong> "{rc.comment}"
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
