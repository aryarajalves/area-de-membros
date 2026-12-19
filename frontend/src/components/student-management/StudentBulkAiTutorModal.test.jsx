import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import { ToastProvider } from '../../context/ToastContext';
import StudentBulkSelectionBar from './StudentBulkSelectionBar';
import StudentBulkAiTutorModal from './StudentBulkAiTutorModal';

const renderWithToast = (ui) => render(<ToastProvider>{ui}</ToastProvider>);

describe('StudentBulkSelectionBar', () => {
  it('permite selecionar página, selecionar todos e abrir edição em lote', () => {
    const onToggleSelectPage = vi.fn();
    const onToggleApplyAllDatabase = vi.fn();
    const onClearSelection = vi.fn();
    const onOpenBulkEdit = vi.fn();

    render(
      <StudentBulkSelectionBar
        pageCount={20}
        selectedCount={3}
        totalStudents={45}
        allPageSelected={false}
        applyToAllDatabase={false}
        onToggleSelectPage={onToggleSelectPage}
        onToggleApplyAllDatabase={onToggleApplyAllDatabase}
        onClearSelection={onClearSelection}
        onOpenBulkEdit={onOpenBulkEdit}
      />
    );

    expect(screen.getByTestId('bulk-selected-count')).toHaveTextContent('3 alunos selecionados');
    fireEvent.click(screen.getByTestId('bulk-select-page-btn'));
    expect(onToggleSelectPage).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('bulk-select-all-students-btn'));
    expect(onToggleApplyAllDatabase).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('open-bulk-ai-tutor-btn'));
    expect(onOpenBulkEdit).toHaveBeenCalledTimes(1);

    fireEvent.click(screen.getByTestId('bulk-clear-selection-btn'));
    expect(onClearSelection).toHaveBeenCalledTimes(1);
  });
});

describe('StudentBulkAiTutorModal', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('mantém botão desabilitado quando ambas opções estão em Não alterar e envia cota customizada', async () => {
    const fetchSpy = vi.spyOn(window, 'fetch').mockResolvedValue({
      ok: true,
      json: async () => ({ status: 'success', updated_count: 2 }),
    });
    const onUpdated = vi.fn();
    const onClose = vi.fn();

    renderWithToast(
      <StudentBulkAiTutorModal
        isOpen={true}
        onClose={onClose}
        selectedIds={[10, 20]}
        applyToAllStudents={false}
        totalStudents={20}
        onUpdated={onUpdated}
      />
    );

    const saveBtn = screen.getByTestId('save-bulk-ai-tutor-btn');
    expect(saveBtn).toBeDisabled();

    fireEvent.click(screen.getByTestId('bulk-limit-custom'));
    const limitInput = screen.getByTestId('bulk-custom-limit-input');
    fireEvent.change(limitInput, { target: { value: '25' } });
    expect(saveBtn).not.toBeDisabled();

    fireEvent.click(saveBtn);

    await waitFor(() => {
      expect(fetchSpy).toHaveBeenCalledWith(
        '/api/v1/tutor-ia/students/bulk',
        expect.objectContaining({
          method: 'PUT',
          body: JSON.stringify({
            student_ids: [10, 20],
            apply_to_all_students: false,
            ai_tutor_active: null,
            limit_mode: 'custom',
            custom_monthly_limit: 25,
          }),
        })
      );
      expect(onUpdated).toHaveBeenCalledTimes(1);
      expect(onClose).toHaveBeenCalledTimes(1);
    });
  });
});
