import React, { useState, useEffect } from 'react';
import { Mail, Loader2, CheckCircle2, X } from 'lucide-react';
import { useToast } from '../context/ToastContext';

export default function ForgotPasswordModal({ isOpen, onClose }) {
  const { addToast } = useToast();
  const [email, setEmail] = useState('');
  const [loading, setLoading] = useState(false);
  const [sent, setSent] = useState(false);

  useEffect(() => {
    if (isOpen) {
      setEmail('');
      setSent(false);
      setLoading(false);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e) => {
    e.preventDefault();
    const cleanEmail = email.trim();
    if (!cleanEmail || !cleanEmail.includes('@')) {
      addToast('Informe um e-mail válido.', 'error');
      return;
    }

    try {
      setLoading(true);
      const res = await fetch('/api/v1/auth/forgot-password', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: cleanEmail })
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        throw new Error(data.detail || 'Não foi possível enviar o link de redefinição.');
      }
      setSent(true);
      addToast(
        data.message || 'Se o e-mail estiver cadastrado, enviaremos um link para redefinir sua senha.',
        'success'
      );
    } catch (err) {
      addToast(err.message || 'Erro ao solicitar redefinição de senha.', 'error');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div
      data-testid="forgot-password-modal"
      style={{
        position: 'fixed',
        inset: 0,
        backgroundColor: 'rgba(0, 0, 0, 0.72)',
        backdropFilter: 'blur(4px)',
        zIndex: 1200,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        padding: '16px'
      }}
    >
      <div
        style={{
          width: '100%',
          maxWidth: '420px',
          backgroundColor: '#ffffff',
          borderRadius: '14px',
          border: '1px solid #e2e8f0',
          boxShadow: '0 20px 50px rgba(0, 0, 0, 0.35)',
          overflow: 'hidden'
        }}
      >
        <div
          style={{
            padding: '18px 20px',
            borderBottom: '1px solid #f1f5f9',
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between'
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div
              style={{
                width: '34px',
                height: '34px',
                borderRadius: '8px',
                backgroundColor: '#e0f2fe',
                color: '#0284c7',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center'
              }}
            >
              <Mail size={18} />
            </div>
            <h3 style={{ margin: 0, fontSize: '16px', fontWeight: 700, color: '#0f172a' }}>
              Redefinir Senha
            </h3>
          </div>
          <button
            type="button"
            disabled={loading}
            onClick={onClose}
            data-testid="btn-close-forgot-password-modal"
            aria-label="Fechar"
            style={{
              background: 'transparent',
              border: 'none',
              color: '#64748b',
              cursor: loading ? 'not-allowed' : 'pointer',
              padding: '4px',
              display: 'flex'
            }}
          >
            <X size={18} />
          </button>
        </div>

        <div style={{ padding: '20px' }}>
          {sent ? (
            <div
              data-testid="forgot-password-success"
              style={{ textAlign: 'center', display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '12px', padding: '8px 0' }}
            >
              <CheckCircle2 size={40} color="#10b981" />
              <p style={{ margin: 0, fontSize: '14px', color: '#334155', lineHeight: 1.5 }}>
                Se o e-mail <strong>{email.trim()}</strong> estiver cadastrado, enviaremos um link para redefinir sua senha. Verifique sua caixa de entrada e spam.
              </p>
            </div>
          ) : (
            <form onSubmit={handleSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '14px' }}>
              <p style={{ margin: 0, fontSize: '13.5px', color: '#64748b', lineHeight: 1.5 }}>
                Informe o e-mail da sua conta para receber um link seguro de redefinição de senha (válido por 30 minutos).
              </p>
              <div style={{ display: 'flex', flexDirection: 'column', gap: '6px' }}>
                <label htmlFor="forgot-password-email" style={{ fontSize: '13px', fontWeight: 600, color: '#334155' }}>
                  E-mail
                </label>
                <input
                  id="forgot-password-email"
                  type="email"
                  required
                  disabled={loading}
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="seu@email.com"
                  data-testid="forgot-password-email-input"
                  style={{
                    width: '100%',
                    boxSizing: 'border-box',
                    padding: '10px 12px',
                    borderRadius: '8px',
                    border: '1px solid #cbd5e1',
                    fontSize: '14px',
                    color: '#0f172a',
                    outline: 'none'
                  }}
                />
              </div>

              <button
                type="submit"
                disabled={loading}
                data-testid="forgot-password-submit-btn"
                style={{
                  width: '100%',
                  padding: '11px 16px',
                  borderRadius: '8px',
                  border: 'none',
                  backgroundColor: '#0284c7',
                  color: '#ffffff',
                  fontSize: '14px',
                  fontWeight: 600,
                  cursor: loading ? 'not-allowed' : 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  justifyContent: 'center',
                  gap: '8px',
                  opacity: loading ? 0.75 : 1
                }}
              >
                {loading && <Loader2 size={16} className="animate-spin" />}
                <span>{loading ? 'Enviando...' : 'Enviar Link de Redefinição'}</span>
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
