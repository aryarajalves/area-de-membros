import React from 'react';
import { render, screen } from '@testing-library/react';
import { describe, it, expect } from 'vitest';
import MindmapGeneratingModal from './MindmapGeneratingModal';

describe('MindmapGeneratingModal', () => {
  it('não renderiza quando isOpen=false', () => {
    render(<MindmapGeneratingModal isOpen={false} />);
    expect(screen.queryByTestId('mindmap-generating-modal')).not.toBeInTheDocument();
  });

  it('renderiza pop-up centralizado com cronômetro e etapas quando isOpen=true', () => {
    render(<MindmapGeneratingModal isOpen={true} />);
    const modal = screen.getByTestId('mindmap-generating-modal');
    expect(modal).toBeInTheDocument();
    expect(screen.getByText('Gerando Mapa Mental com IA...')).toBeInTheDocument();
    expect(screen.getByText(/Etapa 1 de 3/)).toBeInTheDocument();
    expect(screen.getByText('00:00.0')).toBeInTheDocument();
  });
});
