import { useEffect, useState } from 'react';
import { getNearby } from '../api/nearby';
import { Loading } from '../components/Loading';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { t } from '../utils/i18n';
import type { Attraction } from '../types';
import styles from '../styles/app.module.css';

export function NearbyModal() {
  const { modal, closeModal, openAttraction } = useModal();
  const { language } = useLanguage();
  const [items, setItems] = useState<Attraction[]>([]);
  const [loading, setLoading] = useState(false);
  const [message, setMessage] = useState('Получаем вашу геолокацию...');

  const open = modal.type === 'nearby';

  useEffect(() => {
    if (!open) return;
    setItems([]);
    setLoading(false);
    setMessage('Получаем вашу геолокацию...');

    if (!navigator.geolocation) {
      setMessage('Ваш браузер не поддерживает геолокацию.');
      return;
    }

    navigator.geolocation.getCurrentPosition(
      async (position) => {
        setLoading(true);
        try {
          const data = await getNearby({
            latitude: position.coords.latitude,
            longitude: position.coords.longitude,
            lang: language,
          });
          setItems(data);
          if (data.length === 0) {
            setMessage('Рядом с вами не найдено достопримечательностей (в радиусе 50 км).');
          }
        } catch {
          setMessage(t(language, 'load_error'));
        } finally {
          setLoading(false);
        }
      },
      () => {
        setMessage('Не удалось получить вашу геолокацию. Пожалуйста, разрешите доступ к местоположению.');
      },
    );
  }, [open, language]);

  if (!open) return null;

  return (
    <div id="nearbyModal" className={`${styles['modal']} ${styles['active']}`} onClick={(e) => { if (e.target === e.currentTarget) closeModal(); }}>
      <div className={styles['modal-content']}>
        <span className={styles['modal-close']} onClick={closeModal}>&times;</span>
        <h2>📍 Достопримечательности рядом</h2>
        <div className={styles['modal-body']} id="nearbyModalBody">
          {loading ? <Loading /> : null}
          {!loading && items.length === 0 ? <p>{message}</p> : null}
          {!loading && items.length > 0 ? items.map((attr) => (
            <div
              key={attr.id}
              style={{ padding: '1rem', borderBottom: '1px solid #eee', cursor: 'pointer' }}
              onClick={() => { closeModal(); openAttraction(attr.id); }}
            >
              <h4 style={{ marginBottom: '0.5rem', color: 'var(--primary-color)' }}>{attr.name}</h4>
              <p style={{ marginBottom: '0.5rem', color: '#666' }}>{attr.description ? `${attr.description.substring(0, 100)}...` : ''}</p>
              {attr.distance !== undefined ? <p style={{ color: 'var(--accent-color)', fontWeight: 600 }}>📍 {attr.distance} км от вас</p> : null}
            </div>
          )) : null}
        </div>
      </div>
    </div>
  );
}
