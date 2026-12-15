import { useEffect, useState } from 'react';
import { addComment, getComments } from '../api/comments';
import { useToast } from '../hooks/useToast';
import type { CommentItem, CommentTargetType } from '../types';
import styles from '../styles/app.module.css';

interface Props {
  type: CommentTargetType;
  targetId: string;
  listId?: string;
}

export function CommentsSection({ type, targetId, listId }: Props) {
  const { showToast } = useToast();
  const [comments, setComments] = useState<CommentItem[]>([]);
  const [author, setAuthor] = useState('');
  const [text, setText] = useState('');
  const [photo, setPhoto] = useState<File | null>(null);
  const [loading, setLoading] = useState(false);

  const load = async () => {
    try {
      const data = await getComments(type, targetId);
      setComments(data);
    } catch {
      // keep silent like reference console.error
    }
  };

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [type, targetId]);

  const onSubmit = async () => {
    const trimmed = text.trim();
    if (!trimmed) {
      showToast('Введите текст комментария');
      return;
    }
    const formData = new FormData();
    formData.append('type', type);
    formData.append('target_id', targetId);
    formData.append('author', author.trim() || 'Аноним');
    formData.append('text', trimmed);
    if (photo) formData.append('photo', photo);
    setLoading(true);
    try {
      await addComment(formData);
      showToast('Комментарий добавлен');
      setAuthor('');
      setText('');
      setPhoto(null);
      const input = document.getElementById(`comment-photo-${type}-${targetId}`) as HTMLInputElement | null;
      if (input) input.value = '';
      await load();
    } catch (e) {
      const msg = e instanceof Error ? e.message : 'Ошибка добавления';
      showToast(msg || 'Ошибка сети');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className={styles['comments-section']} id="commentsSection">
      <hr />
      <h3>💬 Комментарии</h3>
      <div className={styles['comments-list']} id={listId}>
        {comments.length === 0 ? (
          <p className={styles['text-center']}>Пока нет комментариев. Будьте первым!</p>
        ) : (
          comments.map((comment, idx) => (
            <div className={styles['comment-item']} key={comment.id ?? `${comment.timestamp}-${idx}`}>
              <div className={styles['comment-avatar']}>{(comment.author?.[0] || 'А').toUpperCase()}</div>
              <div className={styles['comment-content']}>
                <div>
                  <span className={styles['comment-author']}>{comment.author}</span>
                  <span className={styles['comment-time']}>{new Date(comment.timestamp).toLocaleString()}</span>
                </div>
                <div className={styles['comment-text']}>{comment.text}</div>
                {comment.photo ? (
                  <img
                    src={`/uploads/comments/${comment.photo}`}
                    className={styles['comment-photo']}
                    onClick={() => window.open(`/uploads/comments/${comment.photo}`, '_blank')}
                    alt="Фото"
                  />
                ) : null}
              </div>
            </div>
          ))
        )}
      </div>
      <div className={styles['add-comment']}>
        <h4>Оставить комментарий</h4>
        <div className={styles['form-group']}>
          <input
            type="text"
            value={author}
            onChange={(e) => setAuthor(e.target.value)}
            placeholder="Ваше имя"
            className={styles['comment-input']}
          />
        </div>
        <div className={styles['form-group']}>
          <textarea
            rows={3}
            value={text}
            onChange={(e) => setText(e.target.value)}
            placeholder="Ваш комментарий..."
            className={styles['comment-input']}
          />
        </div>
        <div className={styles['form-group']}>
          <label>Прикрепить фото (jpg, png, gif, webp):</label>
          <input
            id={`comment-photo-${type}-${targetId}`}
            type="file"
            accept="image/*"
            onChange={(e) => setPhoto(e.target.files?.[0] ?? null)}
          />
        </div>
        <button className={`${styles['btn']} ${styles['btn-primary']}`} onClick={() => void onSubmit()} disabled={loading} type="button">
          Отправить
        </button>
      </div>
    </div>
  );
}
