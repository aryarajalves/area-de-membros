import React, { useState, useRef } from 'react';
import { Image, Video, Send, Loader2, Sparkles, BookOpen, ShieldCheck, Calendar, SlidersHorizontal, ChevronDown } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import { createFeedPost, uploadFeedMedia } from './communityFeedApi';
import FeedMentionAutocomplete from './FeedMentionAutocomplete';
import FeedPostExtrasBar from './FeedPostExtrasBar';
import FeedCreatePollModal from './FeedCreatePollModal';
import FeedBannedCard from './FeedBannedCard';
import FeedMediaReorderGrid from './FeedMediaReorderGrid';
import FeedScheduleLocationControls from './FeedScheduleLocationControls';
import FeedLightboxModal from './FeedLightboxModal';

export default function FeedCreatePostCard({ user, courses = [], onPostCreated, onOpenProfile, onOpenGuidelines, isBanned = false, onOpenStrikesModal }) {
  const { addToast } = useToast();
  const [content, setContent] = useState('');
  const [selectedCourseId, setSelectedCourseId] = useState('');
  const [category, setCategory] = useState('geral');
  const [pollData, setPollData] = useState(null);
  const [isPollModalOpen, setIsPollModalOpen] = useState(false);
  const [mediaUrls, setMediaUrls] = useState([]);
  const [mediaType, setMediaType] = useState('none');
  const [mediaThumbnailUrl, setMediaThumbnailUrl] = useState(null);
  const [location, setLocation] = useState(null);
  const [scheduledAt, setScheduledAt] = useState(null);
  const [isUploading, setIsUploading] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [mentionQuery, setMentionQuery] = useState(null);
  const [showMoreOptions, setShowMoreOptions] = useState(false);
  const [lightboxIndex, setLightboxIndex] = useState(null);

  const activeMoreCount =
    (category && category !== 'geral' ? 1 : 0) +
    (selectedCourseId ? 1 : 0) +
    (location ? 1 : 0) +
    (scheduledAt ? 1 : 0) +
    (pollData ? 1 : 0);

  const imageInputRef = useRef(null);
  const videoInputRef = useRef(null);
  const thumbnailInputRef = useRef(null);
  const textareaRef = useRef(null);

  const userInitial = user?.name ? user.name.charAt(0).toUpperCase() : 'M';

  const handleTextChange = (e) => {
    const val = e.target.value;
    setContent(val);

    const cursor = e.target.selectionStart || val.length;
    const textBeforeCursor = val.slice(0, cursor);
    const match = textBeforeCursor.match(/@([a-zA-Z0-9_À-ÿ]*)$/);
    if (match) {
      setMentionQuery(match[1]);
    } else {
      setMentionQuery(null);
    }
  };

  const handleSelectMention = (candidate) => {
    if (!textareaRef.current) return;
    const cursor = textareaRef.current.selectionStart || content.length;
    const textBeforeCursor = content.slice(0, cursor);
    const textAfterCursor = content.slice(cursor);
    const updatedBefore = textBeforeCursor.replace(/@([a-zA-Z0-9_À-ÿ]*)$/, `@${candidate.name} `);
    const nextContent = updatedBefore + textAfterCursor;
    setContent(nextContent);
    setMentionQuery(null);
  };

  const handleImageSelect = async (e) => {
    const files = Array.from(e.target.files || []);
    if (files.length === 0) return;

    if (mediaType === 'video') {
      addToast('Não é possível misturar vídeo e fotos no mesmo post.', 'error');
      return;
    }

    if (mediaUrls.length + files.length > 10) {
      addToast('O limite máximo é de 10 fotos por publicação.', 'error');
      return;
    }

    setIsUploading(true);
    try {
      const uploadedUrls = [];
      for (const file of files) {
        if (!file.type.startsWith('image/')) {
          addToast(`Arquivo ${file.name} não é uma imagem válida.`, 'error');
          continue;
        }
        if (file.size > 10 * 1024 * 1024) {
          addToast(`Imagem ${file.name} excede o limite de 10MB.`, 'error');
          continue;
        }
        const res = await uploadFeedMedia(file);
        if (res?.url) uploadedUrls.push(res.url);
      }

      if (uploadedUrls.length > 0) {
        const nextList = [...mediaUrls, ...uploadedUrls];
        setMediaUrls(nextList);
        setMediaType(nextList.length > 1 ? 'carousel' : 'image');
        addToast(
          uploadedUrls.length > 1
            ? `${uploadedUrls.length} fotos adicionadas ao carrossel!`
            : 'Foto adicionada com sucesso!',
          'success'
        );
      }
    } catch (err) {
      addToast(err.message || 'Erro ao enviar fotos.', 'error');
    } finally {
      setIsUploading(false);
      if (imageInputRef.current) imageInputRef.current.value = '';
    }
  };

  const handleVideoSelect = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (mediaUrls.length > 0) {
      addToast('Não é possível misturar vídeo e fotos no mesmo post. Remova as fotos primeiro.', 'error');
      return;
    }

    if (!file.type.startsWith('video/')) {
      addToast('Por favor, selecione um arquivo de vídeo (MP4, WebM, MOV).', 'error');
      return;
    }

    if (file.size > 50 * 1024 * 1024) {
      addToast('O vídeo não pode ultrapassar 50MB.', 'error');
      return;
    }

    setIsUploading(true);
    try {
      const res = await uploadFeedMedia(file);
      if (res?.url) {
        setMediaUrls([res.url]);
        setMediaType('video');
        addToast('Vídeo carregado com sucesso!', 'success');
      }
    } catch (err) {
      addToast(err.message || 'Erro ao enviar o vídeo.', 'error');
    } finally {
      setIsUploading(false);
      if (videoInputRef.current) videoInputRef.current.value = '';
    }
  };

  const handleThumbnailSelect = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      addToast('A capa deve ser um arquivo de imagem (JPG, PNG, WebP).', 'error');
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      addToast('A imagem de capa não pode ultrapassar 10MB.', 'error');
      return;
    }

    setIsUploading(true);
    try {
      const res = await uploadFeedMedia(file);
      if (res?.url) {
        setMediaThumbnailUrl(res.url);
        addToast('Capa do vídeo definida com sucesso! 🖼️', 'success');
      }
    } catch (err) {
      addToast(err.message || 'Erro ao enviar a capa.', 'error');
    } finally {
      setIsUploading(false);
      if (thumbnailInputRef.current) thumbnailInputRef.current.value = '';
    }
  };

  const handleRemoveMedia = (index) => {
    const next = mediaUrls.filter((_, i) => i !== index);
    setMediaUrls(next);
    if (next.length === 0) {
      setMediaType('none');
      setMediaThumbnailUrl(null);
    } else if (mediaType === 'video') {
      setMediaType('video');
    } else {
      setMediaType(next.length > 1 ? 'carousel' : 'image');
    }
  };

  const handleMoveMedia = (fromIndex, toIndex) => {
    if (toIndex < 0 || toIndex >= mediaUrls.length) return;
    const next = [...mediaUrls];
    const [moved] = next.splice(fromIndex, 1);
    next.splice(toIndex, 0, moved);
    setMediaUrls(next);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!content.trim()) {
      addToast('Escreva algo para publicar.', 'error');
      return;
    }

    setIsSubmitting(true);
    try {
      const finalType = mediaUrls.length === 0 ? 'none' : mediaType;
      const newPost = await createFeedPost({
        content: content.trim(),
        courseId: selectedCourseId ? Number(selectedCourseId) : null,
        mediaUrls,
        mediaType: finalType,
        mediaThumbnailUrl: finalType === 'video' ? mediaThumbnailUrl : null,
        category,
        pollQuestion: pollData ? pollData.question : null,
        pollOptions: pollData ? pollData.options : null,
        location,
        scheduledAt,
      });
      addToast(
        scheduledAt
          ? 'Publicação agendada com sucesso! 📅'
          : 'Publicação compartilhada na comunidade! 🎉',
        'success'
      );
      setContent('');
      setSelectedCourseId('');
      setCategory('geral');
      setPollData(null);
      setMediaUrls([]);
      setMediaType('none');
      setMediaThumbnailUrl(null);
      setLocation(null);
      setScheduledAt(null);
      if (onPostCreated) {
        onPostCreated(newPost);
      }
    } catch (err) {
      addToast(err.message || 'Erro ao criar publicação.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  if (isBanned) {
    return <FeedBannedCard onOpenStrikesModal={onOpenStrikesModal} />;
  }

  return (
    <div className="feed-create-card" data-testid="feed-create-post-card">
      <div className="feed-create-header">
        <div
          className="feed-user-avatar clickable"
          onClick={() => onOpenProfile?.(user?.id)}
          title="Ver meu perfil"
          data-testid="feed-create-user-avatar"
          style={{ cursor: 'pointer' }}
        >
          {user?.avatar_url ? (
            <img src={user.avatar_url} alt={user.name} />
          ) : (
            <span>{userInitial}</span>
          )}
        </div>
        <div className="feed-create-user-info">
          <span
            className="feed-create-user-name clickable"
            onClick={() => onOpenProfile?.(user?.id)}
            title="Ver meu perfil"
            style={{ cursor: 'pointer' }}
          >
            {user?.name || 'Membro'}
          </span>
          <span className="feed-create-subtitle">
            <Sparkles size={12} className="feed-sparkle-icon" /> Compartilhe aprendizados, carrossel ou vídeos
          </span>
        </div>
      </div>

      <form onSubmit={handleSubmit} className="feed-create-form">
        <div className="feed-create-textarea-wrapper">
          <textarea
            ref={textareaRef}
            className="feed-create-textarea"
            rows={3}
            placeholder="No que você está pensando ou qual foi sua vitória de hoje? Use @ para mencionar colegas..."
            value={content}
            onChange={handleTextChange}
            maxLength={2200}
            data-testid="feed-create-textarea"
          />

          {mentionQuery !== null && (
            <FeedMentionAutocomplete
              query={mentionQuery}
              onSelectCandidate={handleSelectMention}
              onClose={() => setMentionQuery(null)}
            />
          )}
        </div>

        <FeedMediaReorderGrid
          mediaUrls={mediaUrls}
          mediaType={mediaType}
          mediaThumbnailUrl={mediaThumbnailUrl}
          isUploading={isUploading}
          thumbnailInputRef={thumbnailInputRef}
          onRemoveMedia={handleRemoveMedia}
          onMoveMedia={handleMoveMedia}
          onRemoveThumbnail={() => setMediaThumbnailUrl(null)}
          onPreviewMedia={(idx) => setLightboxIndex(idx)}
        />

        {showMoreOptions && (
          <div
            data-testid="feed-more-options-panel"
            style={{
              display: 'flex',
              flexWrap: 'wrap',
              alignItems: 'center',
              gap: '8px',
              padding: '10px 12px',
              borderRadius: '10px',
              backgroundColor: 'rgba(255, 255, 255, 0.03)',
              border: '1px solid rgba(255, 255, 255, 0.08)',
            }}
          >
            <FeedPostExtrasBar
              category={category}
              onCategoryChange={setCategory}
              pollData={pollData}
              onOpenPollModal={() => setIsPollModalOpen(true)}
              onRemovePoll={() => setPollData(null)}
            />
            <FeedScheduleLocationControls
              location={location}
              onLocationChange={setLocation}
              scheduledAt={scheduledAt}
              onScheduledAtChange={setScheduledAt}
            />
            {courses && courses.length > 0 && (
              <div className="feed-course-select-wrapper">
                <BookOpen size={14} className="feed-course-icon" />
                <select
                  className="feed-course-select"
                  value={selectedCourseId}
                  onChange={(e) => setSelectedCourseId(e.target.value)}
                  disabled={isSubmitting}
                  data-testid="feed-course-select"
                >
                  <option value="">Geral da Comunidade</option>
                  {courses.map((c) => (
                    <option key={c.id} value={c.id}>{c.title}</option>
                  ))}
                </select>
              </div>
            )}
          </div>
        )}

        <div className="feed-create-footer">
          <div className="feed-create-tools">
            <input type="file" ref={imageInputRef} onChange={handleImageSelect} accept="image/*" multiple style={{ display: 'none' }} data-testid="feed-media-file-input" />
            <button
              type="button"
              className="feed-create-tool-btn"
              onClick={() => imageInputRef.current?.click()}
              disabled={isUploading || isSubmitting || mediaType === 'video'}
              title="Adicionar fotos (Carrossel)"
              data-testid="feed-add-photo-btn"
            >
              <Image size={16} />
              <span>Foto</span>
            </button>

            <input type="file" ref={videoInputRef} onChange={handleVideoSelect} accept="video/*" style={{ display: 'none' }} data-testid="feed-video-file-input" />
            <button
              type="button"
              className="feed-create-tool-btn"
              onClick={() => videoInputRef.current?.click()}
              disabled={isUploading || isSubmitting || (mediaUrls.length > 0 && mediaType !== 'video')}
              title="Adicionar vídeo curto (MP4/WebM até 50MB)"
              data-testid="feed-add-video-btn"
            >
              <Video size={16} />
              <span>Vídeo</span>
            </button>

            <input type="file" ref={thumbnailInputRef} onChange={handleThumbnailSelect} accept="image/*" style={{ display: 'none' }} data-testid="feed-thumbnail-file-input" />
            {mediaType === 'video' && (
              <button
                type="button"
                className={`feed-create-tool-btn ${mediaThumbnailUrl ? 'active' : ''}`}
                onClick={() => thumbnailInputRef.current?.click()}
                disabled={isUploading || isSubmitting}
                title="Definir capa personalizada para o vídeo"
                data-testid="feed-tool-thumbnail-btn"
              >
                <Image size={16} />
                <span>{mediaThumbnailUrl ? 'Trocar Capa' : 'Capa'}</span>
              </button>
            )}

            <button
              type="button"
              className={`feed-create-tool-btn ${showMoreOptions || activeMoreCount > 0 ? 'active' : ''}`}
              onClick={() => setShowMoreOptions((prev) => !prev)}
              title="Categoria, enquete, local, agendamento e curso"
              data-testid="feed-toggle-more-options-btn"
            >
              <SlidersHorizontal size={15} />
              <span>{activeMoreCount > 0 ? `Opções (${activeMoreCount})` : 'Opções'}</span>
              <ChevronDown size={13} style={{ transform: showMoreOptions ? 'rotate(180deg)' : 'none', transition: 'transform 0.15s ease' }} />
            </button>
          </div>

          <div className="feed-create-actions">
            {content.length > 0 && (
              <span className="feed-char-counter" data-testid="feed-char-counter">
                {content.length}/2200
              </span>
            )}
            <button
              type="submit"
              className={`feed-submit-btn ${scheduledAt ? 'scheduled-mode' : ''}`}
              disabled={isSubmitting || isUploading || !content.trim()}
              data-testid="feed-submit-post-btn"
            >
              {isSubmitting ? (
                <>
                  <Loader2 size={16} className="feed-spinner" />
                  {scheduledAt ? 'Agendando...' : 'Publicando...'}
                </>
              ) : scheduledAt ? (
                <>
                  <Calendar size={15} />
                  Agendar
                </>
              ) : (
                <>
                  <Send size={15} />
                  Publicar
                </>
              )}
            </button>
          </div>
        </div>

        {onOpenGuidelines && (
          <div style={{ display: 'flex', justifyContent: 'flex-start', paddingTop: '4px' }}>
            <button type="button" className="feed-create-guidelines-link" onClick={onOpenGuidelines} title="Ver regras de publicação e moderação" data-testid="feed-create-guidelines-link">
              <ShieldCheck size={13} color="#10b981" />
              <span>Diretrizes da Comunidade (Proibido ofensas, política e preconceito)</span>
            </button>
          </div>
        )}
      </form>

      <FeedCreatePollModal isOpen={isPollModalOpen} onClose={() => setIsPollModalOpen(false)} onSavePoll={(data) => setPollData(data)} initialQuestion={pollData?.question || ''} initialOptions={pollData?.options || ['', '']} />
      <FeedLightboxModal
        isOpen={lightboxIndex !== null}
        mediaUrls={mediaUrls}
        initialIndex={lightboxIndex || 0}
        mediaType={mediaType}
        onClose={() => setLightboxIndex(null)}
      />
    </div>
  );
}
