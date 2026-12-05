import { useEffect, useMemo, useRef, useState } from "react";
import type { ChatModel } from "../../../api/chatModels";
import styles from "./ModelPicker.module.css";

export interface ModelPickerLabels {
  label: string;
  search: string;
  defaultChoice: string;
  defaultValue: string;
  loading: string;
  noModels: string;
  noResults: string;
  retry: string;
  saving: string;
  refine: string;
}

const DEFAULT_LABELS: ModelPickerLabels = {
  label: "Model",
  search: "Search models",
  defaultChoice: "Use default",
  defaultValue: "Default",
  loading: "Loading models…",
  noModels: "No models available.",
  noResults: "No matching models.",
  retry: "Retry",
  saving: "Saving…",
  refine: "Showing the first 100 matches. Search to narrow the list.",
};

const MAX_VISIBLE_MODELS = 100;

function modelName(models: ChatModel[], id: string | null): string {
  if (!id) return "";
  return models.find((model) => model.model_id === id)?.display_name || id;
}

function filterModels(models: ChatModel[], query: string): ChatModel[] {
  const term = query.trim().toLocaleLowerCase();
  if (!term) return models;
  return models.filter((model) =>
    `${model.display_name} ${model.model_id}`.toLocaleLowerCase().includes(term),
  );
}

export default function ModelPicker({
  models, selectedModel, defaultModel, loading = false, saving = false,
  error = null, onSelect, onRetry, labels = DEFAULT_LABELS,
}: {
  models: ChatModel[];
  selectedModel: string | null;
  defaultModel: string | null;
  loading?: boolean;
  saving?: boolean;
  error?: string | null;
  onSelect: (model: string) => void;
  onRetry?: () => void;
  labels?: ModelPickerLabels;
}) {
  const [open, setOpen] = useState(false);
  const [query, setQuery] = useState("");
  const container = useRef<HTMLDivElement>(null);
  const results = useMemo(() => filterModels(models, query), [models, query]);
  const visible = results.slice(0, MAX_VISIBLE_MODELS);
  const shown = selectedModel ?? defaultModel;
  const shownName = modelName(models, shown);
  const shownLabel = selectedModel
    ? shownName
    : shownName
      ? `${labels.defaultValue}: ${shownName}`
      : labels.label;

  useEffect(() => {
    if (!open) return;
    const outside = (event: MouseEvent) => {
      if (!container.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("mousedown", outside);
    return () => document.removeEventListener("mousedown", outside);
  }, [open]);

  const choose = (model: string) => {
    onSelect(model);
    setOpen(false);
    setQuery("");
  };

  return (
    <div ref={container} className={styles.container}>
      <button type="button" className={styles.trigger} disabled={loading || saving}
        aria-label={labels.label} aria-expanded={open} onClick={() => setOpen(!open)}
        title={shownName || labels.label}>
        <span>{loading ? labels.loading : shownLabel}</span>
        <span aria-hidden="true">⌄</span>
      </button>
      {open && <div className={styles.menu} role="dialog" aria-label={labels.label}>
        <input autoFocus type="search" value={query} placeholder={labels.search}
          aria-label={labels.search} onChange={(event) => setQuery(event.target.value)} />
        <div className={styles.options} role="listbox" aria-label={labels.label}>
          <button type="button" role="option" aria-selected={!selectedModel}
            className={styles.option} onClick={() => choose("")}>
            <span>{labels.defaultChoice}</span><small>{defaultModel}</small>
          </button>
          {visible.map((model) => <button type="button" role="option"
            aria-selected={selectedModel === model.model_id} className={styles.option}
            key={model.model_id} onClick={() => choose(model.model_id)}>
            <span>{model.display_name || model.model_id}</span><small>{model.model_id}</small>
          </button>)}
          {!loading && models.length === 0 && !error && <p>{labels.noModels}</p>}
          {!loading && models.length > 0 && results.length === 0 && <p>{labels.noResults}</p>}
          {results.length > visible.length && <p>{labels.refine}</p>}
        </div>
        {saving && <span className={styles.status} role="status">{labels.saving}</span>}
        {error && <div className={styles.error} role="alert">{error}
          {onRetry && <button type="button" onClick={onRetry}>{labels.retry}</button>}
        </div>}
      </div>}
    </div>
  );
}
