import { render, screen, fireEvent, act } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import LessonVideoManager from './LessonVideoManager';

let mockUploadQueue = null;

vi.mock('../../context/UploadQueueContext', () => ({
  useUploadQueue: () => mockUploadQueue
}));

describe('LessonVideoManager Component', () => {
  it('renders default Portuguese tab and allows switching video type', () => {
    const onChange = vi.fn();
    render(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', video_url: '', video_type: 'upload' }]}
        onChange={onChange}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    expect(screen.getByText('Vídeos da Aula por Idioma')).toBeInTheDocument();
    expect(screen.getByTestId('lang-tab-pt')).toBeInTheDocument();

    // Alternar para Link Externo
    fireEvent.click(screen.getByTestId('tab-url-video'));
    expect(onChange).toHaveBeenCalledWith(expect.arrayContaining([
      expect.objectContaining({ language: 'pt', video_type: 'url' })
    ]));
  });

  it('allows adding a new language and removing language tracks', () => {
    const onChange = vi.fn();
    render(
      <LessonVideoManager
        videos={[
          { language: 'pt', language_label: 'Português', video_url: 'https://b2.com/pt.mp4', video_type: 'upload' },
          { language: 'en', language_label: 'Inglês', video_url: 'https://b2.com/en.mp4', video_type: 'upload' }
        ]}
        onChange={onChange}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    // Remover Inglês - abre popup de confirmação
    fireEvent.click(screen.getByTestId('remove-lang-en'));
    expect(screen.getByTestId('file-delete-confirm-modal')).toBeInTheDocument();
    expect(screen.getByText(/Remover Idioma \(Inglês\)\?/i)).toBeInTheDocument();

    // Confirmar exclusão
    fireEvent.click(screen.getByTestId('confirm-file-delete-btn'));
    expect(onChange).toHaveBeenCalledWith([
      expect.objectContaining({ language: 'pt' })
    ]);
  });

  it('opens confirmation modal before removing uploaded video and proceeds only on confirm', () => {
    const onChange = vi.fn();
    render(
      <LessonVideoManager
        videos={[
          { language: 'pt', language_label: 'Português', video_url: 'https://b2.com/pt.mp4', video_type: 'upload' }
        ]}
        onChange={onChange}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    const removeVideoBtn = screen.getByTestId('remove-video-btn');
    fireEvent.click(removeVideoBtn);

    // Deve abrir o modal de confirmação
    expect(screen.getByTestId('file-delete-confirm-modal')).toBeInTheDocument();
    expect(screen.getByText('Remover Vídeo da Aula?')).toBeInTheDocument();

    // Confirmar exclusão
    fireEvent.click(screen.getByTestId('confirm-file-delete-btn'));
    expect(onChange).toHaveBeenCalledWith([
      expect.objectContaining({ language: 'pt', video_url: '' })
    ]);
  });

  it('renders inline background progress when an upload is in progress without blocking modal', () => {
    render(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', video_url: '', video_type: 'upload' }]}
        onChange={vi.fn()}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    // O modal bloqueante antigo não deve existir na tela
    expect(screen.queryByTestId('upload-progress-modal')).not.toBeInTheDocument();
  });

  it('displays 2 GB upload limit and defaults to Upload tab', () => {
    render(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', video_url: '', video_type: 'upload' }]}
        onChange={vi.fn()}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    expect(screen.getByText(/até 2 GB/i)).toBeInTheDocument();
    expect(screen.getByTestId('tab-upload-video')).toHaveClass('primary-btn');
    expect(screen.getByText('Escolher Vídeo do Computador')).toBeInTheDocument();
  });

  it('renders and updates title and description fields for the active language', () => {
    const onChange = vi.fn();
    render(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', title: 'Aula em PT', description: 'Desc em PT', video_url: '', video_type: 'upload' }]}
        onChange={onChange}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    const titleInput = screen.getByTestId('lesson-lang-title-input-pt');
    expect(titleInput).toBeInTheDocument();
    expect(titleInput).toHaveValue('Aula em PT');

    const descInput = screen.getByTestId('lesson-lang-desc-input-pt');
    expect(descInput).toBeInTheDocument();
    expect(descInput).toHaveValue('Desc em PT');

    fireEvent.change(titleInput, { target: { value: 'Aula Atualizada PT' } });
    expect(onChange).toHaveBeenCalledWith(expect.arrayContaining([
      expect.objectContaining({ language: 'pt', title: 'Aula Atualizada PT' })
    ]));
  });

  it('renders language_label input and allows changing the custom language name', () => {
    const onChange = vi.fn();
    const { rerender } = render(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', title: '', description: '', video_url: '', video_type: 'upload' }]}
        onChange={onChange}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    const labelInput = screen.getByTestId('lesson-lang-label-input-pt');
    expect(labelInput).toBeInTheDocument();
    expect(labelInput).toHaveValue('Português');

    fireEvent.change(labelInput, { target: { value: 'Português (Brasil)' } });
    expect(onChange).toHaveBeenCalledWith(expect.arrayContaining([
      expect.objectContaining({ language: 'pt', language_label: 'Português (Brasil)' })
    ]));

    // Rerenderiza com o nome atualizado para comprovar que a aba e os labels refletem o novo nome
    rerender(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português (Brasil)', title: '', description: '', video_url: '', video_type: 'upload' }]}
        onChange={onChange}
        onUploadVideo={vi.fn()}
        uploading={false}
        setUploading={vi.fn()}
      />
    );

    expect(screen.getByTestId('lang-tab-pt')).toHaveTextContent('Português (Brasil)');
    expect(screen.getByText('Nome da Aula em Português (Brasil)')).toBeInTheDocument();
  });

  it('handles video file upload and triggers onUploadVideo with progress callback', async () => {
    const onChange = vi.fn();
    const setUploading = vi.fn();
    const onUploadVideo = vi.fn().mockImplementation(async (file, onProgress) => {
      onProgress(50);
      return 'https://s3.backblazeb2.com/video.mp4';
    });

    render(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', video_url: '', video_type: 'upload' }]}
        onChange={onChange}
        onUploadVideo={onUploadVideo}
        uploading={false}
        setUploading={setUploading}
      />
    );

    const file = new File(['dummy video content'], 'aula.mp4', { type: 'video/mp4' });
    const input = document.getElementById('lesson-video-file-input-pt');
    await act(async () => {
      fireEvent.change(input, { target: { files: [file] } });
    });

    expect(setUploading).toHaveBeenCalledWith(true);
    expect(onUploadVideo).toHaveBeenCalled();
  });

  it('only displays inline upload progress for matching lessonId and language', () => {
    mockUploadQueue = {
      uploads: [
        {
          id: 'up_123',
          lessonId: 'lesson_10',
          language: 'pt',
          status: 'uploading',
          progress: 45
        }
      ],
      startVideoUpload: vi.fn()
    };

    // Renderiza em outra aula (lesson_20)
    const { rerender } = render(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', video_url: '', video_type: 'upload' }]}
        onChange={vi.fn()}
        lessonId="lesson_20"
      />
    );

    // Na aula 20, NÃO deve exibir o upload da aula 10!
    expect(screen.queryByTestId('inline-upload-progress')).not.toBeInTheDocument();

    // Rerenderiza na aula 10
    rerender(
      <LessonVideoManager
        videos={[{ language: 'pt', language_label: 'Português', video_url: '', video_type: 'upload' }]}
        onChange={vi.fn()}
        lessonId="lesson_10"
      />
    );

    // Na aula 10, DEVE exibir o progresso
    expect(screen.getByTestId('inline-upload-progress')).toBeInTheDocument();
    expect(screen.getByText(/45%/i)).toBeInTheDocument();
  });

  it('renders video player element instead of raw URL text when video_url is present', () => {
    render(
      <LessonVideoManager
        videos={[
          { language: 'pt', language_label: 'Português', video_url: 'https://b2.com/pt.mp4', video_type: 'upload' }
        ]}
        onChange={vi.fn()}
      />
    );

    // O player de vídeo deve estar presente renderizando a mídia
    const videoPlayer = screen.getByTestId('lesson-video-preview-player');
    expect(videoPlayer).toBeInTheDocument();
    expect(videoPlayer).toHaveAttribute('src', 'https://b2.com/pt.mp4');

    // O texto "Vídeo salvo:" com link cru NÃO deve ser exibido
    expect(screen.queryByText(/Vídeo salvo:/i)).not.toBeInTheDocument();
  });

  it('renders expanded description field with ExpandableTextarea and Tela Cheia button', () => {
    render(
      <LessonVideoManager
        videos={[
          { language: 'pt', language_label: 'Português', description: 'Descrição detalhada da aula', video_url: '' }
        ]}
        onChange={vi.fn()}
      />
    );

    const descInput = screen.getByTestId('lesson-lang-desc-input-pt');
    expect(descInput).toBeInTheDocument();
    expect(descInput).toHaveValue('Descrição detalhada da aula');
    expect(descInput).toHaveAttribute('rows', '6');

    // Botão de tela cheia deve existir
    expect(screen.getByTestId('fullscreen-desc-btn-pt')).toBeInTheDocument();
  });

  it('allows adding and managing multiple lesson parts with custom duration', () => {
    const onChange = vi.fn();
    render(
      <LessonVideoManager
        videos={[
          { language: 'pt', language_label: 'Parte 1', duration: '15:00', video_url: 'https://b2.com/p1.mp4', video_type: 'upload' }
        ]}
        onChange={onChange}
      />
    );

    // Deve exibir botão de Adicionar Parte
    const addPartBtn = screen.getByTestId('add-part-btn');
    expect(addPartBtn).toBeInTheDocument();
    fireEvent.click(addPartBtn);

    expect(onChange).toHaveBeenCalledWith(expect.arrayContaining([
      expect.objectContaining({ language: 'pt', video_url: 'https://b2.com/p1.mp4' }),
      expect.objectContaining({ language: 'pt', language_label: 'Português', title: 'Parte 2', order_index: 1 })
    ]));

    // Campo de duração da parte
    const durInput = screen.getByTestId('lesson-video-duration-input');
    expect(durInput).toHaveValue('15:00');
    fireEvent.change(durInput, { target: { value: '18:40' } });
    expect(onChange).toHaveBeenCalledWith(expect.arrayContaining([
      expect.objectContaining({ duration: '18:40' })
    ]));
  });

  it('preserva duration e video_url quando detecção de duração e onSuccessUrl ocorrem em paralelo sem stale closure', async () => {
    const lessonUtils = await import('./lessonUtils');
    const spyDur = vi.spyOn(lessonUtils, 'getVideoFileDuration').mockResolvedValue(2100); // 35:00

    let latestState = [
      { language: 'pt', language_label: 'Português', title: 'Parte 1', duration: '40:00', video_url: 'https://b2.com/p1.mp4', video_type: 'upload', order_index: 0 },
      { language: 'pt', language_label: 'Português', title: 'Parte 2', duration: '', video_url: '', video_type: 'upload', order_index: 1 },
    ];
    const onChange = vi.fn((next) => { latestState = next; });
    mockUploadQueue = {
      uploads: [],
      startVideoUpload: vi.fn(({ onSuccessUrl }) => {
        setTimeout(() => onSuccessUrl('https://b2.com/p2.mp4'), 5);
      }),
    };

    try {
      render(
        <LessonVideoManager
          videos={latestState}
          onChange={onChange}
        />
      );

      // Seleciona a aba da Parte 2
      fireEvent.click(screen.getByText('Parte 2'));

      const fileInput = document.querySelector('input[type="file"]');
      const file = new File(['video'], 'live_parte2.mp4', { type: 'video/mp4' });
      fireEvent.change(fileInput, { target: { files: [file] } });

      await new Promise((r) => setTimeout(r, 30));

      expect(latestState[1].duration).toBe('35:00');
      expect(latestState[1].video_url).toBe('https://b2.com/p2.mp4');
    } finally {
      mockUploadQueue = null;
      spyDur.mockRestore();
    }
  });
});

