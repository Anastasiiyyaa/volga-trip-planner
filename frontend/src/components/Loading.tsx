import styles from '../styles/app.module.css';

export function Loading() {
  return (
    <div className={styles['loading']}>
      <div className={styles['spinner']}></div>
    </div>
  );
}
