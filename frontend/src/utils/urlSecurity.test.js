import { describe, it, expect } from 'vitest';
import { escapeHtml, getSafeHttpUrl, getSafeEmbedUrl } from './urlSecurity';

describe('urlSecurity', () => {
  it('escapa caracteres HTML perigosos contra XSS', () => {
    const raw = `<script>alert("xss")</script> & 'teste'`;
    expect(escapeHtml(raw)).toBe('&lt;script&gt;alert(&quot;xss&quot;)&lt;/script&gt; &amp; &#39;teste&#39;');
  });

  it('aceita apenas protocolos http e https em getSafeHttpUrl', () => {
    expect(getSafeHttpUrl('https://exemplo.com/aula')).toBe('https://exemplo.com/aula');
    expect(getSafeHttpUrl('http://exemplo.com')).toBe('http://exemplo.com');
    expect(getSafeHttpUrl('javascript:alert(1)')).toBeNull();
    expect(getSafeHttpUrl('data:text/html,<script>alert(1)</script>')).toBeNull();
    expect(getSafeHttpUrl('vbscript:msgbox(1)')).toBeNull();
    expect(getSafeHttpUrl('')).toBeNull();
  });

  it('aceita apenas hosts confiáveis HTTPS em getSafeEmbedUrl', () => {
    expect(getSafeEmbedUrl('https://www.youtube.com/embed/abc12345678')).toBe('https://www.youtube.com/embed/abc12345678');
    expect(getSafeEmbedUrl('https://player.vimeo.com/video/123456')).toBe('https://player.vimeo.com/video/123456');
    expect(getSafeEmbedUrl('https://www.loom.com/embed/xyz')).toBe('https://www.loom.com/embed/xyz');
    expect(getSafeEmbedUrl('http://www.youtube.com/embed/abc12345678')).toBeNull();
    expect(getSafeEmbedUrl('https://evil.com/phishing')).toBeNull();
    expect(getSafeEmbedUrl('javascript:alert(1)')).toBeNull();
  });
});
