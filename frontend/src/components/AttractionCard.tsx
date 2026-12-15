import { useFavorites } from '../hooks/useFavorites';
import { useLanguage } from '../hooks/useLanguage';
import { useToast } from '../hooks/useToast';
import { t } from '../utils/i18n';
import type { Attraction } from '../types';
import styles from '../styles/app.module.css';

interface Props {
  attraction: Attraction;
  onOpen: (id: string) => void;
}

export function AttractionCard({ attraction, onOpen }: Props) {
  const { isFavorite, toggleFavorite } = useFavorites();
  const { showToast } = useToast();
  const { language } = useLanguage();
  const favorite = isFavorite(attraction.id);

  const onToggle = (e: React.MouseEvent) => {
    e.stopPropagation();
    const added = toggleFavorite(attraction.id);
    showToast(added ? 'Добавлено в избранное' : 'Удалено из избранного');
  };

  return (
    <div className={styles['attraction-card']} style={{ cursor: 'pointer' }} onClick={() => onOpen(attraction.id)}>
      <img
        src={`/images/attractions/${attraction.photo || 'default.jpg'}`}
        className={styles['card-image']}
        alt={attraction.name}
        onError={(e) => {
          e.currentTarget.src =
            'data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22400%22 height=%22200%22><rect fill=%22%238B4513%22 width=%22400%22 height=%22200%22/><text x=%2250%25%22 y=%2250%25%22 dominant-baseline=%22middle%22 text-anchor=%22middle%22 fill=%22white%22 font-size=%2220%22>🏛️</text></svg>';
        }}
      />
      <div className={styles['card-content']}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start' }}>
          <h3 className={styles['card-title']}>{attraction.name}</h3>
          <button
            className={`${styles['favorite-btn']} ${favorite ? styles['active'] : ''}`}
            onClick={onToggle}
            type="button"
          >
            {favorite ? '⭐' : '☆'}
          </button>
        </div>
        <p className={styles['card-description']}>{attraction.description || ''}</p>
        <div className={styles['card-meta']}>
          {attraction.era ? <span className={styles['card-tag']}>📅 {attraction.era}</span> : null}
          {attraction.price_text ? <span className={styles['card-tag']}>🎫 {attraction.price_text}</span> : null}
        </div>
        <button
          className={`${styles['btn']} ${styles['btn-primary']} ${styles['mt-2']}`}
          style={{ width: '100%' }}
          onClick={(e) => {
            e.stopPropagation();
            onOpen(attraction.id);
          }}
          type="button"
        >
          {t(language, 'details')}
        </button>
      </div>
    </div>
  );
}
