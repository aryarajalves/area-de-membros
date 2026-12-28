import { render, screen, fireEvent, within } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import {
  COURSE_ACCESS_DURATION_OPTIONS,
  CreateInviteModal,
  EditUserRoleModal,
  parseCustomDuration,
  formatCustomDuration,
} from './UserModals';

describe('UserModals & Short Trial Access Duration (Hours, Days, Custom)', () => {
  it('inclui todas as opções de horas, dias e customizado em COURSE_ACCESS_DURATION_OPTIONS', () => {
    const values = COURSE_ACCESS_DURATION_OPTIONS.map((o) => o.value);
    expect(values).toContain('1_hour');
    expect(values).toContain('2_hours');
    expect(values).toContain('4_hours');
    expect(values).toContain('6_hours');
    expect(values).toContain('12_hours');
    expect(values).toContain('1_day');
    expect(values).toContain('2_days');
    expect(values).toContain('3_days');
    expect(values).toContain('4_days');
    expect(values).toContain('5_days');
    expect(values).toContain('6_days');
    expect(values).toContain('7_days');
    expect(values).toContain('lifetime');
    expect(values).toContain('1_month');
    expect(values).toContain('custom');
  });

  it('permite escolher horas no EditUserRoleModal', () => {
    const mockCourses = [
      { id: 20, title: 'Astrowake', thumbnail_url: null },
    ];
    const mockSetCourseAccessMap = vi.fn();

    render(
      <EditUserRoleModal
        isOpen={true}
        onClose={vi.fn()}
        editingUser={{ id: 5, name: 'Lead Teste', email: 'lead@teste.com' }}
        selectedRole="aluno"
        setSelectedRole={vi.fn()}
        courses={mockCourses}
        selectedCourseIds={[20]}
        setSelectedCourseIds={vi.fn()}
        courseAccessMap={{ 20: '6_hours' }}
        setCourseAccessMap={mockSetCourseAccessMap}
        onSave={vi.fn()}
      />
    );

    const durationSelect = screen.getByTestId('edit-course-duration-20');
    expect(durationSelect).toHaveValue('6_hours');

    fireEvent.change(durationSelect, { target: { value: '12_hours' } });
    expect(mockSetCourseAccessMap).toHaveBeenCalledWith(expect.any(Function));
  });

  it('exibe campos numéricos de dias e horas ao escolher a opção personalizada', () => {
    const mockCourses = [
      { id: 20, title: 'Astrowake', thumbnail_url: null },
    ];
    let accessMap = { 20: 'custom:2d_6h' };
    const mockSetCourseAccessMap = vi.fn((updater) => {
      if (typeof updater === 'function') {
        accessMap = updater(accessMap);
      } else {
        accessMap = updater;
      }
    });

    const { rerender } = render(
      <EditUserRoleModal
        isOpen={true}
        onClose={vi.fn()}
        editingUser={{ id: 5, name: 'Lead Teste', email: 'lead@teste.com' }}
        selectedRole="aluno"
        setSelectedRole={vi.fn()}
        courses={mockCourses}
        selectedCourseIds={[20]}
        setSelectedCourseIds={vi.fn()}
        courseAccessMap={accessMap}
        setCourseAccessMap={mockSetCourseAccessMap}
        onSave={vi.fn()}
      />
    );

    const durationSelect = screen.getByTestId('edit-course-duration-20');
    expect(durationSelect).toHaveValue('custom');

    const daysInput = screen.getByTestId('edit-custom-days-input-20');
    const hoursInput = screen.getByTestId('edit-custom-hours-input-20');
    expect(daysInput).toHaveValue(2);
    expect(hoursInput).toHaveValue(6);

    // Altera dias para 3
    fireEvent.change(daysInput, { target: { value: '3' } });
    expect(mockSetCourseAccessMap).toHaveBeenCalled();

    // Altera horas para 12
    fireEvent.change(hoursInput, { target: { value: '12' } });
    expect(mockSetCourseAccessMap).toHaveBeenCalled();
  });

  it('valida utilitários parseCustomDuration e formatCustomDuration', () => {
    expect(parseCustomDuration('custom:5d_10h')).toEqual({ days: 5, hours: 10 });
    expect(parseCustomDuration('custom:0d_3h')).toEqual({ days: 0, hours: 3 });
    expect(parseCustomDuration('lifetime')).toEqual({ days: 0, hours: 0 });
    expect(parseCustomDuration(null)).toEqual({ days: 0, hours: 0 });

    expect(formatCustomDuration(4, 8)).toBe('custom:4d_8h');
    expect(formatCustomDuration('0', '5')).toBe('custom:0d_5h');
  });

  it('permite selecionar o perfil Aluno Interno no modal de alteração de perfil e exibe seleção de cursos', () => {
    const mockSetSelectedRole = vi.fn();
    render(
      <EditUserRoleModal
        isOpen={true}
        onClose={vi.fn()}
        editingUser={{ id: 8, name: 'Jordão', email: 'jords@teste.com' }}
        selectedRole="aluno_interno"
        setSelectedRole={mockSetSelectedRole}
        courses={[{ id: 1, title: 'Curso Teste' }]}
        selectedCourseIds={[]}
        setSelectedCourseIds={vi.fn()}
        courseAccessMap={{}}
        setCourseAccessMap={vi.fn()}
        onSave={vi.fn()}
      />
    );

    const roleSelect = screen.getByTestId('edit-role-select');
    expect(roleSelect).toHaveValue('aluno_interno');
    expect(screen.getByTestId('edit-user-courses-section')).toBeInTheDocument();

    fireEvent.change(roleSelect, { target: { value: 'admin' } });
    expect(mockSetSelectedRole).toHaveBeenCalledWith('admin');
  });

  it('permite editar nome, e-mail e WhatsApp no EditUserRoleModal com autoComplete off', () => {
    let formState = { name: 'Hokage', email: 'hokage@teste.com', phone: '+55 (85) 8814-6141' };
    const mockSetEditForm = vi.fn((updater) => {
      formState = typeof updater === 'function' ? updater(formState) : updater;
    });
    const mockOnSave = vi.fn((e) => e.preventDefault());

    render(
      <EditUserRoleModal
        isOpen={true}
        onClose={vi.fn()}
        editingUser={{ id: 10, name: 'Hokage', email: 'hokage@teste.com', phone: '+55 (85) 8814-6141' }}
        selectedRole="aluno"
        setSelectedRole={vi.fn()}
        editForm={formState}
        setEditForm={mockSetEditForm}
        savingEdit={false}
        courses={[]}
        selectedCourseIds={[]}
        setSelectedCourseIds={vi.fn()}
        courseAccessMap={{}}
        setCourseAccessMap={vi.fn()}
        onSave={mockOnSave}
      />
    );

    const nameInput = screen.getByTestId('edit-user-name-input');
    const emailInput = screen.getByTestId('edit-user-email-input');
    const phoneInput = screen.getByTestId('edit-user-phone-input');

    expect(nameInput).toHaveValue('Hokage');
    expect(emailInput).toHaveValue('hokage@teste.com');
    expect(phoneInput).toHaveValue('+55 (85) 8814-6141');
    expect(nameInput).toHaveAttribute('autocomplete', 'off');
    expect(emailInput).toHaveAttribute('autocomplete', 'off');
    expect(phoneInput).toHaveAttribute('autocomplete', 'off');

    fireEvent.change(nameInput, { target: { value: 'Hokage Corrigido' } });
    fireEvent.change(emailInput, { target: { value: 'novo@teste.com' } });
    fireEvent.change(phoneInput, { target: { value: '+55 (11) 99999-8888' } });

    expect(mockSetEditForm).toHaveBeenCalledTimes(3);
    expect(formState).toEqual({
      name: 'Hokage Corrigido',
      email: 'novo@teste.com',
      phone: '+55 (11) 99999-8888',
    });

    fireEvent.click(screen.getByTestId('save-role-btn'));
    expect(mockOnSave).toHaveBeenCalledTimes(1);
  });

  it('desabilita o botão salvar e exibe Salvando enquanto savingEdit é true', () => {
    render(
      <EditUserRoleModal
        isOpen={true}
        onClose={vi.fn()}
        editingUser={{ id: 10, name: 'Hokage', email: 'hokage@teste.com' }}
        selectedRole="aluno"
        setSelectedRole={vi.fn()}
        editForm={{ name: 'Hokage', email: 'hokage@teste.com', phone: '' }}
        setEditForm={vi.fn()}
        savingEdit={true}
        courses={[]}
        selectedCourseIds={[]}
        setSelectedCourseIds={vi.fn()}
        courseAccessMap={{}}
        setCourseAccessMap={vi.fn()}
        onSave={vi.fn()}
      />
    );

    const saveBtn = screen.getByTestId('save-role-btn');
    expect(saveBtn).toBeDisabled();
    expect(saveBtn).toHaveTextContent('Salvando...');
  });

  it('mantém o CreateInviteModal limitado a 90vh com corpo rolável, botões fixos e fechamento por ESC', () => {
    const mockOnClose = vi.fn();
    render(
      <CreateInviteModal
        isOpen={true}
        onClose={mockOnClose}
        onSubmit={vi.fn((e) => e.preventDefault())}
        error=""
        inviteRole="aluno"
        setInviteRole={vi.fn()}
        expireHours="24"
        setExpireHours={vi.fn()}
        courses={[
          { id: 1, title: 'Curso 1' },
          { id: 2, title: 'Curso 2' },
        ]}
        selectedCourseIds={[]}
        setSelectedCourseIds={vi.fn()}
        courseAccessMap={{}}
        setCourseAccessMap={vi.fn()}
        generatedInvite={null}
        copied={false}
        onCopy={vi.fn()}
        onFinish={vi.fn()}
        onRedirect={vi.fn()}
      />
    );

    const modalContent = screen.getByTestId('create-invite-modal-content');
    const modalBody = screen.getByTestId('create-invite-modal-body');
    const modalActions = screen.getByTestId('create-invite-modal-actions');

    expect(modalContent).toHaveStyle({ maxHeight: '90vh', display: 'flex', flexDirection: 'column', overflow: 'hidden' });
    expect(modalBody).toHaveStyle({ overflowY: 'auto' });
    expect(modalActions).toHaveStyle({ flexShrink: '0' });

    fireEvent.keyDown(window, { key: 'Escape' });
    expect(mockOnClose).toHaveBeenCalledTimes(1);
  });
});
