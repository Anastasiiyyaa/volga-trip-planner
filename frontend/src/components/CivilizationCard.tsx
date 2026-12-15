import { useLanguage } from '../hooks/useLanguage';
import { t } from '../utils/i18n';
import type { Civilization } from '../types';
import styles from '../styles/app.module.css';

interface Props {
  civ: Civilization;
  onOpen: (id: string) => void;
}

export function CivilizationCard({ civ, onOpen }: Props) {
  const { language } = useLanguage();
  return (
    <div className={styles['civilization-card']} style={{ cursor: 'pointer' }} onClick={() => onOpen(civ.id)}>
      <img
        src={`/images/civilizations/${civ.photo || 'default.jpg'}`}
        className={styles['card-image']}
        alt={civ.name}
        onError={(e) => {
          e.currentTarget.src =
            'data:image/svg+xml,<svg xmlns=%22http://www.w3.org/2000/svg%22 width=%22400%22 height=%22200%22><rect fill=%22%238B4513%22 width=%22400%22 height=%22200%22/><text x=%2250%25%22 y=%2250%25%22 dominant-baseline=%22middle%22 text-anchor=%22middle%22 fill=%22white%22 font-size=%2220%22>🏛️</text></svg>';
        }}
      />
      <div className={styles['card-content']}>
        <h3 className={styles['card-title']}>{civ.name}</h3>
        <div className={styles['card-meta']}>
          {civ.period ? <span className={styles['card-tag']}>📅 {civ.period}</span> : null}
        </div>
        <p className={styles['card-description']}>
          {civ.description ? `${civ.description.substring(0, 150)}...` : ''}
        </p>
        <button
          className={`${styles['btn']} ${styles['btn-primary']} ${styles['mt-2']}`}
          style={{ width: '100%' }}
          onClick={(e) => {
            e.stopPropagation();
            onOpen(civ.id);
          }}
          type="button"
        >
          {t(language, 'details')}
        </button>
      </div>
    </div>
  );
}
