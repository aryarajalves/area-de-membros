import React, { useState, useEffect, useCallback } from 'react';
import {
  Sparkles, Copy, Check, RefreshCw,
  Search, FileText, ListChecks, Loader2, Coins
} from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import LessonAiTranscriptionProcessing from './LessonAiTranscriptionProcessing';
import LessonChaptersCard from './LessonChaptersCard';
import ConfirmRetriggerAiModal from './ConfirmRetriggerAiModal';
import AgentFlowLessonSync from './AgentFlowLessonSync';
import LessonAiTranscriptionErrorState from './LessonAiTranscriptionErrorState';
import LessonTranscriptionTranslateBar from './LessonTranscriptionTranslateBar';
import LessonTranscriptionConfirmModal from './LessonTranscriptionConfirmModal';

// Cache em memória persistido por ID da aula para navegação instantânea e zero layout shift
const transcriptionMemoryCache = new Map();

export default function LessonAiTranscriptionTab({
  courseId,
  moduleId,
  lesson,
  currentUser,
  isLightBg = false,
  selectedLang = 'pt',
  activeVideoId = null,
  activePartNumber = 1,
  isCurrentPartUntranscribed = false,
  onLessonUpdated
}) {
  const cacheKey = lesson?.id ? `${lesson.id}:${activeVideoId || 0}:${selectedLang}` : null;
  const cachedData = cacheKey ? transcriptionMemoryCache.get(cacheKey) : null;
  const [data, setData] = useState(cachedData || null);
  const [loading, setLoading] = useState(!cachedData);
  const [transcribing, setTranscribing] = useState(false);
  const [showRetriggerConfirmModal, setShowRetriggerConfirmModal] = useState(false);
  const [confirmAction, setConfirmAction] = useState(null);
  const [confirmLoading, setConfirmLoading] = useState(false);
  const [copied, setCopied] = useState(false);
  const [searchTerm, setSearchTerm] = useState('');

  const { addToast } = useToast();
  const isManager = currentUser?.role === 'superadmin' || currentUser?.role === 'admin';

  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#475569' : '#94a3b8';
  const borderColor = isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.1)';
  const cardBg = isLightBg ? '#ffffff' : 'rgba(255, 255, 255, 0.03)';

  const getAuthHeaders = () => {
    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
    return {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    };
  };

  const fetchTranscription = useCallback(async (isInitial = false) => {
    if (!lesson?.id || !courseId || !moduleId) return;
    const key = `${lesson.id}:${activeVideoId || 0}:${selectedLang}`;
    const hasCache = transcriptionMemoryCache.has(key);
    try {
      if (isInitial && !hasCache) setLoading(true);
      const videoParam = activeVideoId ? `&video_id=${encodeURIComponent(activeVideoId)}` : '';
      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lesson.id}/transcription?lang=${encodeURIComponent(selectedLang)}${videoParam}`,
        { headers: getAuthHeaders() }
      );
      if (res.ok) {
        const json = await res.json();
        transcriptionMemoryCache.set(key, json);
        setData(json);
        window.dispatchEvent(new CustomEvent('video-chapters-loaded', {
          detail: { chapters: Array.isArray(json?.chapters) ? json.chapters : [] }
        }));
        const isDone = (json?.status === 'completed' || json?.status === 'ready') && Boolean(json?.full_transcript || json?.summary_markdown || json?.summary_html);
        window.dispatchEvent(new CustomEvent('lesson-transcription-status-updated', {
          detail: { lessonId: lesson.id, status: json?.status, isCompleted: isDone }
        }));
      }
    } catch (err) {
      console.error('Erro ao buscar transcrição da aula:', err);
    } finally {
      setLoading(false);
    }
  }, [courseId, moduleId, lesson, activeVideoId, selectedLang]);

  useEffect(() => {
    const existing = cacheKey ? transcriptionMemoryCache.get(cacheKey) : null;
    if (existing) {
      setData(existing);
      setLoading(false);
      fetchTranscription(false);
    } else {
      fetchTranscription(true);
    }
  }, [fetchTranscription, cacheKey]);

  // Polling silencioso a cada 3s enquanto o status for 'processing' (sem recarregar tela inteira)
  useEffect(() => {
    if (data?.status === 'processing') {
      const timer = setInterval(() => {
        fetchTranscription(false);
      }, 3000);
      return () => clearInterval(timer);
    }
  }, [data?.status, fetchTranscription]);

  const handleTriggerTranscription = async (forceRetranscribe = false) => {
    if (!isManager) return;
    try {
      setTranscribing(true);
      addToast(
        activeVideoId && (lesson?.videos?.length || 0) > 1
          ? `Processando Parte ${activePartNumber}! A IA está gerando a transcrição, resumo e capítulos desta parte...`
          : 'Processamento iniciado! A IA está transcrevendo e elaborando o resumo...',
        'info'
      );

      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lesson.id}/transcribe`,
        {
          method: 'POST',
          headers: getAuthHeaders(),
          body: JSON.stringify({
            video_id: activeVideoId || null,
            force_retranscribe: Boolean(forceRetranscribe)
          })
        }
      );

      if (!res.ok) {
        const errJson = await res.json().catch(() => ({}));
        const errorDetail = errJson.detail || 'Falha ao iniciar transcrição do vídeo com IA.';
        setData((prev) => ({
          ...(prev || {}),
          status: 'failed',
          error_message: errorDetail,
          updated_at: new Date().toISOString()
        }));
        throw new Error(errorDetail);
      }

      const json = await res.json();
      setData(json);
    } catch (err) {
      console.error('Erro ao processar transcrição:', err);
      addToast(err.message || 'Falha ao transcrever o vídeo com IA.', 'error');
      setData((prev) => ({
        ...(prev || {}),
        status: 'failed',
        error_message: err.message || 'Falha na conexão ao iniciar transcrição do vídeo.',
        updated_at: new Date().toISOString()
      }));
    } finally {
      setTranscribing(false);
    }
  };

  const handleResetTranscription = async () => {
    if (!isManager) return;
    try {
      setTranscribing(false);
      const res = await fetch(
        `/api/v1/courses/${courseId}/modules/${moduleId}/lessons/${lesson.id}/transcription`,
        { method: 'DELETE', headers: getAuthHeaders() }
      );
      if (res.ok) {
        addToast('Processamento cancelado / reiniciado.', 'info');
        const emptyState = { status: 'not_started', full_transcript: '' };
        if (lesson?.id) transcriptionMemoryCache.set(lesson.id, emptyState);
        window.dispatchEvent(new CustomEvent('lesson-transcription-status-updated', {
          detail: { lessonId: lesson.id, status: 'not_started', isCompleted: false }
        }));
        setData(emptyState);
      }
    } catch (err) {
      console.error('Erro ao cancelar transcrição:', err);
    }
  };

  const handleCopyTranscript = () => {
    if (!data?.full_transcript) return;
    navigator.clipboard.writeText(data.full_transcript);
    setCopied(true);
    addToast('Transcrição copiada para a área de transferência!', 'success');
    setTimeout(() => setCopied(false), 2500);
  };

  const handleUpdateChapters = (updatedChapters) => {
    setData((prev) => {
      const next = { ...prev, chapters: updatedChapters };
      if (cacheKey) transcriptionMemoryCache.set(cacheKey, next);
      return next;
    });
    window.dispatchEvent(new CustomEvent('video-chapters-loaded', { detail: { chapters: updatedChapters } }));
  };

  if (loading) {
    return (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', minHeight: '260px', color: subTextColor, gap: '10px' }} data-testid="ai-transcription-loading">
        <Loader2 size={20} className="animate-spin" />
        <span style={{ fontSize: '14px' }}>Carregando dados da aula...</span>
      </div>
    );
  }

  const isCompleted = data?.status === 'completed' && (data?.full_transcript || data?.summary_markdown || data?.summary_html);
  const isProcessing = transcribing || data?.status === 'processing';

  if (data?.status === 'failed' && !isProcessing && isManager) {
    return (
      <LessonAiTranscriptionErrorState
        errorMessage={data?.error_message}
        updatedAt={data?.updated_at}
        createdAt={data?.created_at}
        onRetry={() => handleTriggerTranscription(false)}
        isRetrying={transcribing}
        isLightBg={isLightBg}
      />
    );
  }

  if ((!isCompleted || isCurrentPartUntranscribed) && !isProcessing) {
    return (
      <div
        data-testid="ai-transcription-empty"
        style={{ marginTop: '20px', padding: '36px 24px', borderRadius: '12px', border: `1px dashed ${borderColor}`, backgroundColor: cardBg, textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: '12px' }}
      >
        <div style={{ width: '52px', height: '52px', borderRadius: '50%', backgroundColor: 'rgba(59, 130, 246, 0.12)', display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#3b82f6' }}>
          <Sparkles size={26} />
        </div>
        <h4 style={{ fontSize: '16px', fontWeight: 600, color: textColor, margin: 0 }}>
          {isCurrentPartUntranscribed ? `Parte ${activePartNumber} sem Transcrição & Resumo` : 'Transcrição & Resumo com IA'}
        </h4>
        <p style={{ fontSize: '13.5px', color: subTextColor, maxWidth: '480px', margin: 0, lineHeight: 1.6 }}>
          {isCurrentPartUntranscribed
            ? (isManager
              ? `A Parte ${activePartNumber} ainda não foi transcrita. Clique abaixo para transcrever e gerar o resumo e capítulos exclusivos da Parte ${activePartNumber}.`
              : `A transcrição e o resumo da Parte ${activePartNumber} ainda não foram gerados pelo instrutor.`)
            : (isManager
              ? 'Transforme o vídeo desta aula em texto integral com o Whisper da OpenAI e gere um documento inteligente com os principais destaques pedagógicos.'
              : 'O resumo inteligente e a transcrição desta aula ainda não foram gerados pelo instrutor.')}
        </p>

        {isManager && (
          <button
            type="button"
            data-testid="btn-trigger-ai-transcription"
            onClick={() => setConfirmAction('generate')}
            disabled={isProcessing}
            style={{ marginTop: '10px', display: 'inline-flex', alignItems: 'center', gap: '8px', padding: '10px 20px', backgroundColor: '#3b82f6', color: '#ffffff', border: 'none', borderRadius: '8px', fontWeight: 600, fontSize: '13.5px', cursor: 'pointer', boxShadow: '0 4px 14px rgba(59, 130, 246, 0.3)' }}
          >
            <Sparkles size={16} />
            <span>Gerar Transcrição com IA</span>
          </button>
        )}
        <LessonTranscriptionConfirmModal
          mode={confirmAction}
          loading={confirmLoading}
          partNumber={activePartNumber}
          isCurrentPartUntranscribed={isCurrentPartUntranscribed}
          onCancel={() => setConfirmAction(null)}
          onConfirm={async () => {
            setConfirmLoading(true);
            setConfirmAction(null);
            try { await handleTriggerTranscription(false); } finally { setConfirmLoading(false); }
          }}
        />
      </div>
    );
  }

  // Estado de Processamento com animação giratória garantida e etapas dinâmicas
  if (isProcessing) {
    return (
      <>
        <LessonAiTranscriptionProcessing
          isLightBg={isLightBg}
          textColor={textColor}
          subTextColor={subTextColor}
          borderColor={borderColor}
          isManager={isManager}
          onReset={() => setConfirmAction('cancel')}
          lesson={lesson}
          progressData={data}
        />
        <LessonTranscriptionConfirmModal
          mode={confirmAction}
          loading={confirmLoading}
          onCancel={() => setConfirmAction(null)}
          onConfirm={async () => {
            setConfirmLoading(true);
            try { await handleResetTranscription(); } finally { setConfirmLoading(false); setConfirmAction(null); }
          }}
        />
      </>
    );
  }

  // Filtragem da transcrição pelo termo de busca
  const filteredTranscript = searchTerm.trim()
    ? data.full_transcript.split('\n').filter((line) => line.toLowerCase().includes(searchTerm.toLowerCase())).join('\n')
    : data.full_transcript;

  return (
    <div style={{ marginTop: '20px', display: 'flex', flexDirection: 'column', gap: '20px' }} data-testid="ai-transcription-container">
      {/* Barra de Tradução dos Textos por Idioma */}
      <LessonTranscriptionTranslateBar
        courseId={courseId}
        moduleId={moduleId}
        lessonId={lesson?.id}
        selectedLang={selectedLang}
        activeLanguage={data?.active_language || 'pt'}
        availableTranslations={data?.available_translations || []}
        isManager={isManager}
        onTranslated={() => fetchTranscription(false)}
        isLightBg={isLightBg}
      />

      {/* Barra de Ações do Topo (Exclusiva para Administradores/Gestores) */}
      {isManager && (
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '12px' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
          <span style={{ fontSize: '12px', fontWeight: 700, backgroundColor: 'rgba(59, 130, 246, 0.14)', color: '#3b82f6', border: '1px solid rgba(59, 130, 246, 0.3)', padding: '4px 10px', borderRadius: '999px', display: 'inline-flex', alignItems: 'center', gap: '5px' }}>
            <Sparkles size={12} />
            <span>Processado por IA (Whisper + GPT)</span>
          </span>

          {isManager && data?.estimated_cost_formatted && (
            <span
              data-testid="ai-transcription-cost-badge"
              title="Custo estimado total em reais cobrado pelas APIs da OpenAI (Whisper + GPT-4o-mini)"
              style={{ fontSize: '12px', fontWeight: 700, backgroundColor: 'rgba(16, 185, 129, 0.14)', color: '#10b981', border: '1px solid rgba(16, 185, 129, 0.3)', padding: '4px 10px', borderRadius: '999px', display: 'inline-flex', alignItems: 'center', gap: '5px' }}
            >
              <Coins size={12} />
              <span>Custo: {data.estimated_cost_formatted}</span>
            </span>
          )}

          <AgentFlowLessonSync
            lessonId={lesson?.id}
            isManager={isManager}
            initialSyncedAt={data?.agentflow_synced_at}
            initialKbId={data?.agentflow_kb_id}
            isLightBg={isLightBg}
            lessonTitle={lesson?.title}
            onSyncSuccess={(s) => {
              setData((prev) => {
                const u = { ...prev, agentflow_synced_at: s.synced_at, agentflow_kb_id: s.kb_id };
                if (lesson?.id) transcriptionMemoryCache.set(lesson.id, u);
                return u;
              });
            }}
          />
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
          {isManager && data?.full_transcript && (
            <button
              type="button"
              data-testid="btn-copy-transcription"
              onClick={handleCopyTranscript}
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '8px 12px',
                backgroundColor: isLightBg ? '#f1f5f9' : 'rgba(255, 255, 255, 0.08)',
                color: textColor,
                border: `1px solid ${borderColor}`,
                borderRadius: '7px',
                fontSize: '12.5px',
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              {copied ? <Check size={14} color="#10b981" /> : <Copy size={14} />}
              <span>{copied ? 'Copiado!' : 'Copiar Texto'}</span>
            </button>
          )}

          {isManager && (
            <button
              type="button"
              data-testid="btn-retrigger-ai"
              onClick={() => setShowRetriggerConfirmModal(true)}
              disabled={transcribing}
              title="Re-gerar transcrição com IA"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                padding: '8px 12px',
                backgroundColor: 'transparent',
                color: subTextColor,
                border: `1px solid ${borderColor}`,
                borderRadius: '7px',
                fontSize: '12px',
                cursor: 'pointer'
              }}
            >
              <RefreshCw size={13} className={transcribing ? 'animate-spin' : ''} />
              <span>Re-gerar</span>
            </button>
          )}
        </div>
      </div>
      )}

      {/* Card: Capítulos da Aula (Minutagem estilo YouTube) */}
      {data.chapters && data.chapters.length > 0 && (
        <LessonChaptersCard
          chapters={data.chapters}
          borderColor={borderColor}
          cardBg={cardBg}
          textColor={textColor}
          subTextColor={subTextColor}
          isLightBg={isLightBg}
          isManager={isManager}
          courseId={courseId}
          moduleId={moduleId}
          lessonId={lesson?.id}
          activeVideoId={activeVideoId}
          onUpdateChapters={handleUpdateChapters}
        />
      )}

      {/* Card: Principais Pontos (Key Takeaways) */}
      {data.key_takeaways && data.key_takeaways.length > 0 && (
        <div data-testid="ai-key-takeaways" style={{ padding: '16px 18px', borderRadius: '10px', border: `1px solid ${borderColor}`, backgroundColor: cardBg }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '10px' }}>
            <ListChecks size={18} color="#eab308" />
            <h4 style={{ fontSize: '15px', fontWeight: 700, color: textColor, margin: 0 }}>Principais Pontos da Aula</h4>
          </div>
          <ul style={{ margin: 0, paddingLeft: '20px', display: 'flex', flexDirection: 'column', gap: '6px', color: subTextColor, fontSize: '13.5px', lineHeight: 1.6 }}>
            {data.key_takeaways.map((point, idx) => (
              <li key={idx} style={{ color: textColor }}><span style={{ color: subTextColor }}>{point}</span></li>
            ))}
          </ul>
        </div>
      )}

      {/* Card: Resumo Markdown / Executivo */}
      {data.summary_markdown && (
        <div data-testid="ai-summary-executive" style={{ padding: '16px 18px', borderRadius: '10px', border: `1px solid ${borderColor}`, backgroundColor: cardBg }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '8px' }}>
            <FileText size={18} color="#3b82f6" />
            <h4 style={{ fontSize: '15px', fontWeight: 700, color: textColor, margin: 0 }}>Resumo da Aula</h4>
          </div>
          <div style={{ fontSize: '13.5px', color: subTextColor, lineHeight: 1.7, whiteSpace: 'pre-wrap' }}>
            {data.summary_markdown}
          </div>
        </div>
      )}

      {/* Card: Transcrição Integral do Vídeo (Visível exclusivamente para Administradores e Super Admins) */}
      {isManager && data?.full_transcript && (
        <div data-testid="ai-full-transcription" style={{ padding: '16px 18px', borderRadius: '10px', border: `1px solid ${borderColor}`, backgroundColor: cardBg }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px', marginBottom: '12px' }}>
            <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
              <FileText size={18} color="#10b981" />
              <h4 style={{ fontSize: '15px', fontWeight: 700, color: textColor, margin: 0 }}>Transcrição Integral</h4>
            </div>
            <div style={{ position: 'relative', minWidth: '220px' }}>
              <Search size={14} style={{ position: 'absolute', left: '10px', top: '50%', transform: 'translateY(-50%)', color: subTextColor }} />
              <input
                type="text"
                data-testid="input-search-transcript"
                placeholder="Buscar termo no texto..."
                value={searchTerm}
                onChange={(e) => setSearchTerm(e.target.value)}
                style={{ width: '100%', padding: '6px 12px 6px 30px', borderRadius: '6px', border: `1px solid ${borderColor}`, backgroundColor: isLightBg ? '#f8fafc' : 'rgba(0,0,0,0.25)', color: textColor, fontSize: '12px', outline: 'none' }}
              />
            </div>
          </div>
          <div
            data-testid="transcript-content-box"
            style={{ maxHeight: '360px', overflowY: 'auto', padding: '14px 16px', borderRadius: '8px', backgroundColor: isLightBg ? '#f8fafc' : 'rgba(0,0,0,0.35)', border: `1px solid ${borderColor}`, fontSize: '13px', lineHeight: 1.7, color: subTextColor, whiteSpace: 'pre-wrap', fontFamily: 'inherit' }}
          >
            {filteredTranscript || 'Nenhum trecho correspondente ao termo pesquisado.'}
          </div>
        </div>
      )}

      {/* Popup Central de Confirmação para Re-gerar Transcrição */}
      <ConfirmRetriggerAiModal
        isOpen={showRetriggerConfirmModal}
        loading={transcribing}
        isLightBg={isLightBg}
        onClose={() => setShowRetriggerConfirmModal(false)}
        onConfirm={async () => { setShowRetriggerConfirmModal(false); await handleTriggerTranscription(true); }}
      />
    </div>
  );
}
