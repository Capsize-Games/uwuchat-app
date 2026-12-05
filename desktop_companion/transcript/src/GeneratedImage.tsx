import React from "react";
import { Copy, Download, X } from "lucide-react";

declare global {
  interface Window {
    nativeImages?: {
      saveImage: (dataUrl: string, name: string) => void;
      copyImage: (dataUrl: string, callback: (copied: boolean) => void) => void;
    };
  }
}

type Props = {
  dataUrl: string;
  imageId: string;
  prompt?: string;
};

function fileName(imageId: string): string {
  const leaf =
    imageId.split("/").pop() || "generated-image.png";
  return leaf.endsWith(".png") ? leaf : `${leaf}.png`;
}

export default function GeneratedImage(
  { dataUrl, imageId, prompt }: Props,
) {
  const [open, setOpen] = React.useState(false);
  const [copied, setCopied] = React.useState(false);
  React.useEffect(() => {
    if (!open) return undefined;
    const onKey = (event: KeyboardEvent) => {
      if (event.key === "Escape") setOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () =>
      window.removeEventListener("keydown", onKey);
  }, [open]);
  const name = fileName(imageId);
  const label = prompt || "Generated image";
  function copyImage() {
    window.nativeImages?.copyImage(dataUrl, (success) => {
      setCopied(success);
      if (success) window.setTimeout(() => setCopied(false), 1400);
    });
  }
  function saveImage() {
    window.nativeImages?.saveImage(dataUrl, name);
  }
  return (
    <>
      <div className="gen-image-frame">
        <button type="button" className="gen-image-thumb"
          onClick={() => setOpen(true)}
          aria-label={`Open full size: ${label}`}>
          <img src={dataUrl} alt={label} />
        </button>
        <div className="gen-image-actions inline">
          <button type="button" onClick={copyImage}
            aria-label="Copy image" title={copied ? "Image copied" : "Copy image"}>
            <Copy size={13} aria-hidden="true" />
          </button>
          <button type="button" onClick={saveImage}
            aria-label="Download image" title="Download image">
            <Download size={13} aria-hidden="true" />
          </button>
        </div>
      </div>
      {open && (
        <div className="gen-image-lightbox" role="dialog" aria-modal="true"
          aria-label={label} onClick={(event) => {
            if (event.target === event.currentTarget) setOpen(false);
          }}>
          <img src={dataUrl} alt={label} />
          <div className="gen-image-actions">
            <button type="button" onClick={copyImage}
              aria-label="Copy image" title={copied ? "Image copied" : "Copy image"}>
              <Copy size={14} aria-hidden="true" />
            </button>
            <button type="button" onClick={saveImage}
              aria-label="Download image" title="Download image">
              <Download size={14} aria-hidden="true" />
            </button>
            <button type="button" className="close-image"
              onClick={() => setOpen(false)}
              aria-label="Close image" title="Close image">
              <X size={14} aria-hidden="true" />Close
            </button>
          </div>
        </div>
      )}
    </>
  );
}
