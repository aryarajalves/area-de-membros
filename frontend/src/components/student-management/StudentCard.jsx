import React, { useState } from 'react';
import { Mail, MessageCircle, Calendar, BookOpen, ChevronDown, ChevronUp, UserCheck, Clock, Trophy, Tag, CalendarCheck, Bot } from 'lucide-react';
import StudentCourseProgressItem from './StudentCourseProgressItem';
import StudentAccessHistoryModal from './StudentAccessHistoryModal';
import StudentTriggerWebhookModal from './StudentTriggerWebhookModal';
import StudentGamificationHistoryModal from './StudentGamificationHistoryModal';
import StudentAssignTagsModal from './StudentAssignTagsModal';
import StudentRpgLevelBadge from './StudentRpgLevelBadge';
import StudentAiTutorModal from './StudentAiTutorModal';
import { ENGAGEMENT_TIERS, getEngagementTierFromPercent, EngagementSignalBars } from './StudentEngagementCard';
import { formatBrasiliaDateTime, getNearestCourseRenewal } from './studentDateUtils';
import ZodiacBadge from '../common/ZodiacBadge';
import OnlineStatusBadge, { OnlineStatusDot } from '../common/OnlineStatusBadge';
import useIsAstrologyPlatform from '../../hooks/useIsAstrologyPlatform';

