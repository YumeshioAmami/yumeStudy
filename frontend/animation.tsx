import { useEffect, useRef, useState } from 'react';

export function Animation({ src, label }: { src: string; label: string }) {
  const [playing, setPlaying] = useState(false);
  const [poster, setPoster] = useState('');
  const image = useRef<HTMLImageElement>(null);

  useEffect(() => {
    let active = true;
    const frame = new Image();
    frame.onload = () => {
      if (!active) return;
      const canvas = document.createElement('canvas');
      canvas.width = frame.naturalWidth;
      canvas.height = frame.naturalHeight;
      canvas.getContext('2d')?.drawImage(frame, 0, 0);
      setPoster(canvas.toDataURL());
    };
    frame.src = src;
    return () => { active = false; };
  }, [src]);

  return <span className="animation">
    <span className="animation-controls">
      <span>{label || '讲解动画'}</span>
      <button type="button" aria-pressed={playing} onClick={() => {
        if (playing && image.current) {
          const canvas = document.createElement('canvas');
          canvas.width = image.current.naturalWidth;
          canvas.height = image.current.naturalHeight;
          canvas.getContext('2d')?.drawImage(image.current, 0, 0);
          setPoster(canvas.toDataURL());
        }
        setPlaying(!playing);
      }}>{playing ? '暂停' : '播放'}</button>
    </span>
    {(playing || poster) && <img ref={image} src={playing ? src : poster} alt={label} />}
  </span>;
}
