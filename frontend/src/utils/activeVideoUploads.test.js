import { describe, it, expect, beforeEach, vi } from 'vitest';
import {
  markVideoUploadActive,
  unmarkVideoUploadActive,
  isVideoUploadInProgress,
  subscribeActiveVideoUploads,
  clearActiveVideoUploads,
} from './activeVideoUploads';

describe('activeVideoUploads', () => {
  beforeEach(() => {
    clearActiveVideoUploads();
  });

  it('detecta upload em andamento tanto na URL direta da CDN quanto via video-proxy', () => {
    const b2Url = 'https://f005.backblazeb2.com/file/zap-voice/AreaDeMembros/videos/vid_89f5245a096b42.mp4';
    const cdnUrl = 'https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/videos/vid_89f5245a096b42.mp4';
    const proxyUrl = `/api/v1/courses/video-proxy?video_url=${encodeURIComponent(cdnUrl)}`;

    expect(isVideoUploadInProgress(cdnUrl)).toBe(false);

    markVideoUploadActive(b2Url);
    expect(isVideoUploadInProgress(b2Url)).toBe(true);
    expect(isVideoUploadInProgress(cdnUrl)).toBe(true);
    expect(isVideoUploadInProgress(proxyUrl)).toBe(true);
    expect(isVideoUploadInProgress('https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/videos/outro_video.mp4')).toBe(false);

    unmarkVideoUploadActive(b2Url);
    expect(isVideoUploadInProgress(cdnUrl)).toBe(false);
    expect(isVideoUploadInProgress(proxyUrl)).toBe(false);
  });

  it('notifica listeners inscritos quando um upload inicia e quando termina', () => {
    const listener = vi.fn();
    const unsubscribe = subscribeActiveVideoUploads(listener);
    const url = 'https://media.aryaraj.shop/file/zap-voice/AreaDeMembros/videos/vid_notify.mp4';

    markVideoUploadActive(url);
    expect(listener).toHaveBeenCalledTimes(1);

    unmarkVideoUploadActive(url);
    expect(listener).toHaveBeenCalledTimes(2);

    unsubscribe();
    markVideoUploadActive(url);
    expect(listener).toHaveBeenCalledTimes(2);
  });
});
