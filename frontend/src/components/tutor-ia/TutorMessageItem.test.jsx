import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import TutorMessageItem from './TutorMessageItem';

describe('TutorMessageItem Component', () => {
  it('renders user message correctly', () => {
    const userMsg = {
      id: 1,
      role: 'user',
      content: 'Qual o significado de Saturno na Casa 2?'
    };

    render(<TutorMessageItem message={userMsg} />);
    expect(screen.getByText('Qual o significado de Saturno na Casa 2?')).toBeInTheDocument();
    expect(screen.getByTestId('tutor-message-1')).toBeInTheDocument();
  });

  it('renders assistant message with custom tutorName and clickable timestamp button', () => {
    const onSeekTime = vi.fn();
    const assistantMsg = {
      id: 2,
      role: 'assistant',
      content: 'O professor fala sobre isso aos 02:15 do vídeo de forma aprofundada.'
    };

    render(
      <TutorMessageItem
        message={assistantMsg}
        tutorName="Sofia - Tutora IA"
        onSeekTime={onSeekTime}
      />
    );
    expect(screen.getByText('Sofia - Tutora IA')).toBeInTheDocument();
    expect(screen.getByText('02:15')).toBeInTheDocument();

    const seekBtn = screen.getByTestId('btn-seek-timestamp-02:15');
    fireEvent.click(seekBtn);

    // Deve abrir o popup de confirmação antes de pular no vídeo
    expect(screen.getByTestId('confirm-timestamp-seek-modal')).toBeInTheDocument();
    expect(onSeekTime).not.toHaveBeenCalled();

    // Clicar fora (no backdrop) NÃO deve fechar o popup
    fireEvent.click(screen.getByTestId('confirm-timestamp-seek-overlay'));
    expect(screen.getByTestId('confirm-timestamp-seek-modal')).toBeInTheDocument();

    // Confirmar dispara o seek (02:15 = 135s) com pause: true
    const seekEventSpy = vi.fn();
    window.addEventListener('video-seek-to', seekEventSpy);
    fireEvent.click(screen.getByTestId('btn-confirm-timestamp-seek'));
    expect(onSeekTime).toHaveBeenCalledWith(135);
    expect(seekEventSpy).toHaveBeenCalled();
    expect(seekEventSpy.mock.calls[0][0].detail).toEqual({ seconds: 135, pause: true });
    window.removeEventListener('video-seek-to', seekEventSpy);
  });

  it('redireciona para a aula com pending_video_seek_seconds quando player não está na tela', () => {
    const openLessonSpy = vi.fn();
    window.addEventListener('open_course_lesson', openLessonSpy);

    const assistantMsg = {
      id: 22,
      role: 'assistant',
      course_id: 7,
      lesson_id: 42,
      content: 'Veja aos 01:10 da aula.'
    };

    render(<TutorMessageItem message={assistantMsg} tutorName="Tutor IA" />);
    fireEvent.click(screen.getByTestId('btn-seek-timestamp-01:10'));
    expect(screen.getByTestId('confirm-timestamp-seek-message')).toHaveTextContent('redirecionado');

    fireEvent.click(screen.getByTestId('btn-confirm-timestamp-seek'));
    expect(openLessonSpy).toHaveBeenCalled();
    expect(openLessonSpy.mock.calls[0][0].detail).toEqual({ courseId: 7, lessonId: 42 });
    expect(sessionStorage.getItem('pending_video_seek_seconds')).toBe('70');

    sessionStorage.removeItem('pending_video_seek_seconds');
    window.removeEventListener('open_course_lesson', openLessonSpy);
  });

  it('renders related lessons recommendations and triggers selection', () => {
    const onSelectRelatedLesson = vi.fn();
    const assistantMsg = {
      id: 3,
      role: 'assistant',
      content: 'Veja também em outras aulas.',
      related_lessons: [
        {
          lesson_id: 10,
          lesson_title: 'Fundamentos dos Signos',
          course_title: 'Bússola Astrológica',
          module_id: 2
        }
      ]
    };

    render(
      <TutorMessageItem
        message={assistantMsg}
        onSelectRelatedLesson={onSelectRelatedLesson}
      />
    );

    expect(screen.getByTestId('tutor-related-lessons-box')).toBeInTheDocument();
    const lessonBtn = screen.getByText(/Fundamentos dos Signos/i);
    fireEvent.click(lessonBtn);

    expect(onSelectRelatedLesson).toHaveBeenCalledWith(
      expect.objectContaining({ lesson_id: 10 })
    );
  });

  it('renders like and dislike feedback buttons and triggers respective callbacks', () => {
    const handleFeedback = vi.fn();
    const handleDislikeFeedback = vi.fn();
    const assistantMsg = {
      id: 99,
      role: 'assistant',
      content: 'Resposta para avaliar.',
      feedback_rating: 'dislike',
      feedback_text: 'O minuto citado estava incorreto.'
    };

    render(
      <TutorMessageItem
        message={assistantMsg}
        onFeedback={handleFeedback}
        onRequestDislikeFeedback={handleDislikeFeedback}
      />
    );

    expect(screen.getByTestId('tutor-feedback-text-indicator')).toBeInTheDocument();
    expect(screen.getByText(/O minuto citado estava incorreto/i)).toBeInTheDocument();

    const likeBtn = screen.getByTestId('btn-feedback-like');
    fireEvent.click(likeBtn);
    expect(handleFeedback).toHaveBeenCalledWith({ messageId: 99, rating: 'like' });

    const dislikeBtn = screen.getByTestId('btn-feedback-dislike');
    fireEvent.click(dislikeBtn);
    expect(handleFeedback).toHaveBeenCalledWith({ messageId: 99, rating: null });

    const unratedMsg = { id: 100, role: 'assistant', content: 'Sem avaliação ainda.' };
    render(
      <TutorMessageItem
        message={unratedMsg}
        onFeedback={handleFeedback}
        onRequestDislikeFeedback={handleDislikeFeedback}
      />
    );
    const dislikeBtns = screen.getAllByTestId('btn-feedback-dislike');
    fireEvent.click(dislikeBtns[dislikeBtns.length - 1]);
    expect(handleDislikeFeedback).toHaveBeenCalledWith(unratedMsg);
  });

  it('renders save to notes button and triggers callback with message data', () => {
    const handleSaveNote = vi.fn();
    const assistantMsg = {
      id: 101,
      role: 'assistant',
      content: 'Explicação detalhada sobre a rotação planetária.'
    };

    render(
      <TutorMessageItem
        message={assistantMsg}
        onSaveToNotes={handleSaveNote}
      />
    );

    const saveNoteBtn = screen.getByTestId('btn-save-note-from-message');
    expect(saveNoteBtn).toBeInTheDocument();
    expect(screen.getByText('Salvar Anotação')).toBeInTheDocument();

    fireEvent.click(saveNoteBtn);
    expect(handleSaveNote).toHaveBeenCalledWith(assistantMsg);
  });
});
