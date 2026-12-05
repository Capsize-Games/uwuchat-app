import React from "react";
import { createRoot } from "react-dom/client";
import { Brain, Image, Search, Wrench } from "lucide-react";
import ChatMarkdown from "@/components/markdown/ChatMarkdown";
import ChatComposerPresentation from "@uwu-composer";
import ChatModelPicker from "@uwu-model-picker";
import AlertIcon from "./AlertIcon";
import Avatar from "./Avatar";
import MessageRow from "./MessageRow";
import type { Message } from "./types";
import ResponseControls from "./ResponseControls";
import "./transcript.css";

type ChatModel = { model_id: string; display_name: string };
type Payload = {
  messages: Message[]; bot_name: string; user_name: string;
  composer_busy?: boolean; cancel_available?: boolean; thinking?: boolean;
  thinking_statuses?: string[]; streaming_text?: string;
  send_error?: string;
  profile_picture?: string;
  reasoning_effort?: string;
  models?: ChatModel[]; selected_model?: string | null;
  default_model?: string | null; models_loading?: boolean;
  models_saving?: boolean; model_error?: string;
  composer_height?: number;
};

function clampComposerHeight(value: number): number {
  const maximum = Math.max(72, Math.min(420, Math.floor(window.innerHeight * 0.68)));
  return Math.max(72, Math.min(maximum, value));
}
declare global {
  interface Window {
    renderTranscript: (payload: string) => void;
    clearNativeComposer: () => void;
    nativeComposer?: {
      sendMessage: (text: string) => void;
      selectModel: (model: string) => void;
      loadModels: () => void;
      cancelMessage: () => void;
      updateResponseSettings: (effort: string) => void;
      updateComposerHeight: (height: number) => void;
    };
    nativeImages?: {
      saveImage: (dataUrl: string, name: string) => void;
      copyImage: (dataUrl: string, callback: (copied: boolean) => void) => void;
    };
    nativeMessages?: {
      deleteMessage: (conversationRowId: number, visibleIndex: number) => void;
    };
    nativeClipboard?: {
      copyText: (text: string, callback: (copied: boolean) => void) => void;
    };
    qt: { webChannelTransport: unknown };
    QWebChannel: new (
      transport: unknown,
      ready: (channel: { objects: Record<string, unknown> }) => void,
    ) => void;
  }
}

function TypingDots() {
  return <span className="dots" role="status" aria-label="Replying"><i /><i /><i /></span>;
}

function StatusPill({ label }: { label: string }) {
  const normalized = label.toLowerCase();
  const Icon = /think|reason|check|analyz/.test(normalized) ? Brain
    : /image|draw|paint|generat/.test(normalized) ? Image
    : /search|web|look/.test(normalized) ? Search : Wrench;
  return <span className="status-pill"><Icon size={12} aria-hidden="true" />{label}</span>;
}

function ComposerResizeHandle({ height, onChange }: {
  height: number; onChange: (height: number) => void;
}) {
  const drag = React.useRef<{ pointerId: number; startY: number; startHeight: number } | null>(null);
  const latestHeight = React.useRef(height);
  latestHeight.current = height;
  const maximum = Math.max(72, Math.min(420, Math.floor(window.innerHeight * 0.68)));
  function clamp(value: number): number {
    return Math.max(72, Math.min(maximum, value));
  }
  function updateHeight(value: number) {
    latestHeight.current = value;
    onChange(value);
  }
  function finish() {
    if (!drag.current) return;
    drag.current = null;
    window.nativeComposer?.updateComposerHeight(latestHeight.current);
  }
  return <div className="composer-resize-handle" role="separator"
    aria-label="Resize message area" aria-orientation="horizontal"
    aria-valuemin={72} aria-valuemax={maximum} aria-valuenow={height} tabIndex={0}
    onPointerDown={(event) => {
      event.preventDefault();
      drag.current = { pointerId: event.pointerId, startY: event.clientY, startHeight: height };
      event.currentTarget.setPointerCapture(event.pointerId);
    }}
    onPointerMove={(event) => {
      const current = drag.current;
      if (current?.pointerId === event.pointerId) {
        updateHeight(clamp(current.startHeight + current.startY - event.clientY));
      }
    }}
    onPointerUp={(event) => {
      if (drag.current?.pointerId === event.pointerId) finish();
    }}
    onPointerCancel={finish}
    onKeyDown={(event) => {
      if (event.key !== "ArrowUp" && event.key !== "ArrowDown") return;
      event.preventDefault();
      const step = event.shiftKey ? 36 : 12;
      const next = clamp(height + (event.key === "ArrowUp" ? step : -step));
      updateHeight(next);
      window.nativeComposer?.updateComposerHeight(next);
    }}>
    <span aria-hidden="true" />
  </div>;
}

