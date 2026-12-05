import type { RefObject, MutableRefObject } from "react";
import { useTranslation } from "react-i18next";
import type { ChatPanel } from "../types";
import type { useLLMWebSocket } from "@/features/llm/useLLMWebSocket";
import CodeModePicker from "./CodeModePicker";
import DevModeBar from "./DevModeBar";
import type { CodeModeSlug } from "../../../api/codeMode";
import ChatComposerPresentation from "./ChatComposerPresentation";
import ChatModelPicker from "./ModelPicker";
import type { ChatModelsState } from "../../../hooks/useChatModels";
const MAX_INPUT_CHARS = 2000;

interface ChatInputAreaProps {
  input: string; setInput: (v: string) => void;
  handleKeyDown: (e: React.KeyboardEvent<HTMLTextAreaElement>) => void;
  handleTextareaResize: (e: React.MouseEvent) => void;
  textareaDrag: MutableRefObject<boolean>; textareaH: number;
  inputAreaRef: RefObject<HTMLDivElement | null>;
  llm: ReturnType<typeof useLLMWebSocket>;
  openPanel: ChatPanel; togglePanel: (panel: NonNullable<ChatPanel>) => void;
  ttsOn: boolean; sttOn: boolean;
  onToggleTts?: () => void; onToggleStt?: () => void;
  handleSend: () => Promise<void>; handleCancel: () => void;
  blocked?: boolean; quotaExhausted?: boolean;
  loading?: boolean;
  conversationId?: number | null;
  chatbotId?: number | null;
  chatModels: ChatModelsState;
  codeMode: {
    enabled: boolean;
    mode: CodeModeSlug;
    pending: boolean;
    loading: boolean;
    select: (mode: CodeModeSlug | null) => void;
  };
}

export default function ChatInputArea({
  input, setInput, handleKeyDown, inputAreaRef, llm,
  handleSend, handleCancel, blocked, quotaExhausted, loading,
  codeMode, chatModels, conversationId = null, chatbotId = null,
}: ChatInputAreaProps) {
  const { t } = useTranslation();
  if (loading) return null;
  const exhaustedClass = quotaExhausted ? " chat-input-exhausted" : "";
  return (
    <>
      {quotaExhausted && (
        <style>{`.chat-input-exhausted textarea:focus { outline: 2px solid rgba(239,68,68,0.45) !important; }`}</style>
      )}
      <ChatComposerPresentation
        input={input}
        setInput={setInput}
        onSend={handleSend}
        onCancel={handleCancel}
        onKeyDown={handleKeyDown}
        placeholder={t("chat.type_message")}
        blocked={blocked}
        blockedPlaceholder={t("chat.blocked_placeholder")}
        blockedLabel={t("chat.blocked_label")}
        disabled={loading}
        streaming={llm.streaming}
        maxInputChars={MAX_INPUT_CHARS}
        wrapperRef={inputAreaRef}
        className={`chat-input-area${exhaustedClass}`}
        modelPicker={
          <ChatModelPicker
            models={chatModels.models}
            selectedModel={chatModels.selected}
            defaultModel={chatModels.defaultModel}
            loading={chatModels.loading}
            saving={chatModels.saving}
            error={chatModels.error}
            onSelect={chatModels.select}
            onRetry={chatModels.refresh}
            labels={{
              label: t("chat.model_picker.label", "Model"),
              search: t("chat.model_picker.search", "Search models"),
              defaultChoice: t("chat.model_picker.default", "Use default"),
              defaultValue: t("chat.model_picker.default_value", "Default"),
              loading: t("chat.model_picker.loading", "Loading models…"),
              noModels: t("chat.model_picker.no_models", "No models available."),
              noResults: t("chat.model_picker.no_results", "No matching models."),
              retry: t("chat.model_picker.retry", "Retry"),
              saving: t("chat.model_picker.saving", "Saving…"),
              refine: t("chat.model_picker.refine", "Showing the first 100 matches. Search to narrow the list."),
            }}
          />
        }
        footerStart={
          <>
            <CodeModePicker
              enabled={codeMode.enabled}
              mode={codeMode.mode}
              pending={codeMode.pending}
              loading={codeMode.loading}
              onSelect={codeMode.select}
            />
            <DevModeBar
              conversationId={conversationId}
              chatbotId={chatbotId}
            />
          </>
        }
        sendLabel={t("chat.send_message", "Send message")}
        cancelLabel={t("chat.cancel", "Cancel")}
      />
    </>
  );
}
