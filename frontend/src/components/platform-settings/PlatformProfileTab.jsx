import React, { useState, useEffect } from 'react';
import { User, Mail, Phone, Lock, Eye, EyeOff, ShieldAlert, Calendar, PlayCircle } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import ProfileAvatarSection from './ProfileAvatarSection';
import ProfileGamificationCard from './ProfileGamificationCard';
import PhoneWithDdiInput from './PhoneWithDdiInput';
import ZodiacBadge from '../common/ZodiacBadge';
import useIsAstrologyPlatform from '../../hooks/useIsAstrologyPlatform';
import DeleteAccountSection from './DeleteAccountSection';
import BlockedUsersSection from './BlockedUsersSection';
import PlatformAdminFeatureControlsSection from './PlatformAdminFeatureControlsSection';

export default function PlatformProfileTab({
  currentUser,
  onUserUpdated,
  cardBg,
  cardBorder,
  textColor,
  subTextColor,
  isLightBg,
  onNavigateTab
}) {
  const { addToast } = useToast();
  const isAstrology = useIsAstrologyPlatform();

  const isSuperAdmin = currentUser?.role === 'superadmin';

  const [name, setName] = useState(currentUser?.name || '');
  const [email, setEmail] = useState(currentUser?.email || '');
  const [phone, setPhone] = useState(currentUser?.phone || '');
  const [birthDate, setBirthDate] = useState(currentUser?.birth_date ? String(currentUser.birth_date).slice(0, 10) : '');
  const [avatarUrl, setAvatarUrl] = useState(currentUser?.avatar_url || '');
  const [autoplayEnabled, setAutoplayEnabled] = useState(currentUser?.autoplay_enabled !== false);

  const [newPassword, setNewPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);

  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (currentUser) {
      setName(currentUser.name || '');
      setEmail(currentUser.email || '');
      setPhone(currentUser.phone || '');
      setBirthDate(currentUser.birth_date ? String(currentUser.birth_date).slice(0, 10) : '');
      setAvatarUrl(currentUser.avatar_url || '');
      setAutoplayEnabled(currentUser.autoplay_enabled !== false);
    }
  }, [currentUser]);

  const handleSubmit = async (e) => {
    e.preventDefault();

    if (!isSuperAdmin) {
      if (!name.trim()) {
        addToast('O nome do usuário é obrigatório.', 'error');
        return;
      }
      if (!email.trim()) {
        addToast('O e-mail é obrigatório.', 'error');
        return;
      }
      if (newPassword) {
        if (newPassword !== confirmPassword) {
          addToast('A confirmação de senha não confere.', 'error');
          return;
        }
        if (newPassword.length < 12) {
          addToast('A nova senha deve ter no mínimo 12 caracteres.', 'error');
          return;
        }
      }
    }

    setSaving(true);
    const token = localStorage.getItem('auth_token');

    try {
      const payload = {
        avatar_url: avatarUrl,
        phone: (phone || '').trim(),
        birth_date: birthDate ? birthDate : null,
        autoplay_enabled: autoplayEnabled,
      };

      if (!isSuperAdmin) {
        payload.name = name.trim();
        payload.email = email.trim();
        if (newPassword.trim()) {
          payload.password = newPassword.trim();
        }
      }

      const res = await fetch('/api/v1/auth/me', {
        method: 'PATCH',
        headers: {
          'Content-Type': 'application/json',
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify(payload),
      });

      if (res.ok) {
        const updated = await res.json();
        try {
          localStorage.setItem('area_de_membros_autoplay_enabled', String(autoplayEnabled));
        } catch {
          // ignora
        }
        if (onUserUpdated) {
          onUserUpdated(updated);
        }
        setNewPassword('');
        setConfirmPassword('');
        addToast('Dados do perfil salvos com sucesso!', 'success');
      } else {
        const err = await res.json().catch(() => ({}));
        throw new Error(err.detail || 'Erro ao salvar perfil.');
      }
    } catch (err) {
      addToast(err.message || 'Falha ao atualizar dados do perfil.', 'error');
    } finally {
      setSaving(false);
    }
  };

  const userInitial = (name || currentUser?.name || 'U').charAt(0).toUpperCase();

  const inputStyle = {
    width: '100%',
    padding: '11px 14px',
    borderRadius: '8px',
    border: cardBorder,
    backgroundColor: isLightBg ? '#f8fafc' : 'rgba(15, 23, 42, 0.65)',
    color: textColor,
    fontSize: '14px',
    outline: 'none',
    boxSizing: 'border-box',
    transition: 'border-color 0.2s',
  };

  const disabledInputStyle = {
    ...inputStyle,
    backgroundColor: isLightBg ? '#e2e8f0' : 'rgba(30, 41, 59, 0.45)',
    color: subTextColor,
    cursor: 'not-allowed',
    borderStyle: 'dashed',
  };

  return (
    <div
      style={{
        backgroundColor: cardBg,
        border: cardBorder,
        borderRadius: '16px',
        padding: '28px',
        maxWidth: '820px',
        boxSizing: 'border-box',
      }}
      data-testid="platform-profile-tab"
    >
      <div style={{ marginBottom: '24px' }}>
        <h2 style={{ fontSize: '18px', fontWeight: 700, margin: '0 0 6px 0', color: textColor }}>
          Meu Perfil e Identidade
        </h2>
        <p style={{ fontSize: '13.5px', color: subTextColor, margin: 0 }}>
          Atualize seus dados cadastrais, informações de contato e a sua foto de perfil exibida no sistema.
        </p>
      </div>

      {/* Bloco de Nível RPG e Ranking Atual do Usuário */}
      <ProfileGamificationCard
        currentUser={currentUser}
        cardBorder={cardBorder}
        isLightBg={isLightBg}
        onNavigateTab={onNavigateTab}
      />

      {isSuperAdmin && (
        <div
          style={{
            display: 'flex',
            alignItems: 'flex-start',
            gap: '12px',
            backgroundColor: 'rgba(234, 179, 8, 0.12)',
            border: '1px solid rgba(234, 179, 8, 0.35)',
            borderRadius: '10px',
            padding: '14px 16px',
            marginBottom: '24px',
          }}
          data-testid="superadmin-notice-banner"
        >
          <ShieldAlert size={20} color="#eab308" style={{ flexShrink: 0, marginTop: '2px' }} />
          <div style={{ fontSize: '13px', color: isLightBg ? '#854d0e' : '#fef08a', lineHeight: 1.5 }}>
            <strong>Conta Super Administrador Protegida:</strong> Por políticas de segurança da conta mestre do sistema,
            o nome, e-mail e senha do Super Admin são protegidos e não podem ser alterados por esta tela.
            <strong> Você pode alterar livremente a sua foto de perfil / logo abaixo.</strong>
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit}>
        {/* Bloco Foto / Logo do Usuário */}
        <ProfileAvatarSection
          avatarUrl={avatarUrl}
          setAvatarUrl={setAvatarUrl}
          userInitial={userInitial}
          onUserUpdated={onUserUpdated}
          cardBorder={cardBorder}
          textColor={textColor}
          subTextColor={subTextColor}
        />

        {/* Campos de Dados Pessoais */}
        <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '18px', marginBottom: '18px' }}>
          <div>
            <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, marginBottom: '6px', color: textColor }}>
              Nome do Contato / Usuário {isSuperAdmin && <Lock size={12} style={{ display: 'inline', marginLeft: '4px' }} />}
            </label>
            <input
              type="text"
              value={name}
              onChange={(e) => setName(e.target.value)}
              disabled={isSuperAdmin}
              placeholder="Seu nome completo"
              style={isSuperAdmin ? disabledInputStyle : inputStyle}
              data-testid="profile-input-name"
            />
            {isSuperAdmin && (
              <span style={{ fontSize: '11px', color: subTextColor, marginTop: '4px', display: 'block' }}>
                Protegido na conta Super Admin
              </span>
            )}
          </div>

          <div>
            <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, marginBottom: '6px', color: textColor }}>
              E-mail de Acesso {isSuperAdmin && <Lock size={12} style={{ display: 'inline', marginLeft: '4px' }} />}
            </label>
            <input
              type="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              disabled={isSuperAdmin}
              placeholder="seuemail@exemplo.com"
              style={isSuperAdmin ? disabledInputStyle : inputStyle}
              data-testid="profile-input-email"
            />
            {isSuperAdmin && (
              <span style={{ fontSize: '11px', color: subTextColor, marginTop: '4px', display: 'block' }}>
                Protegido na conta Super Admin
              </span>
            )}
          </div>
        </div>

        {/* WhatsApp / Telefone com Seletor de DDI & Data de Nascimento */}
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(280px, 1fr))', gap: '18px', marginBottom: '22px' }}>
          <div>
            <label style={{ display: 'block', fontSize: '13px', fontWeight: 600, marginBottom: '6px', color: textColor }}>
              WhatsApp / Telefone de Contato
            </label>
            <PhoneWithDdiInput
              value={phone}
              onChange={(val) => setPhone(val)}
              isLightBg={isLightBg}
              textColor={textColor}
              subTextColor={subTextColor}
              cardBorder={cardBorder}
            />
          </div>

          <div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: '6px', minHeight: '22px' }}>
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px', fontSize: '13px', fontWeight: 600, color: textColor, margin: 0 }}>
                <Calendar size={14} color="#38bdf8" />
                <span>Data de Nascimento</span>
              </label>
              {isAstrology && birthDate && (
                <ZodiacBadge birthDate={birthDate} size="sm" />
              )}
            </div>
            <input
              type="date"
              value={birthDate}
              onChange={(e) => setBirthDate(e.target.value)}
              style={{
                ...inputStyle,
                colorScheme: isLightBg ? 'light' : 'dark',
                cursor: 'pointer'
              }}
              data-testid="profile-input-birth-date"
            />
          </div>
        </div>

        {/* Bloco de Troca de Senha */}
        <div
          style={{
            borderTop: cardBorder,
            paddingTop: '20px',
            marginBottom: '26px',
          }}
        >
          <h4 style={{ fontSize: '14.5px', fontWeight: 600, margin: '0 0 6px 0', color: textColor }}>
            Segurança e Troca de Senha
          </h4>

          {isSuperAdmin ? (
            <div
              style={{
                fontSize: '12.5px',
                color: subTextColor,
                backgroundColor: isLightBg ? '#f1f5f9' : 'rgba(255, 255, 255, 0.03)',
                padding: '12px 14px',
                borderRadius: '8px',
                border: cardBorder,
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
              }}
              data-testid="superadmin-password-blocked-box"
            >
              <Lock size={14} />
              <span>A troca de senha do Super Admin é bloqueada por esta tela por segurança mestre.</span>
            </div>
          ) : (
            <>
              <p style={{ fontSize: '12.5px', color: subTextColor, margin: '0 0 14px 0' }}>
                Preencha os campos abaixo apenas se desejar alterar a sua senha de acesso. Mínimo 12 caracteres, incluindo maiúscula, minúscula, número e símbolo.
              </p>

              <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '16px' }}>
                <div style={{ position: 'relative' }}>
                  <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '6px', color: textColor }}>
                    Nova Senha
                  </label>
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={newPassword}
                    onChange={(e) => setNewPassword(e.target.value)}
                    placeholder="Mínimo 12 caracteres"
                    style={{ ...inputStyle, paddingRight: '40px' }}
                    data-testid="profile-input-new-password"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword(!showPassword)}
                    style={{
                      position: 'absolute',
                      right: '10px',
                      top: '32px',
                      background: 'none',
                      border: 'none',
                      color: subTextColor,
                      cursor: 'pointer',
                    }}
                    title={showPassword ? 'Ocultar' : 'Exibir'}
                  >
                    {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                  </button>
                </div>

                <div>
                  <label style={{ display: 'block', fontSize: '12.5px', fontWeight: 600, marginBottom: '6px', color: textColor }}>
                    Confirmar Nova Senha
                  </label>
                  <input
                    type={showPassword ? 'text' : 'password'}
                    value={confirmPassword}
                    onChange={(e) => setConfirmPassword(e.target.value)}
                    placeholder="Repita a nova senha"
                    style={inputStyle}
                    data-testid="profile-input-confirm-password"
                  />
                </div>
              </div>
            </>
          )}
        </div>

        {/* Bloco de Preferências de Aulas e Reprodução */}
        <div
          style={{
            borderTop: cardBorder,
            paddingTop: '20px',
            marginBottom: '26px',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', flexWrap: 'wrap', gap: '14px' }}>
            <div style={{ flex: 1, minWidth: '260px' }}>
              <div style={{ display: 'flex', alignItems: 'center', gap: '8px', marginBottom: '4px' }}>
                <PlayCircle size={16} color="#38bdf8" />
                <h4 style={{ fontSize: '14.5px', fontWeight: 600, margin: 0, color: textColor }}>
                  Reprodução Automática de Aulas
                </h4>
              </div>
              <p style={{ fontSize: '12.5px', color: subTextColor, margin: 0, lineHeight: 1.4 }}>
                Avançar automaticamente para a próxima aula com contagem de 5 segundos ao concluir o vídeo. Desative caso prefira assistir no seu próprio ritmo sem pular sozinho.
              </p>
            </div>

            <button
              type="button"
              role="switch"
              aria-checked={autoplayEnabled}
              onClick={() => setAutoplayEnabled(!autoplayEnabled)}
              data-testid="switch-autoplay-enabled"
              title={autoplayEnabled ? 'Desativar avanço automático' : 'Ativar avanço automático'}
              style={{
                position: 'relative',
                width: '48px',
                height: '26px',
                borderRadius: '13px',
                backgroundColor: autoplayEnabled ? '#0284c7' : (isLightBg ? '#cbd5e1' : 'rgba(255, 255, 255, 0.15)'),
                border: 'none',
                cursor: 'pointer',
                transition: 'background-color 0.2s ease',
                flexShrink: 0,
                padding: 0,
                outline: 'none',
                boxShadow: autoplayEnabled ? '0 0 10px rgba(2, 132, 199, 0.5)' : 'none',
              }}
            >
              <span
                style={{
                  position: 'absolute',
                  top: '3px',
                  left: autoplayEnabled ? '25px' : '3px',
                  width: '20px',
                  height: '20px',
                  borderRadius: '50%',
                  backgroundColor: '#ffffff',
                  boxShadow: '0 2px 4px rgba(0, 0, 0, 0.2)',
                  transition: 'left 0.2s ease',
                }}
              />
            </button>
          </div>
        </div>

        {/* Botão de Envio */}
        <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
          <button
            type="submit"
            disabled={saving}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '8px',
              backgroundColor: '#0284c7',
              color: '#ffffff',
              border: 'none',
              borderRadius: '10px',
              padding: '11px 24px',
              fontSize: '13.5px',
              fontWeight: 700,
              cursor: saving ? 'not-allowed' : 'pointer',
              opacity: saving ? 0.7 : 1,
              boxShadow: '0 4px 14px rgba(2, 132, 199, 0.4)',
              transition: 'all 0.15s ease',
            }}
            data-testid="btn-save-profile"
          >
            <span>{saving ? 'Salvando...' : 'Salvar Alterações'}</span>
          </button>
        </div>
      </form>

      <PlatformAdminFeatureControlsSection
        currentUser={currentUser}
        cardBg={cardBg}
        cardBorder={cardBorder}
        textColor={textColor}
        subTextColor={subTextColor}
        addToast={addToast}
      />

      <BlockedUsersSection cardBorder={cardBorder} textColor={textColor} subTextColor={subTextColor} />
      {!isSuperAdmin && (
        <DeleteAccountSection
          cardBorder={cardBorder}
          textColor={textColor}
          subTextColor={subTextColor}
          isLightBg={isLightBg}
        />
      )}
    </div>
  );
}