function Transcript({
  messages, bot_name, user_name, composer_busy = false,
  cancel_available = false, thinking = false,
  thinking_statuses = [], streaming_text = "", send_error = "", models = [],
  selected_model = null, default_model = null, models_loading = false,
  models_saving = false, model_error = "", profile_picture = "",
  reasoning_effort = "medium", composer_height = 112,
}: Payload) {
  const [input, setInput] = React.useState("");
  const [effort, setEffort] = React.useState(reasoning_effort);
  const [composerHeight, setComposerHeight] = React.useState(
    () => clampComposerHeight(composer_height),
  );
  const [, setViewportHeight] = React.useState(() => window.innerHeight);
  const mainRef = React.useRef<HTMLElement | null>(null);
  const stuckToBottom = React.useRef(true);
  window.clearNativeComposer = () => setInput("");
  React.useEffect(() => {
    setEffort(reasoning_effort);
  }, [reasoning_effort]);
  React.useEffect(() => {
    setComposerHeight(clampComposerHeight(composer_height));
  }, [composer_height]);
  React.useEffect(() => {
    const fitToViewport = () => {
      setViewportHeight(window.innerHeight);
      setComposerHeight((height) => clampComposerHeight(height));
    };
    window.addEventListener("resize", fitToViewport);
    return () => window.removeEventListener("resize", fitToViewport);
  }, []);
  function submitMessage(value: string) {
    const text = value.trim();
    if (!text || composer_busy) return;
    setInput("");
    window.nativeComposer?.sendMessage(text);
  }
  function updateResponseSettings(nextEffort: string) {
    setEffort(nextEffort);
    window.nativeComposer?.updateResponseSettings(nextEffort);
  }
  function handleComposerKeyDown(
    event: React.KeyboardEvent<HTMLTextAreaElement>,
  ) {
    if (
      event.key === "Enter" &&
      !event.shiftKey &&
      !event.nativeEvent.isComposing
    ) {
      event.preventDefault();
      submitMessage(input);
    }
  }
  function handleMainScroll(event: React.UIEvent<HTMLElement>) {
    const el = event.currentTarget;
    stuckToBottom.current =
      el.scrollHeight - el.scrollTop - el.clientHeight < 24;
  }
  React.useLayoutEffect(() => {
    const el = mainRef.current;
    const lastMessage = messages[messages.length - 1];
    const force = thinking || lastMessage?.role === "user";
    if (el && (force || stuckToBottom.current)) {
      if (force) stuckToBottom.current = true;
      requestAnimationFrame(() => {
        scrollToBottom(el, Boolean(streaming_text), force);
        requestAnimationFrame(() => scrollToBottom(el, Boolean(streaming_text), force));
      });
    }
  }, [messages, thinking, thinking_statuses, streaming_text, send_error]);
  return <div className="conversationShell">
    <main ref={(el) => { mainRef.current = el; }}
      onScroll={handleMainScroll}>{messages.map((message, index) => {
    if (message.role === "system" && !message.content) return null;
    const role = message.role === "user" ? "user" : "assistant";
    return <MessageRow key={`${index}-${message.created_at ?? ""}`}
      message={message} profilePicture={profile_picture}
      name={role === "user" ? user_name : bot_name}
      failed={Boolean(send_error) && role === "user" && index === messages.length - 1}
      deleteDisabled={composer_busy}
      conversationIndex={conversationMessageIndex(messages, index)} />;
    })}
    {thinking && <div className="row assistant">
      <Avatar role="assistant" name={bot_name} active={!streaming_text} />
      <article className={`message assistant ${streaming_text ? "streaming" : "typing"}`}>
        {streaming_text ? <div className="content streaming-content">
          <ChatMarkdown content={streaming_text} />
          <span className="streaming-cursor" aria-hidden="true" />
        </div> : thinking_statuses.length ? <div className="status-stack" role="status">
          {thinking_statuses.map((label, index) =>
            <StatusPill key={`${index}-${label}`} label={label} />)}
        </div> : <TypingDots />}
      </article>
    </div>}
    {send_error && <div className="row send-error" role="alert">
      <article className="message send-error">
        <AlertIcon size={14} />
        <span>{send_error}</span>
      </article>
    </div>}
    </main>
    <ChatComposerPresentation input={input} setInput={setInput}
      onSend={() => submitMessage(input)}
      onCancel={() => window.nativeComposer?.cancelMessage()}
      onKeyDown={handleComposerKeyDown}
      placeholder="Write a message" disabled={composer_busy}
      streaming={cancel_available}
      fixedTextareaHeight={composerHeight}
      resizeHandle={<ComposerResizeHandle height={composerHeight} onChange={setComposerHeight} />}
      maxInputChars={2000} className="nativeComposer"
      footerStart={<ResponseControls effort={effort}
        onChange={updateResponseSettings} />}
      modelPicker={<ChatModelPicker models={models} selectedModel={selected_model}
        defaultModel={default_model} loading={models_loading}
        saving={models_saving} error={model_error}
        onSelect={(model) => window.nativeComposer?.selectModel(model)}
        onRetry={() => window.nativeComposer?.loadModels()} />} />
  </div>;
}

