import { useEffect, useState } from "react";
import { api } from "@/services/api";

/** Fetches a photo as data, through the same client and error handling as every other request. */
export function useImageUrl(imageId: string) {
  const [state, setState] = useState<{ url: string | null; failed: boolean }>({ url: null, failed: false });

  useEffect(() => {
    let live = true;
    let created: string | null = null;
    setState({ url: null, failed: false });
    api.imageFile(imageId).then(
      (blob) => {
        if (!live) return;
        created = URL.createObjectURL(blob);
        setState({ url: created, failed: false });
      },
      () => {
        if (live) setState({ url: null, failed: true });
      },
    );
    return () => {
      live = false;
      if (created) URL.revokeObjectURL(created);
    };
  }, [imageId]);

  return state;
}
