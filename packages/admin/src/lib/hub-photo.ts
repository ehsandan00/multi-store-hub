import { useEffect, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { productsApi } from './api';

export const hubPhotoQueryKey = (productId: string) => ['hub-photo', productId] as const;

async function fetchHubPhotoBlob(productId: string): Promise<Blob> {
  const blob = await productsApi.hubPhotoBlob(productId);
  if (blob.type.includes('json') || (blob.size > 0 && blob.size < 64 && !blob.type.startsWith('image/'))) {
    const text = await blob.text();
    try {
      const err = JSON.parse(text) as { message?: string };
      throw new Error(err.message ?? 'Hub photo unavailable');
    } catch (e) {
      if (e instanceof Error && !e.message.includes('JSON')) throw e;
      throw new Error('Hub photo unavailable');
    }
  }
  return blob;
}

export function useHubPhotoUrl(productId: string | undefined, enabled: boolean) {
  const [url, setUrl] = useState<string | null>(null);

  const query = useQuery({
    queryKey: hubPhotoQueryKey(productId ?? ''),
    queryFn: () => fetchHubPhotoBlob(productId!),
    enabled: Boolean(productId) && enabled,
    staleTime: 5 * 60_000,
    gcTime: 10 * 60_000,
    retry: 2,
    retryDelay: (attempt) => Math.min(1000 * 2 ** attempt, 5000),
  });

  useEffect(() => {
    if (!query.data) {
      setUrl(null);
      return;
    }
    const objectUrl = URL.createObjectURL(query.data);
    setUrl(objectUrl);
    return () => URL.revokeObjectURL(objectUrl);
  }, [query.data]);

  return {
    url,
    loading: query.isLoading || (query.isFetching && !url),
    error: query.error,
    retry: () => query.refetch(),
  };
}
