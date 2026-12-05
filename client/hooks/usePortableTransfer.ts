import { useCallback, useState } from "react";
import {
  getPortableBundle,
  importPortableBundle,
  isPortableBundle,
  PortableRequestError,
  type PortableCharacter,
} from "../api/portable";

const MAX_BUNDLE_BYTES = 20 * 1024 * 1024;

function downloadBundle(bundle: object, name: string) {
  const file = new Blob([JSON.stringify(bundle, null, 2)], {
    type: "application/json",
  });
  const url = URL.createObjectURL(file);
  const anchor = document.createElement("a");
  anchor.href = url;
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "-") || "uwu";
  anchor.download = `${slug}.uwuchat.json`;
  document.body.appendChild(anchor);
  anchor.click();
  anchor.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

async function readBundle(file: File) {
  if (file.size > MAX_BUNDLE_BYTES) throw new Error("bundle-too-large");
  const value: unknown = JSON.parse(await file.text());
  if (!isPortableBundle(value)) throw new Error("invalid-bundle");
  return value;
}

export function usePortableTransfer(characters: PortableCharacter[]) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState("");

  const exportCharacter = useCallback(async (portableId: string) => {
    if (!portableId) return;
    setBusy(true);
    setMessage("");
    try {
      const bundle = await getPortableBundle(portableId);
      const name = characters.find(
        (item) => item.portable_id === portableId,
      )?.name ?? "uwu";
      downloadBundle(bundle, name);
      setMessage("UwU bundle downloaded.");
    } catch { setMessage("Could not export this UwU."); }
    finally { setBusy(false); }
  }, [characters]);

  const importFile = useCallback(async (file?: File) => {
    if (!file) return;
    setBusy(true);
    setMessage("");
    try {
      await importPortableBundle(await readBundle(file));
      setMessage("UwU imported. Reloading your character list…");
      window.setTimeout(() => window.location.reload(), 700);
    } catch (error) {
      setMessage(importErrorMessage(error));
    } finally { setBusy(false); }
  }, []);

  return { busy, message, exportCharacter, importFile };
}

function importErrorMessage(error: unknown): string {
  if (error instanceof PortableRequestError && error.status === 409) {
    return (
      "This bundle conflicts with different identity, memory, or " +
      "chat history on this instance."
    );
  }
  if (error instanceof Error && error.message === "bundle-too-large") {
    return "Choose a bundle smaller than 20 MiB.";
  }
  return "Could not import this file. Check that it is a valid UwU bundle.";
}
