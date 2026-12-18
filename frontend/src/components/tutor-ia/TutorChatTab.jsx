import React from 'react';
import { Sparkles } from 'lucide-react';
import TutorMessageItem from './TutorMessageItem';
import TutorInputBar from './TutorInputBar';
import TutorPaywallCard from './TutorPaywallCard';
import TutorQuickPrompts from './TutorQuickPrompts';
import TutorChatHeader from './TutorChatHeader';
import TutorFeedbackModal from './TutorFeedbackModal';
import TutorSaveNoteModal from './TutorSaveNoteModal';
import TutorExportChatModal from './TutorExportChatModal';
import TutorEmptyState from './TutorEmptyState';
import TutorMaintenanceBanner from './TutorMaintenanceBanner';
import TutorConfirmNavigateLessonModal from './TutorConfirmNavigateLessonModal';
import TutorClearHistoryModal from './TutorClearHistoryModal';
import TutorRagIndexingModal from './TutorRagIndexingModal';
import { useTutorChatTab } from './useTutorChatTab';

export default function TutorChatTab({
  courseId,
  lessonId,
  videoId = null,
  currentUser,
  isLightBg = false,
  onSeekTime,
  onSelectLesson
}) {
  const isManager = currentUser?.role === 'admin' || currentUser?.role === 'superadmin';
  const {
    messages,
    loading,
    initialLoading,
    indexingRag,
    suggestedQuestions,
    showPromptChips,
    setShowPromptChips,
    feedbackModalTarget,
    saveNoteModalTarget,
    isExportModalOpen,
    setIsExportModalOpen,
    pendingNavigateLesson,
    setPendingNavigateLesson,
    isClearModalOpen,
    setIsClearModalOpen,
    clearingHistory,
    quota,
    messagesContainerRef,
    messagesEndRef,
    fetchStatusAndHistory,
    handleSendMessage,
    handleConfirmClearHistory,
    handleIndexRagLesson,
    handleSelectRelatedLesson,
    handleConfirmNavigateLesson,
    handleOpenFeedbackModal,
    handleCloseFeedbackModal,
    handleOpenSaveNoteModal,
    handleCloseSaveNoteModal,
    handleSubmitFeedback,
  } = useTutorChatTab({ courseId, lessonId, videoId, onSelectLesson });

  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#475569' : '#94a3b8';
  const borderColor = isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.08)';
  if (!isManager && quota.is_visible === false) return null;

  return (
    <div
      data-testid="tutor-chat-tab-container"
      style={{
        display: 'flex',
        flexDirection: 'column',
        minHeight: '440px',
        marginTop: '16px',
        gap: '12px'
      }}
    >
      {/* Cabeçalho do Tutor IA */}
      <TutorChatHeader
        tutorName={quota.tutor_name}
        textColor={textColor}
        subTextColor={subTextColor}
        borderColor={borderColor}
        hasMessages={messages.length > 0}
        onClearHistory={() => setIsClearModalOpen(true)}
        onRefresh={fetchStatusAndHistory}
        onExportChat={() => setIsExportModalOpen(true)}
        isManager={isManager}
        indexingRag={indexingRag}
        onIndexRagLesson={handleIndexRagLesson}
        ragIndexed={Boolean(quota.lesson_rag_indexed)}
        ragChunksCount={quota.lesson_rag_chunks_count || 0}
        ragStatus={quota.lesson_rag_status}
        partsCount={quota.lesson_parts_count || 1}
        indexedPartsCount={quota.lesson_rag_indexed_parts || 0}
      />

      {/* Banner de Manutenção ou Trava de Assinatura quando cota é atingida */}
      {quota.is_in_maintenance ? (
        <TutorMaintenanceBanner
          message={quota.maintenance_message}
          isManager={isManager}
          isLightBg={isLightBg}
        />
      ) : (
        !quota.can_ask && (
          <TutorPaywallCard
            checkoutUrl={quota.sales_checkout_url}
            monthlyPrice={quota.monthly_price_brl}
            isLightBg={isLightBg}
          />
        )
      )}

      {/* Lista de Mensagens */}
      <div
        ref={messagesContainerRef}
        data-testid="tutor-messages-scroll-area"
        style={{
          flex: 1,
          overflowY: 'auto',
          maxHeight: '480px',
          paddingRight: '6px',
          display: 'flex',
          flexDirection: 'column',
          gap: '8px'
        }}
      >
        {initialLoading ? (
          <div style={{ textAlign: 'center', padding: '40px 0', color: subTextColor, fontSize: '13px' }}>
            <span>Carregando Tutor IA...</span>
          </div>
        ) : messages.length === 0 ? (
          <TutorEmptyState
            textColor={textColor}
            subTextColor={subTextColor}
            suggestedQuestions={suggestedQuestions}
            onSelectQuestion={handleSendMessage}
            disabled={loading || !quota.can_ask}
            isLightBg={isLightBg}
            tutorName={quota.tutor_name}
          />
        ) : (
          messages.map((m) => (
            <TutorMessageItem
              key={m.id || m.created_at}
              message={m}
              tutorName={quota.tutor_name || 'Tutor IA 24h'}
              onSeekTime={onSeekTime}
              onSelectRelatedLesson={handleSelectRelatedLesson}
              onFeedback={handleSubmitFeedback}
              onRequestDislikeFeedback={handleOpenFeedbackModal}
              onSaveToNotes={handleOpenSaveNoteModal}
              isLightBg={isLightBg}
            />
          ))
        )}
        <div ref={messagesEndRef} />
      </div>

      {/* Sugestões Rápidas Retráteis quando já existem mensagens */}
      {messages.length > 0 && suggestedQuestions.questions.length > 0 && (
        <div style={{ padding: '0 4px' }}>
          {showPromptChips ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
                <button
                  type="button"
                  onClick={() => setShowPromptChips(false)}
                  style={{
                    background: 'none',
                    border: 'none',
                    color: subTextColor,
                    fontSize: '11px',
                    cursor: 'pointer',
                    textDecoration: 'underline'
                  }}
                >
                  Ocultar sugestões
                </button>
              </div>
              <TutorQuickPrompts
                questions={suggestedQuestions.questions.slice(0, 3)}
                hasCustomQa={suggestedQuestions.hasCustomQa}
                onSelectQuestion={handleSendMessage}
                disabled={loading || !quota.can_ask}
                isLightBg={isLightBg}
                tutorName={quota.tutor_name}
              />
            </div>
          ) : (
            <div style={{ display: 'flex', justifyContent: 'flex-start' }}>
              <button
                type="button"
                onClick={() => setShowPromptChips(true)}
                data-testid="btn-toggle-quick-prompts"
                style={{
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '5px',
                  padding: '4px 10px',
                  borderRadius: '6px',
                  backgroundColor: isLightBg ? '#f1f5f9' : 'rgba(124, 58, 237, 0.1)',
                  border: isLightBg ? '1px solid #cbd5e1' : '1px solid rgba(124, 58, 237, 0.25)',
                  color: isLightBg ? '#475569' : '#c084fc',
                  fontSize: '11px',
                  fontWeight: 600,
                  cursor: 'pointer'
                }}
              >
                <Sparkles size={11} />
                <span>Ver dúvidas frequentes desta aula</span>
              </button>
            </div>
          )}
        </div>
      )}

      {/* Barra de Digitação */}
      <TutorInputBar
        onSendMessage={handleSendMessage}
        loading={loading}
        canAsk={quota.can_ask}
        remainingQuestions={quota.remaining_free}
        totalLimit={quota.total_monthly_limit}
        isSubscriber={quota.is_active}
        isLightBg={isLightBg}
        isInMaintenance={quota.is_in_maintenance}
      />

      {/* Modal Centralizado de Justificativa para Avaliação Negativa (Dislike) */}
      <TutorFeedbackModal
        isOpen={feedbackModalTarget.isOpen}
        messageId={feedbackModalTarget.messageId}
        onClose={handleCloseFeedbackModal}
        onSubmitFeedback={handleSubmitFeedback}
        isLightBg={isLightBg}
      />

      {/* Modal Centralizado de Edição e Criação de Anotação da Aula */}
      <TutorSaveNoteModal
        isOpen={saveNoteModalTarget.isOpen}
        initialContent={saveNoteModalTarget.content}
        courseId={courseId}
        lessonId={lessonId}
        onClose={handleCloseSaveNoteModal}
        isLightBg={isLightBg}
      />

      {/* Modal Centralizado de Exportação da Conversa (Markdown e PDF) */}
      <TutorExportChatModal
        isOpen={isExportModalOpen}
        onClose={() => setIsExportModalOpen(false)}
        messages={messages}
        tutorName={quota.tutor_name}
        isLightBg={isLightBg}
      />

      {/* Modal de Confirmação para Acessar Aula Recomendada */}
      <TutorConfirmNavigateLessonModal
        isOpen={Boolean(pendingNavigateLesson)}
        targetLesson={pendingNavigateLesson}
        currentCourseId={courseId}
        onClose={() => setPendingNavigateLesson(null)}
        onConfirm={handleConfirmNavigateLesson}
        isLightBg={isLightBg}
      />

      <TutorClearHistoryModal
        isOpen={isClearModalOpen}
        onClose={() => setIsClearModalOpen(false)}
        onConfirm={handleConfirmClearHistory}
        loading={clearingHistory}
        isLightBg={isLightBg}
      />
      <TutorRagIndexingModal isOpen={indexingRag} isLightBg={isLightBg} />
    </div>
  );
}
