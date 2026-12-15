import { useToast } from '../hooks/useToast';
import styles from '../styles/app.module.css';

export function Toast() {
  const { message, visible } = useToast();
  return (
    <div id="toast" className={`${styles['toast']} ${visible ? styles['active'] : ''}`}>
      {message}
    </div>
  );
}
