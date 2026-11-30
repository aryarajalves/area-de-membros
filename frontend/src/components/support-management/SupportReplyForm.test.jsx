import React, { useState } from 'react';
import { render, screen, fireEvent, waitFor } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import SupportReplyForm from './SupportReplyForm';

describe('SupportReplyForm & SupportMediaCaptionModal', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    window.URL.createObjectURL = vi.fn(() => 'blob:mock-media-url');
    window.URL.revokeObjectURL = vi.fn();
  });

  it('maximiza e recolhe o campo de resposta diretamente no formulário', () => {
    render(
      <SupportReplyForm
        replyContent=""
        setReplyContent={vi.fn()}
        replyImageUrl=""
        setReplyImageUrl={vi.fn()}
        uploadingImage={false}
        sendingReply={false}
        onImageUpload={vi.fn()}
        onSubmit={vi.fn()}
      />
    );

    const textarea = screen.getByTestId('reply-content-input');
    expect(textarea).toHaveAttribute('rows', '3');

    const toggleBtn = screen.getByTestId('toggle-maximize-reply-btn');
    expect(toggleBtn).toHaveTextContent('Maximizar');

    fireEvent.click(toggleBtn);
    expect(textarea).toHaveAttribute('rows', '10');
    expect(toggleBtn).toHaveTextContent('Recolher');

    fireEvent.click(toggleBtn);
    expect(textarea).toHaveAttribute('rows', '3');
    expect(toggleBtn).toHaveTextContent('Maximizar');
  });

  it('aceita arrastar e soltar mídia, abre modal com legenda maximizável e envia para o suporte', async () => {
    const onImageUpload = vi.fn().mockResolvedValue('/api/v1/support/files/print_ajuda.png');
    const onSubmit = vi.fn().mockResolvedValue(true);

    function Wrapper() {
      const [content, setContent] = useState('');
      const [imgUrl, setImgUrl] = useState('');
      return (
        <SupportReplyForm
          replyContent={content}
          setReplyContent={setContent}
          replyImageUrl={imgUrl}
          setReplyImageUrl={setImgUrl}
          uploadingImage={false}
          sendingReply={false}
          onImageUpload={async (file) => {
            const url = await onImageUpload(file);
            setImgUrl(url);
            return url;
          }}
          onSubmit={onSubmit}
        />
      );
    }

    render(<Wrapper />);

    const dropzone = screen.getByTestId('support-reply-dropzone');
    fireEvent.dragOver(dropzone);
    expect(screen.getByTestId('support-drag-overlay')).toBeInTheDocument();

    const file = new File(['mock-image-bytes'], 'exemplo.png', { type: 'image/png' });
    fireEvent.drop(dropzone, { dataTransfer: { files: [file] } });

    await waitFor(() => {
      expect(onImageUpload).toHaveBeenCalledWith(file);
    });

    expect(screen.getByTestId('support-media-caption-modal')).toBeInTheDocument();
    expect(screen.getByTestId('support-media-caption-preview-image')).toBeInTheDocument();

    const captionInput = screen.getByTestId('support-media-caption-input');
    expect(captionInput).toHaveAttribute('rows', '3');

    // Maximiza a legenda para digitar explicação longa
    const maximizeBtn = screen.getByTestId('toggle-maximize-caption-btn');
    fireEvent.click(maximizeBtn);
    expect(captionInput).toHaveAttribute('rows', '10');
    expect(maximizeBtn).toHaveTextContent('Recolher');

    fireEvent.change(captionInput, {
      target: { value: 'Veja no print acima exatamente onde ativar a reprodução automática no perfil.' },
    });

    fireEvent.click(screen.getByTestId('send-support-media-caption-btn'));

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith(
        null,
        'Veja no print acima exatamente onde ativar a reprodução automática no perfil.',
        '/api/v1/support/files/print_ajuda.png'
      );
    });
  });

  it('permite aplicar legenda de vídeo explicativo ao rascunho antes de enviar', async () => {
    const onImageUpload = vi.fn().mockResolvedValue('/api/v1/support/files/tutorial.mp4');

    function Wrapper() {
      const [content, setContent] = useState('');
      const [imgUrl, setImgUrl] = useState('');
      return (
        <SupportReplyForm
          replyContent={content}
          setReplyContent={setContent}
          replyImageUrl={imgUrl}
          setReplyImageUrl={setImgUrl}
          uploadingImage={false}
          sendingReply={false}
          onImageUpload={async (file) => {
            const url = await onImageUpload(file);
            setImgUrl(url);
            return url;
          }}
          onSubmit={vi.fn()}
        />
      );
    }

    render(<Wrapper />);

    const videoFile = new File(['mock-video'], 'explicacao.mp4', { type: 'video/mp4' });
    fireEvent.drop(screen.getByTestId('support-reply-dropzone'), {
      dataTransfer: { files: [videoFile] },
    });

    await waitFor(() => {
      expect(screen.getByTestId('support-media-caption-preview-video')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByTestId('support-media-caption-input'), {
      target: { value: 'Assista esse vídeo curto explicando o passo a passo.' },
    });
    fireEvent.click(screen.getByTestId('apply-caption-draft-btn'));

    expect(screen.queryByTestId('support-media-caption-modal')).not.toBeInTheDocument();
    expect(screen.getByTestId('reply-content-input')).toHaveValue(
      'Assista esse vídeo curto explicando o passo a passo.'
    );
    expect(screen.getByTestId('open-caption-modal-from-preview-btn')).toBeInTheDocument();
  });

  it('não abre nem mantém modal aberto quando vídeo excede 50 MB ou upload retorna null', async () => {
    const onImageUpload = vi.fn().mockResolvedValue(null);
    const onSubmit = vi.fn();

    render(
      <SupportReplyForm
        replyContent=""
        setReplyContent={vi.fn()}
        replyImageUrl=""
        setReplyImageUrl={vi.fn()}
        uploadingImage={false}
        sendingReply={false}
        onImageUpload={onImageUpload}
        onSubmit={onSubmit}
      />
    );

    const dropzone = screen.getByTestId('support-reply-dropzone');

    // Arquivo acima de 50 MB não deve abrir o modal
    const oversizedVideo = new File(['x'], 'gigante.mp4', { type: 'video/mp4' });
    Object.defineProperty(oversizedVideo, 'size', { value: 60 * 1024 * 1024 });
    fireEvent.drop(dropzone, { dataTransfer: { files: [oversizedVideo] } });

    await waitFor(() => {
      expect(onImageUpload).toHaveBeenCalledWith(oversizedVideo);
    });
    expect(screen.queryByTestId('support-media-caption-modal')).not.toBeInTheDocument();

    // Mesmo se tamanho for válido, se upload retornar null no servidor, o modal fecha automaticamente
    const validVideo = new File(['ok'], 'curto.mp4', { type: 'video/mp4' });
    Object.defineProperty(validVideo, 'size', { value: 1024 * 1024 });
    fireEvent.drop(dropzone, { dataTransfer: { files: [validVideo] } });

    await waitFor(() => {
      expect(onImageUpload).toHaveBeenCalledTimes(2);
    });
    await waitFor(() => {
      expect(screen.queryByTestId('support-media-caption-modal')).not.toBeInTheDocument();
    });
    expect(onSubmit).not.toHaveBeenCalled();
  });

  it('permite clicar em Enviar para o Suporte imediatamente enquanto o pré-upload ainda está em andamento', async () => {
    let resolveUpload;
    const uploadPromise = new Promise((resolve) => {
      resolveUpload = resolve;
    });
    const onSubmit = vi.fn().mockResolvedValue(true);

    function Wrapper() {
      const [content, setContent] = useState('');
      const [imgUrl, setImgUrl] = useState('');
      return (
        <SupportReplyForm
          replyContent={content}
          setReplyContent={setContent}
          replyImageUrl={imgUrl}
          setReplyImageUrl={setImgUrl}
          uploadingImage={true}
          sendingReply={false}
          onImageUpload={async () => {
            const url = await uploadPromise;
            setImgUrl(url);
            return url;
          }}
          onSubmit={onSubmit}
        />
      );
    }

    render(<Wrapper />);

    const file = new File(['img'], 'print_lento.png', { type: 'image/png' });
    fireEvent.drop(screen.getByTestId('support-reply-dropzone'), {
      dataTransfer: { files: [file] },
    });

    const sendBtn = screen.getByTestId('send-support-media-caption-btn');
    expect(sendBtn).not.toBeDisabled();
    expect(sendBtn).toHaveTextContent('Enviar para o Suporte');

    fireEvent.change(screen.getByTestId('support-media-caption-input'), {
      target: { value: 'teto' },
    });
    fireEvent.click(sendBtn);

    // Conclui o pré-upload após o clique e verifica envio automático
    resolveUpload('/api/v1/support/files/print_lento.webp');

    await waitFor(() => {
      expect(onSubmit).toHaveBeenCalledWith(null, 'teto', '/api/v1/support/files/print_lento.webp');
    });
  });
});
