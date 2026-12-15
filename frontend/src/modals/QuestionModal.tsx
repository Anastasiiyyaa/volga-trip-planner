import { useState } from 'react';
import { askQuestion, rateAnswer } from '../api/question';
import { useLanguage } from '../hooks/useLanguage';
import { useModal } from '../hooks/useModal';
import { useToast } from '../hooks/useToast';
import { t } from '../utils/i18n';
import styles from '../styles/app.module.css';

const CRITERIA = [
  { key: 'relevance', label: '1. Ответ соответствует вопросу?' },
  { key: 'accuracy', label: '2. Информация точная и достоверная?' },
  { key: 'completeness', label: '3. Ответ достаточно полный?' },
  { key: 'clarity', label: '4. Ответ понятный и хорошо изложен?' },
  { key: 'usefulness', label: '5. Можно применить на практике?' },
] as const;

type CriterionKey = (typeof CRITERIA)[number]['key'];

export function QuestionModal() {
  const { modal, closeModal } = useModal();
  const { language } = useLanguage();
  const { showToast } = useToast();
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showRating, setShowRating] = useState(false);
  const [ratings, setRatings] = useState<Partial<Record<CriterionKey, number>>>({});
  const [userName, setUserName] = useState('');
  const [lastQuestion, setLastQuestion] = useState('');
  const [lastAnswer, setLastAnswer] = useState('');

  const open = modal.type === 'question';
  if (!open) return null;

  const onAsk = async () => {
    const q = question.trim();
    if (!q) {
      showToast('Пожалуйста, введите вопрос');
      return;
    }
    setLoading(true);
    setError(null);
    setAnswer('');
    setShowRating(false);
    setRatings({});
    try {
      const data = await askQuestion(q, language);
      if (data.error) {
        setError(data.error);
      } else {
        const ans = data.answer || '';
        setAnswer(ans);
        setLastQuestion(q);
        setLastAnswer(ans);
        setShowRating(true);
      }
    } catch {
      setError('Ошибка получения ответа. Попробуйте позже.');
    } finally {
      setLoading(false);
    }
  };

  const onRate = async () => {
    for (const c of CRITERIA) {
      if (!ratings[c.key]) {
        showToast(`Пожалуйста, оцените критерий "${c.key}"`);
        return;
      }
    }
    try {
      await rateAnswer({
        question: lastQuestion,
        answer: lastAnswer,
        relevance: ratings.relevance || 0,
        accuracy: ratings.accuracy || 0,
        completeness: ratings.completeness || 0,
        clarity: ratings.clarity || 0,
        usefulness: ratings.usefulness || 0,
        user_id: userName.trim() || 'anonymous',
      });
      showToast('Спасибо за оценку!');
      setShowRating(false);
    } catch {
      showToast('Ошибка сети');
    }
  };

  return (
    <div id="questionModal" className={`${styles['modal']} ${styles['active']}`} onClick={(e) => { if (e.target === e.currentTarget) closeModal(); }}>
      <div className={styles['modal-content']}>
        <span className={styles['modal-close']} onClick={closeModal}>&times;</span>
        <h2>❓ Задайте вопрос AI-помощнику</h2>
        <div className={styles['modal-body']}>
          <div className={styles['form-group']}>
            <textarea
              id="questionInput"
              className={styles['question-input']}
              placeholder={t(language, 'ask_placeholder')}
              rows={4}
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
            />
          </div>
          <button className={`${styles['btn']} ${styles['btn-primary']} ${styles['btn-block']}`} onClick={() => void onAsk()} type="button">
            Получить ответ
          </button>
          <div id="questionAnswer" className={`${styles['question-answer']} ${(loading || answer || error) ? styles['active'] : ''}`}>
            {loading ? <div className={styles['loading']}><div className={styles['spinner']}></div></div> : null}
            {!loading && error ? <p style={{ color: '#d32f2f' }}>❌ {error}</p> : null}
            {!loading && answer ? <><p><strong>Ответ:</strong></p><p>{answer}</p></> : null}
          </div>
          <div id="ratingBlock" className={styles['rating-block']} style={{ display: showRating ? 'block' : 'none' }}>
            <hr />
            <h3>Оцените ответ AI</h3>
            <div className={styles['rating-criteria']}>
              {CRITERIA.map((criterion) => (
                <div className={styles['rating-item']} data-criterion={criterion.key} key={criterion.key}>
                  <span>{criterion.label}</span>
                  <div className={styles['stars']}>
                    {[1, 2, 3, 4, 5].map((value) => (
                      <span
                        key={value}
                        data-value={value}
                        className={(ratings[criterion.key] ?? 0) >= value ? styles['selected'] : ''}
                        onClick={() => setRatings((prev) => ({ ...prev, [criterion.key]: value }))}
                      >
                        ★
                      </span>
                    ))}
                  </div>
                </div>
              ))}
            </div>
            <div className={styles['form-group']}>
              <label>Ваше имя (необязательно):</label>
              <input type="text" id="ratingUserName" placeholder="Имя или email" value={userName} onChange={(e) => setUserName(e.target.value)} />
            </div>
            <button className={`${styles['btn']} ${styles['btn-primary']}`} onClick={() => void onRate()} type="button">Отправить оценку</button>
          </div>
        </div>
      </div>
    </div>
  );
}
