import React from 'react';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import TutorInputBar from './TutorInputBar';

describe('TutorInputBar Component', () => {
  it('renders input bar and shows quota count', () => {
    render(
      <TutorInputBar
        onSendMessage={vi.fn()}
        canAsk={true}
        remainingQuestions={2}
        totalLimit={3}
      />
    );

    expect(screen.getByText(/2 de 3 perguntas gratuitas restantes/)).toBeInTheDocument();
    expect(screen.getByTestId('input-tutor-message')).not.toBeDisabled();
  });

  it('allows typing and triggers onSendMessage when clicking send button', () => {
    const onSendMessage = vi.fn();
    render(
      <TutorInputBar
        onSendMessage={onSendMessage}
        canAsk={true}
        remainingQuestions={2}
        totalLimit={3}
      />
    );

    const input = screen.getByTestId('input-tutor-message');
    fireEvent.change(input, { target: { value: 'Minha dúvida sobre a aula' } });

    const sendBtn = screen.getByTestId('btn-send-tutor-message');
    fireEvent.click(sendBtn);

    expect(onSendMessage).toHaveBeenCalledWith('Minha dúvida sobre a aula', null);
  });

  it('triggers onSendMessage on Ctrl+Enter', () => {
    const onSendMessage = vi.fn();
    render(
      <TutorInputBar
        onSendMessage={onSendMessage}
        canAsk={true}
        remainingQuestions={2}
        totalLimit={3}
      />
    );

    const input = screen.getByTestId('input-tutor-message');
    fireEvent.change(input, { target: { value: 'Dúvida via atalho' } });
    fireEvent.keyDown(input, { key: 'Enter', ctrlKey: true });

    expect(onSendMessage).toHaveBeenCalledWith('Dúvida via atalho', null);
  });

  it('disables input when canAsk is false', () => {
    render(
      <TutorInputBar
        onSendMessage={vi.fn()}
        canAsk={false}
        remainingQuestions={0}
        totalLimit={3}
      />
    );

    expect(screen.getByTestId('input-tutor-message')).toBeDisabled();
    expect(screen.getByTestId('btn-send-tutor-message')).toBeDisabled();
  });

  it('permite anexar imagem, exibir preview, remover e enviar apenas imagem sem texto', () => {
    const onSendMessage = vi.fn();
    global.URL.createObjectURL = vi.fn(() => 'blob:mock-preview');
    global.URL.revokeObjectURL = vi.fn();

    render(
      <TutorInputBar
        onSendMessage={onSendMessage}
        canAsk={true}
        remainingQuestions={2}
        totalLimit={3}
      />
    );

    const fileInput = screen.getByTestId('input-tutor-image-file');
    const pngFile = new File(['png-bytes'], 'print.png', { type: 'image/png' });
    fireEvent.change(fileInput, { target: { files: [pngFile] } });

    expect(screen.getByTestId('tutor-image-preview')).toBeInTheDocument();
    expect(screen.getByTestId('btn-send-tutor-message')).not.toBeDisabled();

    // Remover imagem desabilita novamente quando sem texto
    fireEvent.click(screen.getByTestId('btn-remove-tutor-image'));
    expect(screen.queryByTestId('tutor-image-preview')).not.toBeInTheDocument();
    expect(screen.getByTestId('btn-send-tutor-message')).toBeDisabled();

    // Reanexa e envia só a imagem
    fireEvent.change(fileInput, { target: { files: [pngFile] } });
    fireEvent.click(screen.getByTestId('btn-send-tutor-message'));
    expect(onSendMessage).toHaveBeenCalledWith('', pngFile);
  });

  it('rejeita arquivo não-imagem (ex: PDF) exibindo mensagem de erro', () => {
    render(
      <TutorInputBar
        onSendMessage={vi.fn()}
        canAsk={true}
        remainingQuestions={2}
        totalLimit={3}
      />
    );

    const fileInput = screen.getByTestId('input-tutor-image-file');
    const pdfFile = new File(['%PDF'], 'doc.pdf', { type: 'application/pdf' });
    fireEvent.change(fileInput, { target: { files: [pdfFile] } });

    expect(screen.getByTestId('tutor-image-error')).toHaveTextContent('Envie apenas imagens');
    expect(screen.queryByTestId('tutor-image-preview')).not.toBeInTheDocument();
  });
});
