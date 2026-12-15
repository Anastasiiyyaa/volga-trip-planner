import { useRef } from 'react';
import { useNavigate } from 'react-router-dom';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useSectionBackground } from '../hooks/useSectionBackground';
import { t } from '../utils/i18n';
import styles from '../styles/app.module.css';

export function HomePage() {
  const { language } = useLanguage();
  const navigate = useNavigate();
  const { openNearby, openQuestion } = useModal();
  const sectionRef = useRef<HTMLElement | null>(null);
  useSectionBackground(sectionRef, '/images/glav.jpg');

  return (
    <section id="home" className={`${styles['section']} ${styles['hero-section']}`} ref={sectionRef} style={{ display: 'flex' }}>
      <div className={styles['hero-overlay']}></div>
      <div className={styles['hero-content']}>
        <h1 className={styles['hero-title']}>{t(language, 'hero_title')}</h1>
        <p className={styles['hero-subtitle']}>{t(language, 'hero_subtitle')}</p>

        <div className={styles['hero-features']}>
          <div className={styles['feature-card']}>
            <div className={styles['feature-icon']}>🏛️</div>
            <h3>{t(language, 'hero_attractions')}</h3>
            <p>{t(language, 'hero_attractions_sub')}</p>
          </div>
          <div className={styles['feature-card']}>
            <div className={styles['feature-icon']}>🗺️</div>
            <h3>{t(language, 'routes')}</h3>
            <p>{t(language, 'hero_routes')}</p>
          </div>
          <div className={styles['feature-card']}>
            <div className={styles['feature-icon']}>🎧</div>
            <h3>{t(language, 'hero_audio')}</h3>
            <p>{t(language, 'hero_audio_sub')}</p>
          </div>
          <div className={styles['feature-card']}>
            <div className={styles['feature-icon']}>❓</div>
            <h3>{t(language, 'hero_ai')}</h3>
            <p>{t(language, 'hero_ai_sub')}</p>
          </div>
        </div>

        <div className={styles['hero-actions']}>
          <button className={`${styles['btn']} ${styles['btn-primary']}`} onClick={() => navigate('/regions')} data-i18n="explore" type="button">
            {t(language, 'explore')}
          </button>
          <button className={`${styles['btn']} ${styles['btn-secondary']}`} onClick={openNearby} data-i18n="nearby" type="button">
            {t(language, 'nearby')}
          </button>
          <button className={`${styles['btn']} ${styles['btn-secondary']}`} onClick={openQuestion} data-i18n="ask" type="button">
            {t(language, 'ask')}
          </button>
        </div>
      </div>
    </section>
  );
}