export default function StudentCard({ student, isLightBg, onRefreshStudents, isSelected = false, onToggleSelect }) {
  const isAstrology = useIsAstrologyPlatform();
  const [expanded, setExpanded] = useState(false);
  const [selectedCourseForHistory, setSelectedCourseForHistory] = useState(null);
  const [selectedCourseForWebhook, setSelectedCourseForWebhook] = useState(null);
  const [showGamificationModal, setShowGamificationModal] = useState(false);
  const [showAssignTagsModal, setShowAssignTagsModal] = useState(false);
  const [showAiTutorModal, setShowAiTutorModal] = useState(false);

  const cardBg = isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.035)';
  const cardBorder = isLightBg ? '1px solid #e2e8f0' : '1px solid rgba(255, 255, 255, 0.08)';
  const textTitle = isLightBg ? '#0f172a' : '#f8fafc';
  const textMuted = isLightBg ? '#64748b' : '#94a3b8';

  const initial = (student.name || 'A').charAt(0).toUpperCase();

  const formatDateTime = (dateStr) => formatBrasiliaDateTime(dateStr);

  const getWhatsAppUrl = (rawPhone) => {
    if (!rawPhone) return '#';
    const digits = rawPhone.replace(/\D/g, '');
    const fullDigits = digits.length <= 11 ? `55${digits}` : digits;
    return `https://wa.me/${fullDigits}`;
  };

  return (
    <div
      className="student-card"
      style={{ backgroundColor: cardBg, border: isSelected ? '1px solid rgba(168, 85, 247, 0.6)' : cardBorder, borderRadius: '12px', padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: '16px', boxShadow: isLightBg ? '0 1px 3px rgba(0,0,0,0.05)' : '0 4px 20px rgba(0,0,0,0.2)', transition: 'all 0.2s ease' }}
      data-testid={`student-card-${student.id}`}
    >
      {/* Cabeçalho do Aluno: Avatar, Nome, E-mail, Status e Progresso Geral */}
      <div
        className="student-card-header"
        style={{
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          flexWrap: 'wrap',
          gap: '16px',
        }}
      >
        <div
          data-testid={`student-card-identity-${student.id}`}
          style={{ display: 'flex', alignItems: 'flex-start', gap: '14px', flex: '1 1 auto', minWidth: 0 }}
        >
          {onToggleSelect && <input type="checkbox" checked={isSelected} onChange={() => onToggleSelect(student.id)} aria-label={`Selecionar ${student.name}`} data-testid={`select-student-checkbox-${student.id}`} style={{ width: '17px', height: '17px', marginTop: '15px', cursor: 'pointer', accentColor: '#8b5cf6', flexShrink: 0 }} />}
          <div style={{ position: 'relative', width: '48px', height: '48px', flexShrink: 0 }}>
            {student.avatar_url ? (
              <img
                src={student.avatar_url}
                alt={student.name}
                style={{
                  width: '48px',
                  height: '48px',
                  borderRadius: '50%',
                  objectFit: 'cover',
                  boxShadow: '0 2px 8px rgba(0, 0, 0, 0.3)',
                }}
              />
            ) : (
              <div
                style={{
                  width: '48px',
                  height: '48px',
                  minWidth: '48px',
                  minHeight: '48px',
                  flexShrink: 0,
                  borderRadius: '50%',
                  background: 'linear-gradient(135deg, #3b82f6 0%, #1d4ed8 100%)',
                  color: '#ffffff',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  fontSize: '1.25rem',
                  fontWeight: 700,
                  boxShadow: '0 2px 8px rgba(59, 130, 246, 0.3)',
                }}
              >
                {initial}
              </div>
            )}
            <OnlineStatusDot isOnline={student.is_online} size={12} />
          </div>

          <div style={{ flex: 1, minWidth: 0 }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px', flexWrap: 'wrap' }}>
              <h3 style={{ margin: 0, fontSize: '1.1rem', fontWeight: 600, color: textTitle, wordBreak: 'break-word' }}>
                {student.name}
              </h3>
              <span
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                  padding: '2px 8px',
                  borderRadius: '999px',
                  fontSize: '0.72rem',
                  fontWeight: 600,
                  backgroundColor: student.is_active ? 'rgba(16, 185, 129, 0.15)' : 'rgba(239, 68, 68, 0.15)',
                  color: student.is_active ? '#34d399' : '#f87171',
                  border: `1px solid ${student.is_active ? 'rgba(16, 185, 129, 0.3)' : 'rgba(239, 68, 68, 0.3)'}`,
                  flexShrink: 0,
                }}
              >
                <UserCheck size={11} />
                {student.is_active ? 'Aluno Ativo' : 'Inativo'}
              </span>

              <OnlineStatusBadge isOnline={student.is_online} lastSeenAt={student.last_seen_at} size="sm" />

              {isAstrology && student.birth_date && (
                <ZodiacBadge birthDate={student.birth_date} size="sm" />
              )}
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '12px', flexWrap: 'wrap', marginTop: '4px', fontSize: '0.82rem', color: textMuted }}>
              <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', wordBreak: 'break-all' }}>
                <Mail size={13} style={{ flexShrink: 0 }} /> {student.email}
              </span>
              {student.phone && (
                <a
                  href={getWhatsAppUrl(student.phone)}
                  target="_blank"
                  rel="noopener noreferrer"
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '5px',
                    color: '#22c55e',
                    textDecoration: 'none',
                    fontWeight: 500,
                    whiteSpace: 'nowrap',
                  }}
                  title="Conversar no WhatsApp"
                  data-testid={`student-phone-${student.id}`}
                >
                  <MessageCircle size={13} style={{ flexShrink: 0 }} /> {student.phone}
                </a>
              )}
              <span
                style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', whiteSpace: 'nowrap' }}
                title="Data e horário em que virou aluno"
                data-testid={`student-created-at-${student.id}`}
              >
                <Clock size={13} style={{ flexShrink: 0 }} /> Aluno desde: {formatDateTime(student.created_at)}
              </span>
            </div>

            {/* Etiquetas do Aluno */}
            <div style={{ display: 'flex', alignItems: 'center', gap: '6px', flexWrap: 'wrap', marginTop: '6px' }}>
              {(student.tags || []).map((t) => (
                <span
                  key={t.id}
                  style={{
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '5px',
                    padding: '2px 8px',
                    borderRadius: '999px',
                    fontSize: '0.72rem',
                    fontWeight: 600,
                    backgroundColor: `${t.color || '#3b82f6'}1a`,
                    color: t.color || '#3b82f6',
                    border: `1px solid ${t.color || '#3b82f6'}40`,
                    flexShrink: 0,
                  }}
                  data-testid={`student-tag-${student.id}-${t.id}`}
                >
                  <span style={{ width: '5px', height: '5px', borderRadius: '50%', backgroundColor: t.color || '#3b82f6' }} />
                  {t.name}
                </span>
              ))}
              <button
                type="button"
                onClick={() => setShowAssignTagsModal(true)}
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '5px',
                  padding: '3px 9px',
                  borderRadius: '999px',
                  fontSize: '0.74rem',
                  fontWeight: 600,
                  backgroundColor: isLightBg ? 'rgba(139, 92, 246, 0.1)' : 'rgba(139, 92, 246, 0.15)',
                  border: '1px solid rgba(139, 92, 246, 0.4)',
                  color: isLightBg ? '#7c3aed' : '#c4b5fd',
                  cursor: 'pointer',
                  transition: 'all 0.15s ease',
                  flexShrink: 0,
                }}
                title="Atribuir ou criar etiquetas manualmente para este aluno"
                data-testid={`edit-student-tags-btn-${student.id}`}
              >
                <Tag size={11} /> + Etiqueta
              </button>
            </div>

          </div>
        </div>

        {/* Resumo do Progresso Geral do Aluno e Conquistas */}
        <div
          className="student-card-metrics"
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '12px',
            flexWrap: 'wrap',
          }}
        >
          {/* Badge de Pontos no Ranking de Conquistas */}
          <StudentRpgLevelBadge
            totalPoints={student.total_points ?? 0}
            onClick={() => setShowGamificationModal(true)}
            isLightBg={isLightBg}
            studentId={student.id}
          />

          <button
            type="button"
            onClick={() => setShowGamificationModal(true)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 12px',
              borderRadius: '8px',
              backgroundColor: isLightBg ? 'rgba(234, 179, 8, 0.12)' : 'rgba(234, 179, 8, 0.1)',
              border: '1px solid rgba(234, 179, 8, 0.35)',
              color: '#eab308',
              fontSize: '0.82rem',
              fontWeight: 700,
              cursor: 'pointer',
              transition: 'all 0.2s ease',
              boxShadow: '0 0 10px rgba(234, 179, 8, 0.15)',
              flexShrink: 0,
            }}
            title="Clique para ver o histórico completo de pontos e conquistas no ranking"
            data-testid={`student-gamification-points-btn-${student.id}`}
          >
            <Trophy size={14} color="#eab308" />
            <span>{student.total_points ?? 0} pts</span>
          </button>

          <button
            type="button"
            onClick={() => setShowGamificationModal(true)}
            style={{
              background: isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.05)',
              border: isLightBg ? '1px solid #cbd5e1' : '1px solid rgba(255, 255, 255, 0.12)',
              borderRadius: '8px',
              padding: '6px 12px',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              cursor: 'pointer',
              color: isLightBg ? '#0f172a' : '#f8fafc',
              fontSize: '0.82rem',
              fontWeight: 600,
              transition: 'all 0.2s ease',
              flexShrink: 0,
            }}
            title="Abrir histórico de pontos do ranking de conquistas"
            data-testid={`open-gamification-history-btn-${student.id}`}
          >
            <Trophy size={14} color="#eab308" />
            <span>Pontos & Conquistas</span>
          </button>

          {/* Badge de Eventos Confirmados */}
          <div
            data-testid={`student-confirmed-events-badge-${student.id}`}
            title="Quantidade de eventos com presença confirmada por este aluno"
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 12px',
              borderRadius: '8px',
              backgroundColor: isLightBg ? 'rgba(56, 189, 248, 0.12)' : 'rgba(56, 189, 248, 0.1)',
              border: '1px solid rgba(56, 189, 248, 0.35)',
              color: '#38bdf8',
              fontSize: '0.82rem',
              fontWeight: 700,
              boxShadow: '0 0 10px rgba(56, 189, 248, 0.15)',
              flexShrink: 0,
            }}
          >
            <CalendarCheck size={14} color="#38bdf8" />
            <span>
              {student.confirmed_events_count ?? 0}{' '}
              {(student.confirmed_events_count ?? 0) === 1 ? 'evento confirmado' : 'eventos confirmados'}
            </span>
          </div>

          <button
            type="button"
            onClick={() => setShowAiTutorModal(true)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              padding: '6px 12px',
              borderRadius: '8px',
              backgroundColor: student.ai_tutor_active ? 'rgba(124, 58, 237, 0.16)' : 'rgba(255, 255, 255, 0.05)',
              border: student.ai_tutor_active ? '1px solid rgba(168, 85, 247, 0.45)' : '1px solid rgba(255, 255, 255, 0.12)',
              color: student.ai_tutor_active ? '#c084fc' : textMuted,
              fontSize: '0.82rem',
              fontWeight: 700,
              cursor: 'pointer',
              flexShrink: 0,
              boxShadow: student.ai_tutor_active ? '0 0 10px rgba(124, 58, 237, 0.2)' : 'none'
            }}
            title="Gerenciar acesso e consumo do Tutor IA deste aluno"
            data-testid={`student-ai-tutor-btn-${student.id}`}
          >
            <Bot size={14} color={student.ai_tutor_active ? '#c084fc' : textMuted} />
            <span>{student.ai_tutor_active ? 'Tutor IA Ativo' : 'Tutor IA'}</span>
          </button>

          {(() => {
            const engTier = ENGAGEMENT_TIERS[getEngagementTierFromPercent(student.overall_progress_percent || 0)];
            return (
              <div
                data-testid={`student-engagement-badge-${student.id}`}
                title={`Engajamento ${engTier.label} (${engTier.range}) baseado no progresso geral`}
                style={{ display: 'inline-flex', alignItems: 'center', gap: '7px', padding: '5px 10px', borderRadius: '8px', backgroundColor: engTier.bg, border: `1px solid ${engTier.color}44`, flexShrink: 0 }}
              >
                <EngagementSignalBars
                  bars={engTier.bars}
                  color={engTier.color}
                  inactiveColor={isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.15)'}
                  heights={[7, 11, 15]}
                  barWidth={3.5}
                  gap={2.5}
                />
                <span style={{ fontSize: '0.78rem', fontWeight: 600, color: engTier.color }}>
                  Engajamento: {engTier.label}
                </span>
              </div>
            );
          })()}

          {(() => {
            const renewal = getNearestCourseRenewal(student.courses);
            if (!renewal) return null;
            return (
              <span data-testid={`student-renewal-badge-${student.id}`} title={renewal.courseTitle ? `Curso: ${renewal.courseTitle}` : 'Acesso sem data de expiração'} style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', padding: '5px 10px', borderRadius: '8px', backgroundColor: renewal.bg, border: `1px solid ${renewal.color}44`, color: renewal.color, fontSize: '0.78rem', fontWeight: 600, flexShrink: 0 }}>
                <Clock size={12} /> {renewal.text}
              </span>
            );
          })()}

          <div style={{ textAlign: 'right', flexShrink: 0 }}>
            <div style={{ fontSize: '0.78rem', color: textMuted }}>Progresso Geral</div>
            <div style={{ fontSize: '1.15rem', fontWeight: 700, color: '#38bdf8' }}>
              {student.overall_progress_percent}%
            </div>
          </div>

          <button
            type="button"
            onClick={() => setExpanded(!expanded)}
            style={{
              background: 'transparent',
              border: isLightBg ? '1px solid #cbd5e1' : '1px solid rgba(255, 255, 255, 0.12)',
              borderRadius: '8px',
              padding: '6px 12px',
              display: 'flex',
              alignItems: 'center',
              gap: '6px',
              cursor: 'pointer',
              color: textMuted,
              fontSize: '0.82rem',
              transition: 'all 0.2s ease',
              flexShrink: 0,
            }}
            data-testid={`toggle-courses-btn-${student.id}`}
          >
            <BookOpen size={14} />
            <span>
              {student.total_courses} {student.total_courses === 1 ? 'curso' : 'cursos'}
            </span>
            {expanded ? <ChevronUp size={15} /> : <ChevronDown size={15} />}
          </button>
        </div>
      </div>

      {/* Lista de Cursos Vinculados com Progresso Individual */}
      {expanded && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '10px', marginTop: '4px' }}>
          {student.courses && student.courses.length > 0 ? (
            student.courses.map((course) => (
              <StudentCourseProgressItem
                key={course.course_id}
                course={course}
                isLightBg={isLightBg}
                onOpenHistory={(c) => setSelectedCourseForHistory(c)}
                onOpenTriggerWebhook={(c) => setSelectedCourseForWebhook(c)}
              />
            ))
          ) : (
            <div
              style={{
                padding: '16px',
                textAlign: 'center',
                backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.02)',
                border: isLightBg ? '1px dashed #cbd5e1' : '1px dashed rgba(255, 255, 255, 0.1)',
                borderRadius: '8px',
                color: textMuted,
                fontSize: '0.85rem',
              }}
            >
              Nenhum curso liberado para este aluno ainda.
            </div>
          )}
        </div>
      )}

      {/* Modal de Histórico de Acesso do Aluno ao Curso */}
      <StudentAccessHistoryModal
        isOpen={Boolean(selectedCourseForHistory)}
        onClose={() => setSelectedCourseForHistory(null)}
        student={student}
        course={selectedCourseForHistory}
        isLightBg={isLightBg}
      />

      {/* Modal de Disparo Manual de Integração/Webhook */}
      <StudentTriggerWebhookModal
        isOpen={Boolean(selectedCourseForWebhook)}
        onClose={() => setSelectedCourseForWebhook(null)}
        student={student}
        course={selectedCourseForWebhook}
        isLightBg={isLightBg}
      />

      {/* Modal de Histórico de Pontos e Conquistas do Aluno */}
      <StudentGamificationHistoryModal
        isOpen={showGamificationModal}
        onClose={() => setShowGamificationModal(false)}
        student={student}
        isLightBg={isLightBg}
      />

      {/* Modal de Atribuição de Etiquetas */}
      <StudentAssignTagsModal
        isOpen={showAssignTagsModal}
        onClose={() => setShowAssignTagsModal(false)}
        student={student}
        onSuccess={() => {
          if (onRefreshStudents) onRefreshStudents();
        }}
      />

      {/* Modal de Gestão do Tutor IA */}
      <StudentAiTutorModal
        isOpen={showAiTutorModal}
        onClose={() => setShowAiTutorModal(false)}
        student={student}
        isLightBg={isLightBg}
        onStudentUpdated={() => {
          if (onRefreshStudents) onRefreshStudents();
        }}
      />
    </div>
  );
}