function scrollToBottom(
  el: HTMLElement, streaming = false, force = false,
): void {
  const calm = window.matchMedia("(prefers-reduced-motion: reduce)");
  if (calm.matches || streaming || force) {
    el.scrollTop = el.scrollHeight;
    return;
  }
  el.scrollTo({ top: el.scrollHeight, behavior: "smooth" });
}

function conversationMessageIndex(
  messages: Message[], index: number,
): number {
  const rowId = messages[index]?.conversation_row_id;
  return messages.slice(0, index + 1).filter((message) =>
    message.conversation_row_id === rowId &&
    (message.role === "user" || message.role === "assistant")).length - 1;
}

const root = createRoot(document.getElementById("root")!);
if (window.qt?.webChannelTransport && window.QWebChannel) {
  new window.QWebChannel(window.qt.webChannelTransport, (channel) => {
    window.nativeClipboard = channel.objects.clipboard as Window["nativeClipboard"];
    window.nativeComposer = channel.objects.nativeComposer as Window["nativeComposer"];
    window.nativeImages = channel.objects.nativeImages as Window["nativeImages"];
    window.nativeMessages = channel.objects.nativeMessages as Window["nativeMessages"];
    Object.defineProperty(navigator, "clipboard", {
      value: { writeText: (text: string) => new Promise<void>((resolve) =>
        window.nativeClipboard?.copyText(text, () => resolve())) },
    });
  });
}
window.renderTranscript = (payload: string) => {
  try {
    const value = JSON.parse(payload) as Payload;
    if (Array.isArray(value.messages)) root.render(<Transcript {...value} />);
  } catch { /* Ignore invalid native payloads. */ }
};
root.render(<Transcript messages={[]} bot_name="UwU" user_name="You" />);
