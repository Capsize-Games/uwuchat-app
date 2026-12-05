import { useCallback, useEffect, useState } from "react";
import {
  checkOllama,
  getModelSetup,
  saveModelSetup,
  type ModelChoiceId,
  type ModelSetup,
} from "../api/modelSetup";

export type SetupLoad = "loading" | "ready" | "not-local";

export function useModelSetup() {
  const [load, setLoad] = useState<SetupLoad>("loading");
  const [saved, setSaved] = useState<ModelSetup | null>(null);
  const [choice, setChoice] = useState<ModelChoiceId>("none");
  const [model, setModel] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [key, setKey] = useState("");
  const [models, setModels] = useState<string[]>([]);
  const [found, setFound] = useState<boolean | null>(null);
  const [busy, setBusy] = useState(false);
  const [note, setNote] = useState("");
  useEffect(() => {
    let gone = false;
    getModelSetup()
      .then((s) => {
        if (gone) return;
        setSaved(s); setChoice(s.provider); setModel(s.model);
        setBaseUrl(s.base_url); setLoad("ready");
      })
      .catch(() => { if (!gone) setLoad("not-local"); });
    return () => { gone = true; };
  }, []);
  const check = useCallback(async (url: string) => {
    setBusy(true); setNote("");
    try {
      const r = await checkOllama(url);
      setFound(r.ok); setModels(r.models);
      if (r.ok && r.models.length > 0) setModel((m) => m || r.models[0]);
    } catch { setFound(false); setModels([]); }
    setBusy(false);
  }, []);
  return {
    load, saved, choice, setChoice, model, setModel, baseUrl,
    setBaseUrl, key, setKey, models, found, busy, note, setNote,
    check, saveModelSetup, setSaved, setBusy,
  };
}
