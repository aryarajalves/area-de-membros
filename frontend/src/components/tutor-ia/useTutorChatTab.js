import { useState, useEffect, useRef, useCallback } from 'react';
import { useToast } from '../../context/ToastContext';
import { useTutorChatStream } from '../../hooks/useTutorChatStream';

/**
 * Hook que gerencia estado, requisições, streaming, upload de imagem,
 * feedback, modais e sincronização RAG do TutorChatTab.
 */
export function useTutorChatTab({ courseId, lessonId, videoId = null, onSelectLesson }) {
  const [messages, setMessages] = useState([]);
  const [loading, setLoading] = useState(false);
  const [initialLoading, setInitialLoading] = useState(true);
  const [indexingRag, setIndexingRag] = useState(false);
  const [suggestedQuestions, setSuggestedQuestions] = useState({ questions: [], hasCustomQa: false });
  const [showPromptChips, setShowPromptChips] = useState(false);
  const [feedbackModalTarget, setFeedbackModalTarget] = useState({ isOpen: false, messageId: null });
  const [saveNoteModalTarget, setSaveNoteModalTarget] = useState({ isOpen: false, content: '' });
  const [isExportModalOpen, setIsExportModalOpen] = useState(false);
  const [pendingNavigateLesson, setPendingNavigateLesson] = useState(null);
  const [isClearModalOpen, setIsClearModalOpen] = useState(false);
  const [clearingHistory, setClearingHistory] = useState(false);
  const [quota, setQuota] = useState({
    tutor_name: 'Tutor IA 24h',
    is_active: false,
    can_ask: true,
    remaining_free: 3,
    total_monthly_limit: 3,
    sales_checkout_url: null,
    monthly_price_brl: 10.0,
    is_in_maintenance: false,
    maintenance_message: null,
  });

  const { addToast } = useToast();
  const { streamMessage } = useTutorChatStream();
  const messagesContainerRef = useRef(null);
  const messagesEndRef = useRef(null);
  const isFirstLoad = useRef(true);

  const getAuthHeaders = () => {
    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
    return {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    };
  };

  const fetchStatusAndHistory = useCallback(async () => {
    if (!courseId) return;
    try {
      setInitialLoading(true);
      const headers = getAuthHeaders();

      const videoParam = videoId ? `&video_id=${videoId}` : '';
      const statusRes = await fetch(
        `/api/v1/tutor-ia/status?course_id=${courseId}${lessonId ? `&lesson_id=${lessonId}` : ''}${videoParam}`,
        { headers }
      );
      if (statusRes.ok) {
        const statusData = await statusRes.json();
        setQuota(statusData);
      }

      const histRes = await fetch(
        `/api/v1/tutor-ia/history?course_id=${courseId}${lessonId ? `&lesson_id=${lessonId}` : ''}${videoParam}`,
        { headers }
      );
      if (histRes.ok) {
        const histData = await histRes.json();
        setMessages(histData);
      }

      const suggRes = await fetch(
        `/api/v1/tutor-ia/suggested-questions?course_id=${courseId}${lessonId ? `&lesson_id=${lessonId}` : ''}${videoParam}`,
        { headers }
      );
      if (suggRes.ok) {
        const suggData = await suggRes.json();
        setSuggestedQuestions({
          questions: suggData.questions || [],
          hasCustomQa: suggData.has_custom_qa || false,
        });
      }
    } catch (err) {
      console.error('Erro ao carregar dados do Tutor IA:', err);
    } finally {
      setInitialLoading(false);
    }
  }, [courseId, lessonId, videoId]);

  useEffect(() => {
    fetchStatusAndHistory();
  }, [fetchStatusAndHistory]);

  const scrollToBottom = () => {
    if (!messagesContainerRef.current) return;
    const container = messagesContainerRef.current;
    if (typeof container.scrollTo === 'function') {
      container.scrollTo({ top: container.scrollHeight, behavior: 'smooth' });
    } else {
      container.scrollTop = container.scrollHeight || 0;
    }
  };

  useEffect(() => {
    if (!initialLoading && isFirstLoad.current) {
      isFirstLoad.current = false;
      scrollToBottom();
    }
  }, [initialLoading]);

  const handleSendMessage = async (text, imageFile = null) => {
    const tempUserId = `temp-user-${Date.now()}`;
    const tempAssistantId = `temp-assistant-${Date.now()}`;
    const displayText = (text || '').trim() || (imageFile ? '[Imagem enviada]' : '');
    const localPreviewUrl = imageFile ? URL.createObjectURL(imageFile) : null;

    const nowIso = new Date().toISOString();
    const tempUserMsg = {
      id: tempUserId,
      role: 'user',
      content: displayText,
      image_url: localPreviewUrl,
      created_at: nowIso,
    };
    const tempAssistantMsg = {
      id: tempAssistantId,
      role: 'assistant',
      content: '',
      isStreaming: true,
      created_at: nowIso,
    };

    setMessages((prev) => [...prev, tempUserMsg, tempAssistantMsg]);
    setLoading(true);

    try {
      const headers = getAuthHeaders();
      let uploadedImageUrl = null;

      if (imageFile) {
        const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
        const formData = new FormData();
        formData.append('file', imageFile);
        const uploadRes = await fetch('/api/v1/tutor-ia/upload-image', {
          method: 'POST',
          headers: token ? { Authorization: `Bearer ${token}` } : {},
          body: formData,
        });
        if (!uploadRes.ok) {
          const uploadErr = await uploadRes.json().catch(() => ({}));
          throw new Error(uploadErr.detail || 'Falha ao enviar a imagem para o Tutor IA.');
        }
        const uploadData = await uploadRes.json();
        uploadedImageUrl = uploadData.image_url;
        setMessages((prev) =>
          prev.map((m) => (m.id === tempUserId ? { ...m, image_url: uploadedImageUrl } : m))
        );
      }

      let accumulatedReply = '';

      await streamMessage({
        courseId,
        lessonId,
        videoId,
        message: text || '',
        imageUrl: uploadedImageUrl,
        headers,
        onToken: (token) => {
          accumulatedReply += token;
          setMessages((prev) =>
            prev.map((m) =>
              m.id === tempAssistantId ? { ...m, content: accumulatedReply, isStreaming: true } : m
            )
          );
        },
        onDone: (data) => {
          setMessages((prev) =>
            prev.map((m) =>
              m.id === tempAssistantId
                ? {
                    ...m,
                    id: data.message_id || tempAssistantId,
                    content: data.reply || accumulatedReply,
                    cost_brl: data.cost_brl,
                    related_lessons: data.related_lessons,
                    created_at: data.created_at || m.created_at,
                    isStreaming: false,
                  }
                : m
            )
          );
          setQuota((prev) => ({
            ...prev,
            tutor_name: data.tutor_name || prev.tutor_name,
            remaining_free: data.remaining_free,
            can_ask: data.can_ask,
          }));
        },
        onError: (err) => {
          if (err?.status === 402) {
            setQuota((prev) => ({ ...prev, can_ask: false, remaining_free: 0 }));
            addToast('Limite de perguntas gratuitas atingido. Assine o plano ilimitado!', 'warning');
          }
        },
      });
    } catch (err) {
      setMessages((prev) =>
        prev.filter((m) => {
          if (m.id === tempUserId) return false;
          if (m.id === tempAssistantId && !m.content) return false;
          return true;
        })
      );
      if (err?.status !== 402) {
        addToast(err.message || 'Erro ao conversar com o Tutor IA. Mensagem não enviada.', 'error');
      }
    } finally {
      setLoading(false);
    }
  };

  const handleConfirmClearHistory = async () => {
    try {
      setClearingHistory(true);
      const res = await fetch(
        `/api/v1/tutor-ia/history?course_id=${courseId}${lessonId ? `&lesson_id=${lessonId}` : ''}${videoId ? `&video_id=${videoId}` : ''}`,
        { method: 'DELETE', headers: getAuthHeaders() }
      );
      if (res.ok) {
        setMessages([]);
        addToast('Histórico de conversas limpo com sucesso.', 'info');
        setIsClearModalOpen(false);
      } else {
        const err = await res.json().catch(() => ({}));
        addToast(err.detail || 'Falha ao limpar histórico.', 'error');
      }
    } catch (err) {
      addToast('Erro ao limpar histórico.', 'error');
    } finally {
      setClearingHistory(false);
    }
  };

  const handleIndexRagLesson = async () => {
    if (!lessonId) return;
    try {
      setIndexingRag(true);
      const res = await fetch(`/api/v1/tutor-ia/knowledge-base/lessons/${lessonId}/index`, {
        method: 'POST',
        headers: getAuthHeaders(),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Falha ao sincronizar RAG da aula.');
      }
      const data = await res.json();
      addToast(`RAG sincronizado: ${data.chunks_created} fragmentos indexados na base!`, 'success');
      fetchStatusAndHistory();
      window.dispatchEvent(new CustomEvent('lesson-rag-updated', { detail: { lessonId } }));
    } catch (err) {
      addToast(err.message || 'Erro ao sincronizar RAG.', 'error');
    } finally {
      setIndexingRag(false);
    }
  };

  const handleSelectRelatedLesson = (rel) => setPendingNavigateLesson(rel);

  const handleConfirmNavigateLesson = () => {
    if (pendingNavigateLesson?.course_id) {
      window.dispatchEvent(
        new CustomEvent('open_course_lesson', {
          detail: {
            courseId: pendingNavigateLesson.course_id,
            moduleId: pendingNavigateLesson.module_id,
            lessonId: pendingNavigateLesson.lesson_id,
          },
        })
      );
    } else if (pendingNavigateLesson && onSelectLesson) {
      onSelectLesson({
        id: pendingNavigateLesson.lesson_id,
        title: pendingNavigateLesson.lesson_title,
        module_id: pendingNavigateLesson.module_id,
      });
    }
    setPendingNavigateLesson(null);
  };

  const handleOpenFeedbackModal = (message) =>
    setFeedbackModalTarget({ isOpen: true, messageId: message.id });

  const handleCloseFeedbackModal = () =>
    setFeedbackModalTarget({ isOpen: false, messageId: null });

  const handleOpenSaveNoteModal = (message) =>
    setSaveNoteModalTarget({ isOpen: true, content: message.content || '' });

  const handleCloseSaveNoteModal = () =>
    setSaveNoteModalTarget({ isOpen: false, content: '' });

  const handleSubmitFeedback = async ({ messageId, rating, feedbackText }) => {
    try {
      const normalizedText = rating ? feedbackText : null;
      const res = await fetch(`/api/v1/tutor-ia/messages/${messageId}/feedback`, {
        method: 'POST',
        headers: getAuthHeaders(),
        body: JSON.stringify({ rating, feedback_text: normalizedText }),
      });
      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}));
        throw new Error(errJson.detail || 'Falha ao registrar avaliação.');
      }
      setMessages((prev) =>
        prev.map((m) =>
          m.id === messageId ? { ...m, feedback_rating: rating, feedback_text: normalizedText } : m
        )
      );
      if (rating === null) {
        addToast('Feedback removido.', 'info');
      } else if (rating === 'like') {
        addToast('Obrigado pelo seu feedback positivo!', 'success');
      } else {
        addToast('Feedback registrado! Obrigado por nos ajudar a aprimorar o Tutor.', 'info');
      }
    } catch (err) {
      console.error('Erro ao registrar feedback:', err);
      addToast(err.message || 'Erro ao registrar avaliação.', 'error');
    }
  };

  return {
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
  };
}
