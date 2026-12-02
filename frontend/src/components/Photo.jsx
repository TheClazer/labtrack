import { useEffect, useState } from 'react';
import { token } from '../lib/api';

// Photos live in MongoDB GridFS behind an authenticated endpoint, so fetch them as blobs.
export default function Photo({ id, alt }) {
  const [src, setSrc] = useState(null);
  useEffect(() => {
    let url;
    fetch(`/api/photos/${id}`, { headers: { Authorization: `Bearer ${token.get()}` } })
      .then(r => (r.ok ? r.blob() : null))
      .then(b => { if (b) { url = URL.createObjectURL(b); setSrc(url); } });
    return () => url && URL.revokeObjectURL(url);
  }, [id]);
  return (
    <a href={src ?? undefined} target="_blank" rel="noreferrer" className="block aspect-[4/3] rounded-md overflow-hidden bg-wash border border-rule">
      {src && <img src={src} alt={alt} className="w-full h-full object-cover" />}
    </a>
  );
}
