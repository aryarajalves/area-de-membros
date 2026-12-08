import React from 'react';
import { Database, Loader2 } from 'lucide-react';

export default function TutorRagIndexingModal({
  isOpen = false,
  isLightBg = false
}) {
  if (!isOpen) return null;

  const textColor = isLightBg ? '#0f172a' : '#f8fafc';
  const subTextColor = isLightBg ? '#475569' : '#94a3b8';

  return (
    <div
      data-testid="tutor-rag-indexing-modal"
      role="dialog"
      aria-modal="true"
      aria-labelledby="tutor-rag-indexing-title"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9999,
        backgroundColor: 'rgba(0, 0, 0, 0.72)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '16px'
      }}
    >
      <div
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '100%',
          maxWidth: '420px',
          backgroundColor: isLightBg ? '#ffffff' : '#0f172a',
          border: `1px solid ${isLightBg ? '#e2e8f0' : 'rgba(45, 212, 191, 0.32)'}`,
          borderRadius: '16px',
          padding: '28px 24px',
          boxShadow: '0 24px 50px rgba(0, 0, 0, 0.5)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          textAlign: 'center',
          gap: '14px'
        }}
      >
        <div
          style={{
            width: '52px',
            height: '52px',
            borderRadius: '14px',
            background: 'linear-gradient(135deg, rgba(13, 148, 136, 0.22) 0%, rgba(59, 130, 246, 0.22) 100%)',
            border: '1px solid rgba(45, 212, 191, 0.4)',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            color: '#2dd4bf',
            position: 'relative'
          }}
        >
          <Database size={24} />
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '8px', color: textColor }}>
          <Loader2 size={18} className="animate-spin" color="#2dd4bf" />
          <h3 id="tutor-rag-indexing-title" style={{ margin: 0, fontSize: '16px', fontWeight: 700 }}>
            Indexando aula no RAG...
          </h3>
        </div>

        <p style={{ margin: 0, fontSize: '13px', color: subTextColor, lineHeight: 1.55 }}>
          Processando a transcrição e gerando vetores na base de conhecimento. Esta janela fechará automaticamente ao concluir.
        </p>
      </div>
    </div>
  );
}
