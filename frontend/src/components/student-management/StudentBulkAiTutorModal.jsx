import React, { useState, useEffect } from 'react';
import { createPortal } from 'react-dom';
import { Bot, X, Save, Loader2 } from 'lucide-react';
import { useToast } from '../../context/ToastContext';

export default function StudentBulkAiTutorModal({
  isOpen,
  onClose,
  selectedIds = [],
  applyToAllStudents = false,
  totalStudents = 0,
  isLightBg = false,
  onUpdated,
}) {
  const [statusMode, setStatusMode] = useState('keep'); // 'keep' | 'active' | 'inactive'
  const [limitMode, setLimitMode] = useState('keep'); // 'keep' | 'global' | 'custom' | 'vip'
  const [customLimit, setCustomLimit] = useState(10);
  const [saving, setSaving] = useState(false);
  const { addToast } = useToast();

  useEffect(() => {
    if (!isOpen) return;
    setStatusMode('keep');
    setLimitMode('keep');
    setCustomLimit(10);
    const prevOverflow = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    const handleEsc = (e) => {
      if (e.key === 'Escape' && !saving) onClose?.();
    };
    window.addEventListener('keydown', handleEsc);
    return () => {
      document.body.style.overflow = prevOverflow;
      window.removeEventListener('keydown', handleEsc);
    };
  }, [isOpen, onClose, saving]);

  if (!isOpen) return null;

  const targetCount = applyToAllStudents ? totalStudents : selectedIds.length;
  const nothingToChange = statusMode === 'keep' && limitMode === 'keep';

  const handleSave = async (e) => {
    e.preventDefault();
    if (nothingToChange) {
      addToast('Selecione ao menos uma alteração para aplicar.', 'error');
      return;
    }

    const parsedLimit = Math.max(0, parseInt(customLimit, 10) || 0);
    setSaving(true);
    try {
      const token = localStorage.getItem('auth_token') || localStorage.getItem('token');
      const payload = {
        student_ids: applyToAllStudents ? null : selectedIds,
        apply_to_all_students: applyToAllStudents,
        ai_tutor_active: statusMode === 'keep' ? null : statusMode === 'active',
        limit_mode: limitMode,
        custom_monthly_limit: limitMode === 'custom' ? parsedLimit : null,
      };

      const res = await fetch('/api/v1/tutor-ia/students/bulk', {
        method: 'PUT',
        headers: {
          'Content-Type': 'application/json',
          ...(token ? { Authorization: `Bearer ${token}` } : {}),
        },
        body: JSON.stringify(payload),
      });

      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Erro ao atualizar alunos em lote.');
      }

      addToast(`Tutor IA atualizado para ${data.updated_count} aluno(s)!`, 'success');
      onUpdated?.();
      onClose?.();
    } catch (err) {
      addToast(err.message || 'Erro ao salvar alterações em lote.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const bgModal = isLightBg ? '#ffffff' : '#0f172a';
  const textCol = isLightBg ? '#0f172a' : '#f8fafc';
  const mutedCol = isLightBg ? '#64748b' : '#94a3b8';
  const borderCol = isLightBg ? '#e2e8f0' : 'rgba(255, 255, 255, 0.1)';
  const fieldBg = isLightBg ? '#f8fafc' : '#1e293b';

  const pillBtn = (active) => ({
    padding: '8px 10px',
    borderRadius: '8px',
    fontSize: '0.8rem',
    fontWeight: 600,
    cursor: 'pointer',
    border: active ? '1px solid #a855f7' : `1px solid ${borderCol}`,
    backgroundColor: active ? 'rgba(139, 92, 246, 0.22)' : fieldBg,
    color: active ? (isLightBg ? '#6d28d9' : '#e9d5ff') : mutedCol,
  });

  return createPortal(
    <div
      data-testid="bulk-ai-tutor-modal-backdrop"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 99999,
        backgroundColor: 'rgba(0, 0, 0, 0.8)',
        backdropFilter: 'blur(6px)',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '20px',
      }}
    >
      <div
        role="dialog"
        aria-modal="true"
        data-testid="bulk-ai-tutor-modal"
        onClick={(e) => e.stopPropagation()}
        style={{
          width: '100%',
          maxWidth: '520px',
          backgroundColor: bgModal,
          border: `1px solid ${borderCol}`,
          borderRadius: '16px',
          color: textCol,
          boxShadow: '0 25px 60px rgba(0, 0, 0, 0.6)',
          overflow: 'hidden',
        }}
      >
        <div
          style={{
            padding: '18px 22px',
            borderBottom: `1px solid ${borderCol}`,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div style={{ width: '36px', height: '36px', borderRadius: '9px', backgroundColor: 'rgba(139, 92, 246, 0.18)', color: '#c084fc', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
              <Bot size={19} />
            </div>
            <div>
              <h3 style={{ margin: 0, fontSize: '1.05rem', fontWeight: 700 }}>Editar Tutor IA em Lote</h3>
              <p style={{ margin: 0, fontSize: '0.8rem', color: mutedCol }}>
                {applyToAllStudents
                  ? `Aplicando para todos os alunos da plataforma (${targetCount})`
                  : `Aplicando para ${targetCount} ${targetCount === 1 ? 'aluno selecionado' : 'alunos selecionados'}`}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            disabled={saving}
            data-testid="close-bulk-ai-tutor-modal-btn"
            style={{ background: 'transparent', border: 'none', color: mutedCol, cursor: 'pointer', padding: '4px' }}
          >
            <X size={20} />
          </button>
        </div>

        <form onSubmit={handleSave} autoComplete="off" style={{ padding: '20px 22px', display: 'flex', flexDirection: 'column', gap: '18px' }}>
          <div>
            <label style={{ display: 'block', fontSize: '0.84rem', fontWeight: 600, marginBottom: '8px' }}>
              Status da Assinatura do Tutor IA
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(3, 1fr)', gap: '8px' }}>
              <button type="button" data-testid="bulk-status-keep" style={pillBtn(statusMode === 'keep')} onClick={() => setStatusMode('keep')}>
                Não alterar
              </button>
              <button type="button" data-testid="bulk-status-active" style={pillBtn(statusMode === 'active')} onClick={() => setStatusMode('active')}>
                Ativar
              </button>
              <button type="button" data-testid="bulk-status-inactive" style={pillBtn(statusMode === 'inactive')} onClick={() => setStatusMode('inactive')}>
                Desativar
              </button>
            </div>
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '0.84rem', fontWeight: 600, marginBottom: '8px' }}>
              Requisições por mês antes da cobrança
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(2, 1fr)', gap: '8px' }}>
              <button type="button" data-testid="bulk-limit-keep" style={pillBtn(limitMode === 'keep')} onClick={() => setLimitMode('keep')}>
                Não alterar
              </button>
              <button type="button" data-testid="bulk-limit-global" style={pillBtn(limitMode === 'global')} onClick={() => setLimitMode('global')}>
                Padrão global
              </button>
              <button type="button" data-testid="bulk-limit-custom" style={pillBtn(limitMode === 'custom')} onClick={() => setLimitMode('custom')}>
                Cota personalizada
              </button>
              <button type="button" data-testid="bulk-limit-vip" style={pillBtn(limitMode === 'vip')} onClick={() => setLimitMode('vip')}>
                VIP (ilimitado)
              </button>
            </div>

            {limitMode === 'custom' && (
              <div style={{ marginTop: '10px' }}>
                <label htmlFor="bulk-custom-limit-input" style={{ display: 'block', fontSize: '0.78rem', color: mutedCol, marginBottom: '6px' }}>
                  Quantidade de requisições gratuitas por mês:
                </label>
                <input
                  id="bulk-custom-limit-input"
                  name="bulk_ai_tutor_monthly_limit"
                  type="number"
                  min={0}
                  max={100000}
                  value={customLimit}
                  onChange={(e) => setCustomLimit(e.target.value)}
                  data-testid="bulk-custom-limit-input"
                  style={{
                    width: '100%',
                    padding: '9px 12px',
                    borderRadius: '8px',
                    backgroundColor: fieldBg,
                    border: `1px solid ${borderCol}`,
                    color: textCol,
                    fontSize: '0.9rem',
                    outline: 'none',
                  }}
                />
              </div>
            )}
          </div>

          <div style={{ display: 'flex', justifyContent: 'flex-end', gap: '10px', paddingTop: '8px', borderTop: `1px solid ${borderCol}` }}>
            <button
              type="button"
              onClick={onClose}
              disabled={saving}
              style={{
                padding: '9px 16px',
                borderRadius: '8px',
                border: `1px solid ${borderCol}`,
                background: 'transparent',
                color: mutedCol,
                fontSize: '0.86rem',
                fontWeight: 600,
                cursor: 'pointer',
              }}
            >
              Cancelar
            </button>
            <button
              type="submit"
              disabled={saving || nothingToChange}
              data-testid="save-bulk-ai-tutor-btn"
              style={{
                display: 'inline-flex',
                alignItems: 'center',
                gap: '7px',
                padding: '9px 18px',
                borderRadius: '8px',
                border: 'none',
                background: nothingToChange ? '#475569' : 'linear-gradient(135deg, #7c3aed 0%, #6366f1 100%)',
                color: '#ffffff',
                fontSize: '0.86rem',
                fontWeight: 700,
                cursor: saving || nothingToChange ? 'not-allowed' : 'pointer',
                opacity: saving || nothingToChange ? 0.65 : 1,
              }}
            >
              {saving ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
              <span>{saving ? 'Salvando...' : 'Aplicar aos Selecionados'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
}
