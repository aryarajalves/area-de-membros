import React, { useEffect, useState } from 'react';
import { X, ShieldCheck, Check, Copy, KeyRound, BookOpen, Loader2 } from 'lucide-react';
import { formatBrasiliaDateTime } from '../student-management/studentDateUtils';
import CreateInviteCollectiveOptions from './CreateInviteCollectiveOptions';
import {
  CourseSelectionList,
  COURSE_ACCESS_DURATION_OPTIONS,
  parseCustomDuration,
  formatCustomDuration,
} from './CourseSelectionList';

export {
  CourseSelectionList,
  COURSE_ACCESS_DURATION_OPTIONS,
  parseCustomDuration,
  formatCustomDuration,
};

export function CreateInviteModal({
  isOpen,
  onClose,
  onSubmit,
  error,
  inviteRole,
  setInviteRole,
  expireHours,
  setExpireHours,
  courses = [],
  selectedCourseIds = [],
  setSelectedCourseIds = () => {},
  courseAccessMap = {},
  setCourseAccessMap = () => {},
  generatedInvite,
  copied,
  onCopy,
  onFinish,
  onRedirect,
}) {
  const [maxUsesMode, setMaxUsesMode] = useState('single');
  const [maxUsesCustom, setMaxUsesCustom] = useState(50);
  const [allowExistingUsers, setAllowExistingUsers] = useState(false);

  useEffect(() => {
    if (!isOpen) return undefined;
    const onKey = (e) => { if (e.key === 'Escape') onClose(); };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleFormSubmit = (e) => {
    const resolvedMaxUses = maxUsesMode === 'unlimited' ? 0 : maxUsesMode === 'custom' ? Math.max(2, parseInt(maxUsesCustom, 10) || 2) : 1;
    onSubmit(e, { max_uses: resolvedMaxUses, allow_existing_users: inviteRole === 'aluno' && allowExistingUsers });
  };

  const toggleCourse = (courseId, checked) => {
    if (checked) {
      setSelectedCourseIds([...selectedCourseIds, courseId]);
      if (!courseAccessMap[courseId]) {
        setCourseAccessMap((prev) => ({ ...prev, [courseId]: 'lifetime' }));
      }
    } else {
      setSelectedCourseIds(selectedCourseIds.filter((id) => id !== courseId));
    }
  };

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" style={{ padding: '16px' }}>
      <div className="modal-content" data-testid="create-invite-modal-content" style={{ maxHeight: '90vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>
        <div className="modal-header" style={{ flexShrink: 0 }}>
          <h3>Gerar Link de Convite</h3>
          <button type="button" className="close-modal-btn" onClick={onClose} data-testid="close-modal-btn">
            <X size={18} />
          </button>
        </div>

        {!generatedInvite ? (
          <form onSubmit={handleFormSubmit} className="modal-form" autoComplete="off" style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, overflow: 'hidden' }}>
            <div data-testid="create-invite-modal-body" style={{ flex: 1, overflowY: 'auto', paddingRight: '4px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
            {error && <div className="auth-error-banner">{error}</div>}

            <div className="form-group">
              <label htmlFor="invite-role">Tipo de Usuário</label>
              <select id="invite-role" value={inviteRole} onChange={(e) => setInviteRole(e.target.value)} data-testid="invite-role-select">
                <option value="aluno">Aluno</option>
                <option value="admin">Administrador (Admin)</option>
              </select>
              <small className="help-text">* O perfil Super Admin não pode ser criado via convite.</small>
            </div>

            {inviteRole === 'aluno' && (
              <div className="form-group" data-testid="invite-courses-section">
                <label style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                  <BookOpen size={15} color="#2563eb" />
                  <span>Produtos / Cursos Liberados e Tempo de Acesso</span>
                </label>
                <small className="help-text" style={{ display: 'block', marginBottom: '6px' }}>
                  Marque os produtos que o aluno terá acesso e escolha o tempo de duração de cada um:
                </small>
                <CourseSelectionList
                  prefix="invite"
                  courses={courses}
                  selectedCourseIds={selectedCourseIds}
                  courseAccessMap={courseAccessMap}
                  setCourseAccessMap={setCourseAccessMap}
                  toggleCourse={toggleCourse}
                  emptyText="Nenhum curso cadastrado ainda. Você poderá liberá-los após o aluno criar a conta."
                />
              </div>
            )}

            <CreateInviteCollectiveOptions
              inviteRole={inviteRole}
              maxUsesMode={maxUsesMode}
              setMaxUsesMode={setMaxUsesMode}
              maxUsesCustom={maxUsesCustom}
              setMaxUsesCustom={setMaxUsesCustom}
              allowExistingUsers={allowExistingUsers}
              setAllowExistingUsers={setAllowExistingUsers}
            />

            <div className="form-group">
              <label htmlFor="expire-hours">Tempo para expirar o link do convite</label>
              <select id="expire-hours" value={expireHours} onChange={(e) => setExpireHours(e.target.value)} data-testid="expire-hours-select">
                <option value="0">Indefinido (não expira)</option>
                <option value="1">1 hora</option>
                <option value="6">6 horas</option>
                <option value="12">12 horas</option>
                <option value="24">24 horas (1 dia)</option>
                <option value="48">48 horas (2 dias)</option>
                <option value="168">7 dias</option>
              </select>
            </div>
            </div>

            <div className="modal-actions" data-testid="create-invite-modal-actions" style={{ flexShrink: 0, marginTop: '12px', paddingTop: '12px', borderTop: '1px solid rgba(255, 255, 255, 0.08)' }}>
              <button type="button" onClick={onClose} className="cancel-btn">Cancelar</button>
              <button type="submit" className="primary-btn" data-testid="generate-invite-submit-btn">Gerar Convite</button>
            </div>
          </form>
        ) : (
          <div className="generated-invite-view" style={{ overflowY: 'auto' }}>
            <div className="invite-success-badge">
              <ShieldCheck size={28} />
              <h4>Link de convite criado com sucesso!</h4>
              <p>
                Perfil: <strong>{generatedInvite.role === 'admin' ? 'Admin' : 'Aluno'}</strong> | 
                {expireHours === '0' || expireHours === 0 ? (
                  <span> Validade: <strong>Indefinido (não expira)</strong></span>
                ) : (
                  <span> Expira em <strong>{expireHours} hora(s)</strong></span>
                )}
              </p>
              {generatedInvite.created_at && (
                <p style={{ marginTop: '4px', fontSize: '12px', color: '#64748b' }}>
                  Criado em: <strong style={{ color: '#0284c7' }}>{formatBrasiliaDateTime(generatedInvite.created_at)}</strong> (Horário de Brasília)
                </p>
              )}
            </div>

            <div className="invite-link-box">
              <input
                type="text"
                readOnly
                value={generatedInvite.fullUrl}
                data-testid="generated-link-input"
              />
              <button
                type="button"
                onClick={onCopy}
                className="copy-btn"
                data-testid="copy-invite-btn"
              >
                {copied ? <Check size={18} /> : <Copy size={18} />}
                <span>{copied ? 'Copiado!' : 'Copiar'}</span>
              </button>
            </div>

            <div className="modal-actions">
              <a
                href={generatedInvite.fullUrl}
                className="primary-btn redirect-link-btn"
                data-testid="open-invite-page-link"
                onClick={onRedirect}
              >
                Acessar Tela de Cadastro
              </a>
              <button
                type="button"
                onClick={onFinish}
                className="cancel-btn"
                data-testid="close-invite-modal-btn"
              >
                Fechar
              </button>
            </div>
          </div>
        )}
      </div>
    </div>
  );
}

export function EditUserRoleModal({
  isOpen,
  onClose,
  editingUser,
  selectedRole,
  setSelectedRole,
  editForm,
  setEditForm = () => {},
  savingEdit = false,
  courses = [],
  selectedCourseIds = [],
  setSelectedCourseIds = () => {},
  blockedCourseIds = [],
  setBlockedCourseIds = () => {},
  courseAccessMap = {},
  setCourseAccessMap = () => {},
  onSave,
}) {
  useEffect(() => {
    if (!isOpen) return undefined;
    const handleKeyDown = (e) => {
      if (e.key === 'Escape' && !savingEdit) onClose();
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose, savingEdit]);

  if (!isOpen || !editingUser) return null;

  const currentName = editForm ? editForm.name : (editingUser.name || '');
  const currentEmail = editForm ? editForm.email : (editingUser.email || '');
  const currentPhone = editForm ? editForm.phone : (editingUser.phone || '');

  const updateField = (field, value) => {
    setEditForm((prev) => ({
      name: prev?.name ?? editingUser.name ?? '',
      email: prev?.email ?? editingUser.email ?? '',
      phone: prev?.phone ?? editingUser.phone ?? '',
      [field]: value,
    }));
  };

  const toggleCourse = (courseId, checked) => {
    if (checked) {
      setSelectedCourseIds([...selectedCourseIds, courseId]);
      if (!courseAccessMap[courseId]) {
        setCourseAccessMap((prev) => ({ ...prev, [courseId]: 'lifetime' }));
      }
    } else {
      setSelectedCourseIds(selectedCourseIds.filter((id) => id !== courseId));
    }
  };

  const toggleBlockedCourse = (courseId, shouldBlock) => {
    setBlockedCourseIds((prev) =>
      shouldBlock ? Array.from(new Set([...prev, courseId])) : prev.filter((id) => id !== courseId)
    );
  };

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true" style={{ padding: '16px' }}>
      <div
        className="modal-content"
        data-testid="edit-user-modal-content"
        style={{ maxHeight: '90vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' }}
      >
        <div className="modal-header" style={{ flexShrink: 0 }}>
          <h3>Editar Usuário</h3>
          <button
            type="button"
            className="close-modal-btn"
            onClick={onClose}
            disabled={savingEdit}
            data-testid="close-edit-modal-btn"
          >
            <X size={18} />
          </button>
        </div>

        <form
          onSubmit={onSave}
          className="modal-form"
          autoComplete="off"
          style={{ display: 'flex', flexDirection: 'column', flex: 1, minHeight: 0, overflow: 'hidden' }}
        >
          <div style={{ flex: 1, overflowY: 'auto', paddingRight: '4px', display: 'flex', flexDirection: 'column', gap: '12px' }}>
          <div className="form-group">
            <label htmlFor="edit-user-name">Nome</label>
            <input
              id="edit-user-name"
              name="edit_member_full_name"
              type="text"
              value={currentName}
              onChange={(e) => updateField('name', e.target.value)}
              placeholder="Nome completo do usuário"
              autoComplete="off"
              maxLength={150}
              required
              data-testid="edit-user-name-input"
            />
          </div>

          <div className="form-group">
            <label htmlFor="edit-user-email">E-mail</label>
            <input
              id="edit-user-email"
              name="edit_member_contact_email"
              type="email"
              value={currentEmail}
              onChange={(e) => updateField('email', e.target.value)}
              placeholder="email@exemplo.com"
              autoComplete="off"
              maxLength={150}
              required
              data-testid="edit-user-email-input"
            />
          </div>

          <div className="form-group">
            <label htmlFor="edit-user-phone">WhatsApp / Telefone</label>
            <input
              id="edit-user-phone"
              name="edit_member_whatsapp"
              type="tel"
              value={currentPhone}
              onChange={(e) => updateField('phone', e.target.value)}
              placeholder="Ex: +55 (85) 99999-9999"
              autoComplete="off"
              maxLength={30}
              data-testid="edit-user-phone-input"
            />
          </div>

          <div className="form-group">
            <label htmlFor="user-role-select">Tipo de Usuário</label>
            <select
              id="user-role-select"
              value={selectedRole}
              onChange={(e) => setSelectedRole(e.target.value)}
              data-testid="edit-role-select"
            >
              <option value="aluno">Aluno</option>
              <option value="aluno_interno">Aluno Interno</option>
              <option value="admin">Administrador (Admin)</option>
            </select>
            <small className="help-text">
              * O perfil Super Admin não pode ser atribuído a outros usuários.
            </small>
          </div>

          {(selectedRole === 'aluno' || selectedRole === 'aluno_interno') && (
            <div className="form-group" data-testid="edit-user-courses-section">
              <label style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                <BookOpen size={15} color="#2563eb" />
                <span>Produtos / Cursos Liberados e Tempo de Acesso</span>
              </label>
              <small className="help-text" style={{ display: 'block', marginBottom: '6px' }}>
                Marque os produtos que este aluno tem acesso e defina o período de acesso para cada um:
              </small>
              <CourseSelectionList
                prefix="edit"
                courses={courses}
                selectedCourseIds={selectedCourseIds}
                blockedCourseIds={blockedCourseIds}
                onToggleBlockedCourse={toggleBlockedCourse}
                courseAccessMap={courseAccessMap}
                setCourseAccessMap={setCourseAccessMap}
                toggleCourse={toggleCourse}
                emptyText='Nenhum curso cadastrado no momento. Cadastre cursos na aba "Cursos".'
              />
            </div>
          )}

          </div>

          <div
            className="modal-actions"
            style={{
              flexShrink: 0,
              marginTop: '12px',
              paddingTop: '12px',
              borderTop: '1px solid rgba(255, 255, 255, 0.08)',
            }}
          >
            <button type="button" onClick={onClose} className="cancel-btn" disabled={savingEdit}>
              Cancelar
            </button>
            <button
              type="submit"
              className="primary-btn"
              disabled={savingEdit}
              data-testid="save-role-btn"
              style={{ display: 'inline-flex', alignItems: 'center', gap: '6px' }}
            >
              {savingEdit && <Loader2 size={15} className="spin" />}
              <span>{savingEdit ? 'Salvando...' : 'Salvar Alteração'}</span>
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export function ResetPasswordModal({
  isOpen,
  onClose,
  resetData,
  resetCopied,
  onCopyResetLink,
  onRedirect,
}) {
  if (!isOpen || !resetData) return null;

  return (
    <div className="modal-overlay" role="dialog" aria-modal="true">
      <div className="modal-content">
        <div className="modal-header">
          <h3>Link de Redefinição de Senha</h3>
          <button
            type="button"
            className="close-modal-btn"
            onClick={onClose}
            data-testid="close-reset-modal-btn"
          >
            <X size={18} />
          </button>
        </div>

        <div className="generated-invite-view">
          <div className="invite-success-badge">
            <KeyRound size={28} />
            <h4>Link de redefinição gerado com sucesso!</h4>
            <p>
              Usuário: <strong>{resetData.user_name}</strong> ({resetData.user_email})
            </p>
            <small>Este link é seguro e expira em 24 horas.</small>
          </div>

          <div className="invite-link-box">
            <input
              type="text"
              readOnly
              value={resetData.fullUrl}
              data-testid="generated-reset-link-input"
            />
            <button
              type="button"
              onClick={onCopyResetLink}
              className="copy-btn"
              data-testid="copy-reset-link-btn"
            >
              {resetCopied ? <Check size={18} /> : <Copy size={18} />}
              <span>{resetCopied ? 'Copiado!' : 'Copiar'}</span>
            </button>
          </div>

          <div className="modal-actions">
            <a
              href={resetData.fullUrl}
              className="primary-btn redirect-link-btn"
              data-testid="open-reset-page-link"
              onClick={onRedirect}
            >
              Acessar Tela de Redefinição
            </a>
            <button
              type="button"
              onClick={onClose}
              className="cancel-btn"
            >
              Fechar
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
