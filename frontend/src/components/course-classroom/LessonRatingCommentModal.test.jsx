import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import LessonRatingCommentModal from './LessonRatingCommentModal';

describe('LessonRatingCommentModal', () => {
  it('não renderiza quando fechado', () => {
    render(
      <LessonRatingCommentModal
        isOpen={false}
        onClose={vi.fn()}
        rating={5}
        onSaveComment={vi.fn()}
      />
    );
    expect(screen.queryByTestId('lesson-rating-comment-modal')).not.toBeInTheDocument();
  });

  it('envia comentário opcional ao clicar em Salvar Comentário e fecha com ESC ou Pular', () => {
    const onClose = vi.fn();
    const onSaveComment = vi.fn();
    render(
      <LessonRatingCommentModal
        isOpen={true}
        onClose={onClose}
        rating={5}
        initialComment=""
        onSaveComment={onSaveComment}
      />
    );

    const textarea = screen.getByTestId('rating-comment-textarea');
    fireEvent.change(textarea, { target: { value: 'Aula excelente!' } });
    fireEvent.click(screen.getByTestId('save-rating-comment-btn'));
    expect(onSaveComment).toHaveBeenCalledWith('Aula excelente!', 5);

    // Não fecha ao clicar no backdrop
    fireEvent.click(screen.getByTestId('lesson-rating-comment-modal'));
    expect(onClose).not.toHaveBeenCalled();

    // Fecha no ESC
    fireEvent.keyDown(window, { key: 'Escape' });
    expect(onClose).toHaveBeenCalledTimes(1);

    // Fecha no botão Pular
    fireEvent.click(screen.getByTestId('skip-rating-comment-btn'));
    expect(onClose).toHaveBeenCalledTimes(2);
  });
});
