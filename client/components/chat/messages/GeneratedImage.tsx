import { useEffect, useState } from "react";
import { fetchGeneratedImageObjectUrl } from "../../../api/generatedImages";
import styles from "./GeneratedImage.module.css";

interface GeneratedImageProps {
  imageId: string;
  prompt?: string;
}

export default function GeneratedImage({
  imageId,
  prompt,
}: GeneratedImageProps) {
  const [src, setSrc] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    let objectUrl: string | null = null;
    fetchGeneratedImageObjectUrl(imageId)
      .then((url) => {
        if (cancelled) {
          URL.revokeObjectURL(url);
          return;
        }
        objectUrl = url;
        setSrc(url);
      })
      .catch(() => {
        if (!cancelled) setSrc(null);
      });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [imageId]);

  if (!src) return null;
  return (
    <img
      className={styles.image}
      src={src}
      alt={prompt || "Generated image"}
    />
  );
}
