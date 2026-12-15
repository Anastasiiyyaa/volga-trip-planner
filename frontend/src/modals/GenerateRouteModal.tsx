import { useState } from 'react';
import { generateRoute } from '../api/routes';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useToast } from '../hooks/useToast';
import { regionTranslations, t } from '../utils/i18n';
import { REGIONS } from '../utils/constants';
import type { RegionId } from '../types';
import styles from '../styles/app.module.css';

export function GenerateRouteModal() {
  const { modal, closeModal, openGeneratedRoute } = useModal();
  const { language } = useLanguage();
  const { showToast } = useToast();
  const [region, setRegion] = useState<RegionId>('tatarstan');
  const [type, setType] = useState('archaeology');
  const [duration, setDuration] = useState('half_day');
  const [submitting, setSubmitting] = useState(false);

  const open = modal.type === 'generateRoute';
  if (!open) return null;

  const onGenerate = async () => {
    setSubmitting(true);
    closeModal();
    showToast(t(language, 'generating'));
    try {
      const route = await generateRoute({ region, type, duration, lang: language });
      openGeneratedRoute(route);
      showToast(t(language, 'route_generated'));
    } catch {
      showToast(t(language, 'route_error'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div id="generateRouteModal" className={`${styles['modal']} ${styles['active']}`} onClick={(e) => { if (e.target === e.currentTarget) closeModal(); }}>
      <div className={styles['modal-content']}>
        <span className={styles['modal-close']} onClick={closeModal}>&times;</span>
        <h2>✨ Генерация персонального маршрута</h2>
        <div className={styles['modal-body']}>
          <div className={styles['form-group']}>
            <label>Регион:</label>
            <select id="genRegion" className={styles['filter-select']} value={region} onChange={(e) => setRegion(e.target.value as RegionId)}>
              {REGIONS.map((r) => (
                <option key={r} value={r}>{regionTranslations[language][r]}</option>
              ))}
            </select>
          </div>

          <div className={styles['form-group']}>
            <label>Тип маршрута:</label>
            <select id="genType" className={styles['filter-select']} value={type} onChange={(e) => setType(e.target.value)}>
              <option value="archaeology">Археология</option>
              <option value="religion">Религия</option>
              <option value="ethno">Этнотуризм</option>
              <option value="family">Семейный</option>
              <option value="walking">Пеший</option>
              <option value="cycling">Велосипедный</option>
            </select>
          </div>

          <div className={styles['form-group']}>
            <label>Длительность:</label>
            <select id="genDuration" className={styles['filter-select']} value={duration} onChange={(e) => setDuration(e.target.value)}>
              <option value="half_day">Полдня</option>
              <option value="one_day">1 день</option>
              <option value="two_three_days">2-3 дня</option>
              <option value="week">Неделя</option>
            </select>
          </div>

          <button className={`${styles['btn']} ${styles['btn-primary']} ${styles['btn-block']}`} onClick={() => void onGenerate()} disabled={submitting} type="button">
            Сгенерировать маршрут
          </button>
        </div>
      </div>
    </div>
  );
}
