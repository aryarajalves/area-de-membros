import React from 'react';
import { render, screen, fireEvent } from '@testing-library/react';
import { describe, it, expect, vi, beforeEach } from 'vitest';
import FeedMediaCarousel from './FeedMediaCarousel';
import { clearCarouselPreloadCache } from './useCarouselImagePreload';

describe('FeedMediaCarousel Component', () => {
  const mockImages = [
    '/uploads/slide1.jpg',
    '/uploads/slide2.jpg',
    '/uploads/slide3.jpg',
  ];

  beforeEach(() => {
    clearCarouselPreloadCache();
  });

  it('renders carousel with first image, counter badge, and dots', () => {
    render(<FeedMediaCarousel mediaUrls={mockImages} />);

    expect(screen.getByTestId('feed-carousel-counter')).toHaveTextContent('1 / 3');
    expect(screen.getByTestId('feed-carousel-dots')).toBeInTheDocument();
    expect(screen.getByTestId('feed-carousel-prev-btn')).toBeInTheDocument();
    expect(screen.getByTestId('feed-carousel-next-btn')).toBeInTheDocument();

    const img = screen.getByRole('img');
    expect(img).toHaveAttribute('src', '/uploads/slide1.jpg');
  });

  it('advances to next slide when next arrow is clicked', () => {
    render(<FeedMediaCarousel mediaUrls={mockImages} />);

    const nextBtn = screen.getByTestId('feed-carousel-next-btn');
    fireEvent.click(nextBtn);

    expect(screen.getByTestId('feed-carousel-counter')).toHaveTextContent('2 / 3');
    const img = screen.getByRole('img');
    expect(img).toHaveAttribute('src', '/uploads/slide2.jpg');
  });

  it('jumps to specific slide when dot is clicked', () => {
    render(<FeedMediaCarousel mediaUrls={mockImages} />);

    const dot3 = screen.getByTestId('feed-carousel-dot-2');
    fireEvent.click(dot3);

    expect(screen.getByTestId('feed-carousel-counter')).toHaveTextContent('3 / 3');
    const img = screen.getByRole('img');
    expect(img).toHaveAttribute('src', '/uploads/slide3.jpg');
  });

  it('calls onOpenLightbox when zoom button or container is clicked', () => {
    const onOpenLightbox = vi.fn();
    render(<FeedMediaCarousel mediaUrls={mockImages} onOpenLightbox={onOpenLightbox} />);

    const zoomBtn = screen.getByTestId('feed-carousel-zoom-btn');
    fireEvent.click(zoomBtn);

    expect(onOpenLightbox).toHaveBeenCalledWith(0);
  });

  it('pré-carrega slides adjacentes ao montar e oculta o spinner ao concluir onLoad', () => {
    const preloadedSrcs = [];
    const OriginalImage = window.Image;
    window.Image = class MockImage {
      set src(val) {
        this._src = val;
        preloadedSrcs.push(val);
      }
      get src() {
        return this._src;
      }
    };

    try {
      render(<FeedMediaCarousel mediaUrls={mockImages} />);

      // Pré-carrega o slide atual e os vizinhos sem esperar clique
      expect(preloadedSrcs).toContain('/uploads/slide1.jpg');
      expect(preloadedSrcs).toContain('/uploads/slide2.jpg');
      expect(preloadedSrcs).toContain('/uploads/slide3.jpg');

      // Enquanto a imagem atual ainda não disparou onLoad, exibe o indicador de loading
      expect(screen.getByTestId('feed-carousel-loading')).toBeInTheDocument();

      // Ao disparar onLoad da imagem ativa, o spinner desaparece
      fireEvent.load(screen.getByRole('img'));
      expect(screen.queryByTestId('feed-carousel-loading')).not.toBeInTheDocument();
    } finally {
      window.Image = OriginalImage;
    }
  });
});
