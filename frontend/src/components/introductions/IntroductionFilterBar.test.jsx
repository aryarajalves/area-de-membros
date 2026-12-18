import React from 'react';
import fs from 'fs';
import path from 'path';
import { describe, it, expect, vi } from 'vitest';
import { render, screen, fireEvent } from '@testing-library/react';
import IntroductionFilterBar from './IntroductionFilterBar';

describe('IntroductionFilterBar Component', () => {
  it('renderiza contagem, input de busca e botão de novo post', () => {
    const onSearchChange = vi.fn();
    const onOpenCreateModal = vi.fn();

    render(
      <IntroductionFilterBar
        searchTerm=""
        onSearchChange={onSearchChange}
        selectedNiche=""
        onNicheChange={() => {}}
        availableNiches={['Marketing', 'Design']}
        totalCount={12}
        onOpenCreateModal={onOpenCreateModal}
      />
    );

    expect(screen.getByTestId('intro-posts-count-badge')).toHaveTextContent('12 apresentações');
    expect(screen.getByTestId('intro-search-input')).toBeInTheDocument();
    expect(screen.getByTestId('intro-niche-select')).toBeInTheDocument();

    fireEvent.change(screen.getByTestId('intro-search-input'), { target: { value: 'marketing' } });
    expect(onSearchChange).toHaveBeenCalledWith('marketing');

    fireEvent.click(screen.getByTestId('intro-new-post-btn'));
    expect(onOpenCreateModal).toHaveBeenCalledTimes(1);
  });

  it('permite selecionar nicho longo e garante regras CSS contra overflow horizontal no dropdown', () => {
    const onNicheChange = vi.fn();
    const longNiche = 'Consultoria Estratégica de Tráfego Pago e Automação Comercial Avançada';

    render(
      <IntroductionFilterBar
        searchTerm=""
        onSearchChange={() => {}}
        selectedNiche=""
        onNicheChange={onNicheChange}
        availableNiches={[longNiche]}
        totalCount={1}
        onOpenCreateModal={() => {}}
      />
    );

    const select = screen.getByTestId('intro-niche-select');
    fireEvent.change(select, { target: { value: longNiche } });
    expect(onNicheChange).toHaveBeenCalledWith(longNiche);

    const cssPath = path.resolve(__dirname, '../../styles/introductions/features.css');
    const cssContent = fs.readFileSync(cssPath, 'utf-8');
    expect(cssContent).toContain('flex-wrap: wrap');
    expect(cssContent).toContain('max-width: 100%');
    expect(cssContent).toContain('min-width: 0');
    expect(cssContent).toContain('text-overflow: ellipsis');
  });

  it('permite digitar no dropdown dark premium para filtrar e selecionar profissões', () => {
    const onNicheChange = vi.fn();
    render(
      <IntroductionFilterBar
        searchTerm=""
        onSearchChange={() => {}}
        selectedNiche=""
        onNicheChange={onNicheChange}
        availableNiches={['Programação', 'Astrólogo', 'Marketing']}
        totalCount={3}
        onOpenCreateModal={() => {}}
      />
    );

    const input = screen.getByTestId('intro-niche-select');
    fireEvent.focus(input);
    expect(screen.getByTestId('intro-niche-dropdown-menu')).toBeInTheDocument();

    // Ignora acentos ao filtrar
    fireEvent.change(input, { target: { value: 'programacao' } });
    expect(screen.getByTestId('intro-niche-option-Programação')).toBeInTheDocument();
    expect(screen.queryByTestId('intro-niche-option-Astrólogo')).not.toBeInTheDocument();

    fireEvent.click(screen.getByTestId('intro-niche-option-Programação'));
    expect(onNicheChange).toHaveBeenCalledWith('Programação');
  });
});
