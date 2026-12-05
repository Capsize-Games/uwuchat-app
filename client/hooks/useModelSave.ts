import { useCallback } from "react";
import {
  checkOllama,
  type ModelChoiceInput,
} from "../api/modelSetup";
import { useModelSetup } from "./useModelSetup";

type Setup = ReturnType<typeof useModelSetup>;

const FALLBACK =
  "Could not save. Check what you typed, then try again.";
const NO_REACH =
  "Could not reach Ollama at that address. " +
  "Make sure Ollama is open, then try again.";

function saveErrorText(err: unknown): string {
  if (!(err instanceof Error) || !err.message) return FALLBACK;
  const text = err.message;
  if (text.startsWith("Request timed out")) return FALLBACK;
  if (text.startsWith("RPC error")) return FALLBACK;
  if (text.startsWith("WebSocket")) return FALLBACK;
  return text;
}

async function ollamaReady(s: Setup): Promise<boolean> {
  try {
    const probe = await checkOllama(s.baseUrl);
    if (!probe.ok) { s.setNote(NO_REACH); return false; }
    if (probe.models.length === 0) {
      s.setNote(
        "Ollama is there, but it has no models yet. " +
        "Add one first, then save again.",
      );
      return false;
    }
    return true;
  } catch {
    s.setNote(NO_REACH);
    return false;
  }
}

export function useModelSave(s: Setup): () => Promise<void> {
  return useCallback(async () => {
    const hasSavedKey = Boolean(s.saved?.has_api_key);
    if (s.choice === "openrouter" && !s.key && !hasSavedKey) {
      s.setNote("Add your OpenRouter key to use the online choice.");
      return;
    }
    s.setBusy(true); s.setNote("");
    try {
      if (s.choice === "ollama" && !(await ollamaReady(s))) return;
      const input: ModelChoiceInput = {
        provider: s.choice, model: s.model, base_url: s.baseUrl,
      };
      if (s.key) input.api_key = s.key;
      const next = await s.saveModelSetup(input);
      s.setSaved(next); s.setKey(""); s.setNote("Saved.");
    } catch (err) {
      s.setNote(saveErrorText(err));
    } finally {
      s.setBusy(false);
    }
  }, [s]);
}
