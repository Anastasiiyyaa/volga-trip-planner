import { useFavorites } from '../hooks/useFavorites';
import { useLanguage } from '../hooks/useLanguage';
import { useToast } from '../hooks/useToast';
import { t } from '../utils/i18n';
import type { RouteItem } from '../types';
import styles from '../styles/app.module.css';

interface Props {
  route: RouteItem;
  onOpen: (id: string) => void;
}

export function RouteCard({ route, onOpen }: Props) {
  const { isFavoriteRoute, toggleFavoriteRoute } = useFavorites();
  const { showToast } = useToast();
  const { language } = useLanguage();
  const favorite = isFavoriteRoute(route.id);

  const onToggle = (e: React.MouseEvent) => {
    e.stopPropagation();
    const added = toggleFavoriteRoute(route.id);
    showToast(added ? 'Маршрут добавлен в избранное' : 'Маршрут удален из избранного');
  };

  return (
    <div className={styles['route-card']} style={{ cursor: 'pointer' }} onClick={() => onOpen(route.id)}>
      <img
        src={`/images/routes/${route.photo || 'default.jpg'}`}
        className={styles['card-image']}
        alt={route.name}
        onError={(e) => {
          e.currentTarget.src =
            'data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22400%22 height=%22200%22><rect fill=%22%23CD853F%22 width=%22400%22 height=%22200%22/><text x=%2250%25%22 y=%2250%25%22 dominant-baseline=%22middle%22 text-anchor=%22middle%22 fill=%22white%22 font-size=%2220%22>🗺️</text></svg>';
        }}
      />
      <div className={styles['card-content']}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'start' }}>
          <h3 className={styles['card-title']}>{route.name}</h3>
          <button
            className={`${styles['favorite-btn']} ${favorite ? styles['active'] : ''}`}
            onClick={onToggle}
            type="button"
          >
            {favorite ? '⭐' : '☆'}
          </button>
        </div>
        <p className={styles['card-description']}>{route.description || ''}</p>
        <div className={styles['card-meta']}>
          {route.duration_text ? <span className={styles['card-tag']}>⏱️ {route.duration_text}</span> : null}
          {route.distance ? <span className={styles['card-tag']}>🚶 {route.distance}</span> : null}
          {route.difficulty ? <span className={styles['card-tag']}>⭐ {route.difficulty}</span> : null}
        </div>
        <button
          className={`${styles['btn']} ${styles['btn-primary']} ${styles['mt-2']}`}
          style={{ width: '100%' }}
          onClick={(e) => {
            e.stopPropagation();
            onOpen(route.id);
          }}
          type="button"
        >
          {t(language, 'details')}
        </button>
      </div>
    </div>
  );
}
