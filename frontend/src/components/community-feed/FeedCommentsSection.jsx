import React, { useState, useRef, useEffect } from 'react';
import { Send, Loader2, Mic, Square, Sparkles, X } from 'lucide-react';
import { useToast } from '../../context/ToastContext';
import { createFeedComment, deleteFeedComment, uploadCommentAudio, toggleCommentReaction } from './communityFeedApi';
import FeedCommentItem from './FeedCommentItem';
import FeedGifPickerModal from './FeedGifPickerModal';

export default function FeedCommentsSection({
  postId,
  comments = [],
  currentUser,
  onCommentAdded,
  onCommentDeleted,
}) {
  const { addToast } = useToast();
  const [content, setContent] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [deletingCommentId, setDeletingCommentId] = useState(null);
  const [reactingCommentId, setReactingCommentId] = useState(null);
  const [replyingTo, setReplyingTo] = useState(null);
  const [localComments, setLocalComments] = useState(comments);
  const inputRef = useRef(null);

  useEffect(() => {
    setLocalComments(comments);
  }, [comments]);

  // Áudio
  const [isRecording, setIsRecording] = useState(false);
  const mediaRecorderRef = useRef(null);
  const audioChunksRef = useRef([]);

  // GIF Picker
  const [isGifModalOpen, setIsGifModalOpen] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!content.trim()) return;

    setIsSubmitting(true);
    try {
      const parentId = replyingTo ? (replyingTo.parent_id || replyingTo.id) : null;
      const newComment = await createFeedComment(postId, content.trim(), parentId, {
        mediaType: 'text',
      });
      setContent('');
      setReplyingTo(null);
      setLocalComments((prev) => [...prev, newComment]);
      if (onCommentAdded) {
        onCommentAdded(newComment);
      }
      addToast(parentId ? 'Resposta enviada!' : 'Comentário enviado!', 'success');
    } catch (err) {
      addToast(err.message || 'Erro ao enviar comentário.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleStartRecording = async () => {
    try {
      if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
        addToast('Gravação de voz não suportada pelo navegador.', 'error');
        return;
      }
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      audioChunksRef.current = [];
      const mediaRecorder = new MediaRecorder(stream);
      mediaRecorderRef.current = mediaRecorder;

      mediaRecorder.ondataavailable = (event) => {
        if (event.data.size > 0) {
          audioChunksRef.current.push(event.data);
        }
      };

      mediaRecorder.onstop = async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/webm' });
        // Para cada trilha do stream para liberar o microfone
        stream.getTracks().forEach((track) => track.stop());

        if (audioBlob.size < 1000) {
          addToast('Áudio muito curto.', 'error');
          return;
        }

        setIsSubmitting(true);
        try {
          const res = await uploadCommentAudio(audioBlob);
          const newComment = await createFeedComment(postId, '[Áudio]', null, {
            mediaType: 'audio',
            mediaUrl: res.audio_url,
          });
          if (onCommentAdded) {
            onCommentAdded(newComment);
          }
          addToast('Áudio enviado no comentário! 🎙️', 'success');
        } catch (err) {
          addToast(err.message || 'Erro ao enviar áudio.', 'error');
        } finally {
          setIsSubmitting(false);
        }
      };

      mediaRecorder.start();
      setIsRecording(true);
    } catch (err) {
      addToast('Permissão de microfone negada ou indisponível.', 'error');
    }
  };

  const handleStopRecording = () => {
    if (mediaRecorderRef.current && isRecording) {
      mediaRecorderRef.current.stop();
      setIsRecording(false);
    }
  };

  const handleSelectGif = async (gifUrl) => {
    setIsSubmitting(true);
    try {
      const newComment = await createFeedComment(postId, '[GIF]', null, {
        mediaType: 'gif',
        mediaUrl: gifUrl,
      });
      if (onCommentAdded) {
        onCommentAdded(newComment);
      }
      addToast('GIF compartilhado no comentário! 👾', 'success');
    } catch (err) {
      addToast(err.message || 'Erro ao enviar GIF.', 'error');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleDelete = async (commentId) => {
    setDeletingCommentId(commentId);
    try {
      await deleteFeedComment(postId, commentId);
      if (onCommentDeleted) {
        onCommentDeleted(commentId);
      }
      addToast('Comentário removido.', 'success');
    } catch (err) {
      addToast(err.message || 'Erro ao remover comentário.', 'error');
    } finally {
      setDeletingCommentId(null);
    }
  };

  const handleReactComment = async (commentId, emoji) => {
    try {
      setReactingCommentId(commentId);
      const res = await toggleCommentReaction(commentId, emoji);
      setLocalComments((prev) =>
        prev.map((c) => (c.id === commentId ? { ...c, reactions: res.reactions || [] } : c))
      );
    } catch (err) {
      addToast(err.message || 'Erro ao reagir ao comentário.', 'error');
    } finally {
      setReactingCommentId(null);
    }
  };

  const handleReplyClick = (comment) => {
    setReplyingTo(comment);
    setTimeout(() => inputRef.current?.focus(), 0);
  };

  const rootComments = localComments.filter((c) => !c.parent_id);
  const repliesByParentId = localComments.reduce((acc, c) => {
    if (c.parent_id) {
      acc[c.parent_id] = acc[c.parent_id] || [];
      acc[c.parent_id].push(c);
    }
    return acc;
  }, {});

  return (
    <div className="feed-comments-section" data-testid={`feed-comments-section-${postId}`}>
      {/* Lista de comentários */}
      {rootComments.length > 0 && (
        <div className="feed-comments-list" data-testid="feed-comments-list">
          {rootComments.map((comm) => (
            <FeedCommentItem
              key={comm.id}
              comment={comm}
              replies={repliesByParentId[comm.id] || []}
              currentUser={currentUser}
              deletingCommentId={deletingCommentId}
              reactingCommentId={reactingCommentId}
              onDelete={handleDelete}
              onReact={handleReactComment}
              onReply={handleReplyClick}
            />
          ))}
        </div>
      )}

      {replyingTo && (
        <div
          data-testid="feed-comment-replying-banner"
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            padding: '6px 10px',
            marginBottom: '6px',
            borderRadius: '8px',
            backgroundColor: 'rgba(56, 189, 248, 0.1)',
            border: '1px solid rgba(56, 189, 248, 0.25)',
            fontSize: '12px',
            color: '#bae6fd',
          }}
        >
          <span>
            Respondendo a <strong>{replyingTo.user_name}</strong>
          </span>
          <button
            type="button"
            onClick={() => setReplyingTo(null)}
            data-testid="feed-cancel-reply-btn"
            style={{ background: 'transparent', border: 'none', color: '#94a3b8', cursor: 'pointer', display: 'flex' }}
          >
            <X size={14} />
          </button>
        </div>
      )}

      {/* Formulário para novo comentário com suporte a Áudio e GIF */}
      <form onSubmit={handleSubmit} className="feed-comment-form">
        {isRecording ? (
          <div className="feed-comment-recording-bar">
            <span className="feed-rec-dot" />
            <span className="feed-rec-text">Gravando áudio... Fale com a comunidade</span>
            <button
              type="button"
              className="feed-rec-stop-btn"
              onClick={handleStopRecording}
              data-testid="feed-stop-audio-btn"
            >
              <Square size={13} fill="currentColor" /> Concluir e Enviar
            </button>
          </div>
        ) : (
          <>
            <input
              ref={inputRef}
              type="text"
              className="feed-comment-input"
              placeholder={replyingTo ? `Responder a ${replyingTo.user_name}...` : 'Escreva um comentário ou grave um áudio...'}
              value={content}
              onChange={(e) => setContent(e.target.value)}
              maxLength={1000}
              disabled={isSubmitting}
              data-testid="feed-new-comment-input"
            />

            <button
              type="button"
              className="feed-comment-extra-btn"
              onClick={() => setIsGifModalOpen(true)}
              disabled={isSubmitting}
              title="Inserir GIF"
              data-testid="feed-gif-picker-btn"
            >
              👾
            </button>

            <button
              type="button"
              className="feed-comment-extra-btn"
              onClick={handleStartRecording}
              disabled={isSubmitting}
              title="Gravar áudio"
              data-testid="feed-record-audio-btn"
            >
              <Mic size={15} />
            </button>

            <button
              type="submit"
              className="feed-comment-submit-btn"
              disabled={isSubmitting || !content.trim()}
              title="Enviar comentário"
              data-testid="feed-submit-comment-btn"
            >
              {isSubmitting ? <Loader2 size={14} className="feed-spinner" /> : <Send size={14} />}
            </button>
          </>
        )}
      </form>

      <FeedGifPickerModal
        isOpen={isGifModalOpen}
        onClose={() => setIsGifModalOpen(false)}
        onSelectGif={handleSelectGif}
      />
    </div>
  );
}
