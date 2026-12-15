import { useEffect, useState } from 'react';
import { getAttraction } from '../api/attractions';
import { createAudio } from '../api/audio';
import { CommentsSection } from '../components/CommentsSection';
import { Loading } from '../components/Loading';
import { useFavorites } from '../hooks/useFavorites';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useToast } from '../hooks/useToast';
import { getEmbedUrl } from '../utils/video';
import { t } from '../utils/i18n';
import type { Attraction } from '../types';
import styles from '../styles/app.module.css';

export function AttractionModal() {
  const { modal, closeModal } = useModal();
  const { language } = useLanguage();
  const { isFavorite, toggleFavorite } = useFavorites();
  const { showToast } = useToast();
  const [item, setItem] = useState<Attraction | null>(null);
  const [loading, setLoading] = useState(false);
  const [audioUrl, setAudioUrl] = useState<string | null>(null);
  const [audioLoading, setAudioLoading] = useState(false);

  const open = modal.type === 'attraction';
  const id = open ? modal.id : null;

  useEffect(() => {
    if (!open || !id) return;
    let cancelled = false;
    setLoading(true);
    setItem(null);
    setAudioUrl(null);
    getAttraction(id, language)
      .then((data) => { if (!cancelled) setItem(data); })
      .catch(() => { if (!cancelled) setItem(null); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [open, id, language]);

  if (!open) return null;

  const onPlayAudio = async (text: string) => {
    setAudioLoading(true);
    showToast('Генерируем аудио...');
    try {
      const data = await createAudio(text, language);
      if (data.audio_url) {
        setAudioUrl(data.audio_url);
        showToast('Аудио готово!');
        setTimeout(() => {
          const el = document.getElementById('audioPlayer') as HTMLAudioElement | null;
          if (el) void el.play().catch(() => undefined);
        }, 0);
      }
    } catch {
      showToast('Ошибка генерации аудио');
    } finally {
      setAudioLoading(false);
    }
  };

  const videoUrl = (item?.video || '').trim();
  const embed = getEmbedUrl(videoUrl);
  const directVideoSrc = embed?.type === 'video' ? `/images/attractions/${videoUrl}` : null;

  return (
    <div id="attractionModal" className={`${styles['modal']} ${styles['active']}`} onClick={(e) => { if (e.target === e.currentTarget) closeModal(); }}>
      <div className={`${styles['modal-content']} ${styles['modal-large']}`}>
        <span className={styles['modal-close']} onClick={closeModal}>&times;</span>
        <div className={styles['modal-body']} id="attractionModalBody">
          {loading || !item ? <Loading /> : (
            <>
              {item.photo ? <img src={`/images/attractions/${item.photo}`} className={styles['modal-image']} alt={item.name} onError={(e) => { e.currentTarget.style.display = 'none'; }} /> : null}
              {embed ? (
                <div className={styles['modal-section']}>
                  <h3>{t(language, 'video')}</h3>
                  {embed.type === 'iframe' ? (
                    <iframe width="100%" height="400" src={embed.src} frameBorder="0" allowFullScreen style={{ borderRadius: '12px' }} title="Attraction video" />
                  ) : (
                    <video controls style={{ width: '100%', maxHeight: '400px' }}>
                      <source src={directVideoSrc ?? ''} type="video/mp4" />
                      Ваш браузер не поддерживает видео.
                    </video>
                  )}
                </div>
              ) : null}
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start', marginBottom: '1rem' }}>
                <h2>{item.name}</h2>
                <button
                  className={`${styles['favorite-btn']} ${isFavorite(item.id) ? styles['active'] : ''}`}
                  onClick={() => {
                    const added = toggleFavorite(item.id);
                    showToast(added ? 'Добавлено в избранное' : 'Удалено из избранного');
                  }}
                  type="button"
                >
                  {isFavorite(item.id) ? '⭐' : '☆'}
                </button>
              </div>
              <div className={styles['modal-section']}>
                <p>{item.description || ''}</p>
              </div>
              {item.era ? <div className={styles['modal-section']}><h3>{t(language, 'era')}</h3><p>{item.era}</p></div> : null}
              {item.working_hours ? <div className={styles['modal-section']}><h3>{t(language, 'hours')}</h3><p>{item.working_hours}</p></div> : null}
              {item.price_text ? <div className={styles['modal-section']}><h3>{t(language, 'cost')}</h3><p>{item.price_text}</p></div> : null}
              {item.contacts ? <div className={styles['modal-section']}><h3>{t(language, 'contacts')}</h3><p>{item.contacts}</p></div> : null}
              {item.coordinates ? (
                <div className={styles['modal-section']}>
                  <h3>{t(language, 'location')}</h3>
                  <p>{item.coordinates}</p>
                  <a href={`https://www.google.com/maps?q=${encodeURIComponent(item.coordinates)}`} target="_blank" rel="noreferrer" className={styles['map-link']}>{t(language, 'open_map')}</a>
                  <iframe className={styles['mini-map-iframe']} loading="lazy" src={`https://maps.google.com/maps?q=${encodeURIComponent(item.coordinates.trim())}&t=m&z=13&ie=UTF8&iwloc=&output=embed`} allowFullScreen />
                </div>
              ) : null}
              {item.audio_guide ? (
                <div className={styles['modal-section']}>
                  <h3>{t(language, 'audio_guide')}</h3>
                  <button className={`${styles['btn']} ${styles['btn-primary']}`} onClick={() => void onPlayAudio(item.audio_guide || '')} disabled={audioLoading} type="button">{t(language, 'play_audio')}</button>
                  <audio id="audioPlayer" className={styles['audio-player']} controls style={{ display: audioUrl ? 'block' : 'none', marginTop: '1rem' }} src={audioUrl ?? undefined} />
                </div>
              ) : null}
            </>
          )}
        </div>
        {id ? <CommentsSection type="attraction" targetId={id} listId="commentsList" /> : null}
      </div>
    </div>
  );
}
