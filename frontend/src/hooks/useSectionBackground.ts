import { useEffect, type RefObject } from 'react';

export function useSectionBackground(
  ref: RefObject<HTMLElement | null>,
  imagePath: string | null,
): void {
  useEffect(() => {
    const section = ref.current;
    if (!section || !imagePath) return;
    const img = new Image();
    img.onload = () => {
      section.style.backgroundImage = `url('${imagePath}')`;
      section.style.backgroundSize = 'cover';
      section.style.backgroundPosition = 'center';
      section.style.backgroundAttachment = 'fixed';
    };
    img.onerror = () => {
      /* file not found - keep default */
    };
    img.src = imagePath;
    return () => {
      // no-op: next page manages its own background
    };
  }, [ref, imagePath]);
}
