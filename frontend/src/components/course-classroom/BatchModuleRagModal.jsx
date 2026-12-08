import React, { useState, useEffect, useRef } from 'react';
import { X, Database, CheckCircle2, AlertCircle, Loader2, Play, Square } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

export default function BatchModuleRagModal({
  isOpen,
  onClose,
  courseId,
  module = null,
  isLightBg = false
}) {
  const { addToast } = useToast();
  const [loadingAudit, setLoadingAudit] = useState(false);
  const [auditMap, setAuditMap] = useState({});
  const [onlyPending, setOnlyPending] = useState(true);
  const [processing, setProcessing] = useState(false);
  const [itemStatus, setItemStatus] = useState({});
  const stopRef = useRef(false);

  const lessons = module?.lessons || [];

  useEffect(() => {
    if (!isOpen || !courseId) return;
    stopRef.current = false;
    setItemStatus({});
    setLoadingAudit(true);
    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');

    fetch(`/api/v1/courses/${courseId}/superadmin-audit`, {
      headers: token ? { Authorization: `Bearer ${token}` } : {}
    })
      .then((res) => (res.ok ? res.json() : Promise.reject(res)))
      .then((data) => {
        setAuditMap(data?.lessons || {});
      })
      .catch(() => {
        setAuditMap({});
      })
      .finally(() => setLoadingAudit(false));
  }, [isOpen, courseId, module?.id]);

  if (!isOpen || !module) return null;

  const pendingLessons = lessons.filter((l) => {
    const entry = auditMap[String(l.id)] || auditMap[l.id];
    return entry ? Boolean(entry.missing_rag) : true;
  });
  const targetLessons = onlyPending ? pendingLessons : lessons;
  const completedCount = Object.values(itemStatus).filter((s) => s.status === 'done').length;
  const progressPct = targetLessons.length > 0 ? Math.round((completedCount / targetLessons.length) * 100) : 0;

  const handleStartBatch = async () => {
    if (processing || targetLessons.length === 0) return;
    stopRef.current = false;
    setProcessing(true);

    const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
    const headers = {
      'Content-Type': 'application/json',
      ...(token ? { Authorization: `Bearer ${token}` } : {})
    };

    let successCount = 0;
    let errorCount = 0;

    for (const lesson of targetLessons) {
      if (stopRef.current) {
        setItemStatus((prev) => ({
          ...prev,
          [lesson.id]: { status: 'stopped', message: 'Interrompido' }
        }));
        continue;
      }

      setItemStatus((prev) => ({
        ...prev,
        [lesson.id]: { status: 'running', message: 'Indexando no RAG...' }
      }));

      try {
        const res = await fetch(`/api/v1/tutor-ia/knowledge-base/lessons/${lesson.id}/index`, {
          method: 'POST',
          headers
        });
        const data = await res.json().catch(() => ({}));
        if (!res.ok) {
          throw new Error(data.detail || 'Falha ao indexar aula.');
        }
        successCount += 1;
        setItemStatus((prev) => ({
          ...prev,
          [lesson.id]: { status: 'done', message: `Indexado (${data.chunks_created ?? 0} chunks)` }
        }));
      } catch (err) {
        errorCount += 1;
        setItemStatus((prev) => ({
          ...prev,
          [lesson.id]: { status: 'error', message: err.message || 'Erro ao indexar' }
        }));
      }
    }

    setProcessing(false);
    window.dispatchEvent(new CustomEvent('lesson-rag-updated', { detail: { moduleId: module.id } }));

    if (stopRef.current) {
      addToast(`Sincronização interrompida: ${successCount} aula(s) indexada(s).`, 'info');
    } else if (errorCount > 0) {
      addToast(`Lote finalizado: ${successCount} indexada(s), ${errorCount} com erro/sem transcrição.`, 'error');
    } else {
      addToast(`RAG do módulo sincronizado! ${successCount} aula(s) indexada(s).`, 'success');
    }
  };

  const bgPanel = isLightBg ? '#ffffff' : '#0f172a';
  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#475569' : '#94a3b8';

  return (
    <div
      data-testid="batch-module-rag-modal"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.75)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 9999,
        padding: '16px'
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '100%',
          maxWidth: '560px',
          backgroundColor: bgPanel,
          border: '1px solid rgba(45, 212, 191, 0.35)',
          boxShadow: '0 20px 50px rgba(0, 0, 0, 0.6)',
          borderRadius: '14px',
          overflow: 'hidden',
          display: 'flex',
          flexDirection: 'column',
          maxHeight: '88vh'
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', padding: '16px 20px', borderBottom: '1px solid rgba(148, 163, 184, 0.15)' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <Database size={19} color="#2dd4bf" />
            <div>
              <h3 style={{ margin: 0, fontSize: '15.5px', fontWeight: 700, color: textColor }}>
                Sincronizar RAG do Módulo em Lote
              </h3>
              <span style={{ fontSize: '12px', color: subTextColor }}>{module.title}</span>
            </div>
          </div>
          <button
            type="button"
            disabled={processing}
            onClick={onClose}
            data-testid="btn-close-batch-rag-modal"
            style={{ background: 'transparent', border: 'none', color: subTextColor, cursor: processing ? 'not-allowed' : 'pointer', padding: '4px' }}
          >
            <X size={18} />
          </button>
        </div>

        <div style={{ padding: '16px 20px', display: 'flex', flexDirection: 'column', gap: '14px', overflowY: 'auto' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '10px' }}>
            <div style={{ fontSize: '12.5px', color: subTextColor }}>
              {loadingAudit ? 'Verificando status RAG das aulas...' : `${pendingLessons.length} de ${lessons.length} aula(s) pendente(s) no RAG`}
            </div>
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: '6px', fontSize: '12px', color: textColor, cursor: 'pointer' }}>
              <input
                type="checkbox"
                checked={onlyPending}
                disabled={processing}
                onChange={(e) => setOnlyPending(e.target.checked)}
                data-testid="checkbox-rag-only-pending"
              />
              <span>Apenas pendentes (Sem RAG)</span>
            </label>
          </div>

          {processing && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '12px', color: '#2dd4bf', fontWeight: 600 }}>
                <span>Processando fila 1 a 1...</span>
                <span>{completedCount}/{targetLessons.length} ({progressPct}%)</span>
              </div>
              <div style={{ height: '6px', borderRadius: '999px', backgroundColor: 'rgba(148, 163, 184, 0.2)', overflow: 'hidden' }}>
                <div style={{ width: `${progressPct}%`, height: '100%', backgroundColor: '#2dd4bf', transition: 'width 0.25s ease' }} />
              </div>
            </div>
          )}

          <div style={{ display: 'flex', flexDirection: 'column', gap: '8px', maxHeight: '280px', overflowY: 'auto' }}>
            {targetLessons.length === 0 ? (
              <div style={{ padding: '24px', textAlign: 'center', fontSize: '13px', color: subTextColor }}>
                Todas as aulas deste módulo já estão indexadas no RAG!
              </div>
            ) : (
              targetLessons.map((lesson, idx) => {
                const st = itemStatus[lesson.id]?.status || 'idle';
                const msg = itemStatus[lesson.id]?.message || 'Aguardando';
                return (
                  <div
                    key={lesson.id}
                    data-testid={`batch-rag-lesson-item-${lesson.id}`}
                    style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'space-between',
                      gap: '10px',
                      padding: '10px 12px',
                      borderRadius: '8px',
                      backgroundColor: isLightBg ? '#f8fafc' : 'rgba(255, 255, 255, 0.03)',
                      border: '1px solid rgba(148, 163, 184, 0.14)'
                    }}
                  >
                    <span style={{ fontSize: '12.5px', fontWeight: 600, color: textColor, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
                      {idx + 1}. {lesson.title}
                    </span>
                    <span style={{ display: 'inline-flex', alignItems: 'center', gap: '5px', fontSize: '11.5px', flexShrink: 0, color: st === 'done' ? '#34d399' : st === 'error' ? '#f87171' : st === 'running' ? '#2dd4bf' : subTextColor }}>
                      {st === 'running' && <Loader2 size={13} className="animate-spin" />}
                      {st === 'done' && <CheckCircle2 size={13} />}
                      {st === 'error' && <AlertCircle size={13} />}
                      <span>{msg}</span>
                    </span>
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'flex-end', gap: '10px', padding: '14px 20px', borderTop: '1px solid rgba(148, 163, 184, 0.15)' }}>
          {processing ? (
            <button
              type="button"
              onClick={() => { stopRef.current = true; }}
              data-testid="btn-stop-batch-rag"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '8px 16px',
                borderRadius: '8px',
                backgroundColor: 'rgba(239, 68, 68, 0.16)',
                border: '1px solid rgba(239, 68, 68, 0.4)',
                color: '#f87171',
                fontSize: '12.5px',
                fontWeight: 600,
                cursor: 'pointer'
              }}
            >
              <Square size={13} />
              <span>Interromper</span>
            </button>
          ) : (
            <button
              type="button"
              onClick={handleStartBatch}
              disabled={loadingAudit || targetLessons.length === 0}
              data-testid="btn-start-batch-rag"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '6px',
                padding: '8px 16px',
                borderRadius: '8px',
                background: 'linear-gradient(135deg, #0d9488 0%, #2563eb 100%)',
                border: 'none',
                color: '#fff',
                fontSize: '12.5px',
                fontWeight: 600,
                cursor: (loadingAudit || targetLessons.length === 0) ? 'not-allowed' : 'pointer',
                opacity: (loadingAudit || targetLessons.length === 0) ? 0.55 : 1
              }}
            >
              <Play size={13} />
              <span>Sincronizar {targetLessons.length} Aula(s)</span>
            </button>
          )}
        </div>
      </div>
    </div>
  );
}
