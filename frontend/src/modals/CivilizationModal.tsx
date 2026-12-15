import { useEffect, useState } from 'react';
import { getCivilization } from '../api/civilizations';
import { Loading } from '../components/Loading';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { t } from '../utils/i18n';
import type { Civilization } from '../types';
import styles from '../styles/app.module.css';

export function CivilizationModal() {
  const { modal, closeModal } = useModal();
  const { language } = useLanguage();
  const [item, setItem] = useState<Civilization | null>(null);
  const [loading, setLoading] = useState(false);

  const open = modal.type === 'civilization';
  const id = open ? modal.id : null;

  useEffect(() => {
    if (!open || !id) return;
    let cancelled = false;
    setLoading(true);
    setItem(null);
    getCivilization(id, language)
      .then((data) => { if (!cancelled) setItem(data); })
      .catch(() => { if (!cancelled) setItem(null); })
      .finally(() => { if (!cancelled) setLoading(false); });
    return () => { cancelled = true; };
  }, [open, id, language]);

  if (!open) return null;

  return (
    <div id="civilizationModal" className={`${styles['modal']} ${styles['active']}`} onClick={(e) => { if (e.target === e.currentTarget) closeModal(); }}>
      <div className={`${styles['modal-content']} ${styles['modal-large']}`}>
        <span className={styles['modal-close']} onClick={closeModal}>&times;</span>
        <div className={styles['modal-body']} id="civilizationModalBody">
          {loading || !item ? <Loading /> : (
            <>
              {item.photo ? <img src={`/images/civilizations/${item.photo}`} className={styles['modal-image']} alt={item.name} onError={(e) => { e.currentTarget.style.display = 'none'; }} /> : null}
              <h2>{item.name}</h2>
              {item.period ? <div className={styles['modal-section']}><h3>📅 {t(language, 'era')}</h3><p>{item.period}</p></div> : null}
              <div className={styles['modal-section']}><h3>{t(language, 'description')}</h3><p>{item.description || ''}</p></div>
              {item.territory ? <div className={styles['modal-section']}><h3>{t(language, 'territory')}</h3><p>{item.territory}</p></div> : null}
              {item.key_sites ? <div className={styles['modal-section']}><h3>{t(language, 'key_sites')}</h3><p>{item.key_sites}</p></div> : null}
              {item.sources ? <div className={styles['modal-section']}><h3>{t(language, 'sources')}</h3><p>{item.sources}</p></div> : null}
              {item.literature ? <div className={styles['modal-section']}><h3>{t(language, 'literature')}</h3><p>{item.literature}</p></div> : null}
            </>
          )}
        </div>
      </div>
    </div>
  );
}
