import React, { useEffect } from 'react';
import { AlertTriangle, X } from 'lucide-react';

export default function LessonReportModal({
  isOpen,
  onClose,
  reportIssueType,
  setReportIssueType,
  reportDescription,
  setReportDescription,
  sendingReport,
  onSubmit,
}) {
  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && !sendingReport) {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, sendingReport, onClose]);

  if (!isOpen) return null;

  return (
    <div
      className="custom-modal-overlay"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.75)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        zIndex: 1200,
      }}
      data-testid="lesson-report-modal"
    >
      <div
        className="table-card"
        style={{ maxWidth: '460px', width: '90%', padding: '24px', borderRadius: '12px', backgroundColor: '#ffffff' }}
        onClick={(e) => e.stopPropagation()}
      >
        <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '14px' }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px' }}>
            <div style={{ width: '32px', height: '32px', borderRadius: '50%', backgroundColor: '#fee2e2', color: '#ef4444', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <AlertTriangle size={18} />
            </div>
            <h3 style={{ fontSize: '16px', fontWeight: 700, margin: 0, color: '#1e293b' }}>Relatar Problema na Aula</h3>
          </div>
          <button type="button" onClick={onClose} className="table-action-btn" style={{ border: 'none', background: 'transparent' }} data-testid="close-report-modal-btn">
            <X size={18} />
          </button>
        </div>

        <form onSubmit={onSubmit} autoComplete="off">
          <div style={{ marginBottom: '14px' }}>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, color: '#334155', marginBottom: '6px' }}>
              Qual tipo de problema você encontrou?
            </label>
            <select
              value={reportIssueType}
              onChange={(e) => setReportIssueType(e.target.value)}
              className="form-control-modern"
              style={{ fontSize: '12.5px', padding: '8px 10px' }}
              data-testid="report-issue-type-select"
            >
              <option value="video">Vídeo não carrega / trava</option>
              <option value="audio">Áudio baixo / com ruído</option>
              <option value="material">Material ou anexo com erro / link quebrado</option>
              <option value="content">Dúvida ou erro no conteúdo apresentado</option>
              <option value="other">Outro problema</option>
            </select>
          </div>

          <div style={{ marginBottom: '18px' }}>
            <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, color: '#334155', marginBottom: '6px' }}>
              Descrição detalhada *
            </label>
            <textarea
              rows={4}
              required
              autoComplete="off"
              placeholder="Explique o que aconteceu, tempo do vídeo onde ocorre a falha, etc..."
              value={reportDescription}
              onChange={(e) => setReportDescription(e.target.value)}
              className="form-control-modern"
              style={{ fontSize: '12.5px', padding: '8px 10px', resize: 'vertical' }}
              data-testid="report-description-input"
            />
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px' }}>
            <button
              type="button"
              className="secondary-btn"
              onClick={onClose}
              disabled={sendingReport}
            >
              Cancelar
            </button>
            <button
              type="submit"
              className="primary-btn"
              style={{ backgroundColor: '#ef4444' }}
              disabled={sendingReport}
              data-testid="submit-report-btn"
            >
              {sendingReport ? 'Enviando...' : 'Enviar Relato'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
