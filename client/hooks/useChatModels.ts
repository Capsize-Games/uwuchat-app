import { useCallback, useEffect, useState } from "react";
import { listChatModels, saveChatModel, type ChatModel } from "../api/chatModels";

export interface ChatModelsState {
  models: ChatModel[];
  selected: string | null;
  defaultModel: string | null;
  loading: boolean;
  saving: boolean;
  error: string | null;
  refresh: () => Promise<void>;
  select: (model: string) => Promise<void>;
}

export function useChatModels(): ChatModelsState {
  const [models, setModels] = useState<ChatModel[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [defaultModel, setDefaultModel] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const result = await listChatModels();
      setModels(result.models ?? []);
      setSelected(result.selected ?? null);
      setDefaultModel(result.default ?? null);
    } catch {
      setError("Could not load models.");
    } finally {
      setLoading(false);
    }
  }, []);

  const select = useCallback(async (model: string) => {
    setSaving(true);
    setError(null);
    try {
      const result = await saveChatModel(model);
      setSelected(result.selected ?? null);
    } catch {
      setError("Could not save the model selection.");
    } finally {
      setSaving(false);
    }
  }, []);

  useEffect(() => {
    void refresh();
  }, [refresh]);

  return { models, selected, defaultModel, loading, saving, error, refresh, select };
}
