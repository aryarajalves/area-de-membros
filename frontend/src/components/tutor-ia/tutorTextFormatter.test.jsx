import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi } from 'vitest';
import { renderFormattedTutorText } from './tutorTextFormatter';
import TutorMessageItem from './TutorMessageItem';

describe('tutorTextFormatter & TutorMessageItem feedback toggle', () => {
  it('renderiza **negrito**, *negrito estilo WhatsApp*, ### título, links e minutagem sem asteriscos', () => {
    const onTs = vi.fn();
    const content = [
      '### Interpretação:',
      '- **Astrologia Avançada**: veja aos 02:35 do vídeo.',
      'Também temos *palavra destacada* e [Acessar página](https://exemplo.com/curso).',
    ].join('\n');

    render(<div>{renderFormattedTutorText(content, onTs)}</div>);

    const strongEls = document.querySelectorAll('strong');
    const texts = Array.from(strongEls).map((el) => el.textContent);
    expect(texts).toContain('Interpretação:');
    expect(texts).toContain('Astrologia Avançada');
    expect(texts).toContain('palavra destacada');
    expect(document.body.textContent).not.toContain('**');
    expect(document.body.textContent).not.toContain('###');

    const link = screen.getByRole('link', { name: 'Acessar página' });
    expect(link).toHaveAttribute('href', 'https://exemplo.com/curso');

    fireEvent.click(screen.getByTestId('btn-seek-timestamp-02:35'));
    expect(onTs).toHaveBeenCalledWith('02:35');
  });

  it('desmarca Útil e Não útil ao clicar novamente quando já selecionados', () => {
    const onFeedback = vi.fn();
    const onRequestDislikeFeedback = vi.fn();

    const { rerender } = render(
      <TutorMessageItem
        message={{ id: 10, role: 'assistant', content: 'Olá', feedback_rating: 'like' }}
        onFeedback={onFeedback}
        onRequestDislikeFeedback={onRequestDislikeFeedback}
      />
    );

    fireEvent.click(screen.getByTestId('btn-feedback-like'));
    expect(onFeedback).toHaveBeenCalledWith({ messageId: 10, rating: null });

    rerender(
      <TutorMessageItem
        message={{ id: 10, role: 'assistant', content: 'Olá', feedback_rating: 'dislike' }}
        onFeedback={onFeedback}
        onRequestDislikeFeedback={onRequestDislikeFeedback}
      />
    );

    fireEvent.click(screen.getByTestId('btn-feedback-dislike'));
    expect(onRequestDislikeFeedback).not.toHaveBeenCalled();
    expect(onFeedback).toHaveBeenCalledWith({ messageId: 10, rating: null });
  });
});
