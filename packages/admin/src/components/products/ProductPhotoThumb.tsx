import { useEffect, useState } from 'react';
import { useHubPhotoUrl } from '../../lib/hub-photo';
import { Spinner } from '../ui/Spinner';

interface Props {
  productId: string;
  hasHubPhoto: boolean;
  alt: string;
}

export function ProductPhotoThumb({ productId, hasHubPhoto, alt }: Props) {
  const { url, loading, retry } = useHubPhotoUrl(productId, hasHubPhoto);
  const [imgFailed, setImgFailed] = useState(false);

  useEffect(() => {
    setImgFailed(false);
  }, [url, productId]);

  if (!hasHubPhoto) {
    return (
      <div className="flex h-10 w-10 items-center justify-center rounded-md bg-slate-100 text-sm text-slate-300">
        —
      </div>
    );
  }

  if (loading && !url) {
    return (
      <div className="flex h-10 w-10 items-center justify-center rounded-md bg-slate-100">
        <Spinner className="h-4 w-4" />
      </div>
    );
  }

  if (!url || imgFailed) {
    return (
      <button
        type="button"
        className="flex h-10 w-10 items-center justify-center rounded-md bg-slate-100 text-sm text-slate-400 hover:bg-slate-200"
        title="Reload photo"
        onClick={() => {
          setImgFailed(false);
          void retry();
        }}
      >
        📷
      </button>
    );
  }

  return (
    <img
      src={url}
      alt={alt}
      className="h-10 w-10 rounded-md border border-slate-200 object-cover"
      onError={() => {
        setImgFailed(true);
        void retry();
      }}
    />
  );
}
