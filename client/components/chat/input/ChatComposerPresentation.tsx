import type { KeyboardEvent, ReactNode, Ref } from "react";
import styles from "./ChatInputArea.module.css";

export interface ChatComposerPresentationProps {
  input: string;
  setInput: (value: string) => void;
  onSend: () => void;
  onCancel?: () => void;
  onKeyDown?: (event: KeyboardEvent<HTMLTextAreaElement>) => void;
  placeholder: string;
  blocked?: boolean;
  blockedPlaceholder?: string;
  blockedLabel?: string;
  disabled?: boolean;
  streaming?: boolean;
  maxInputChars?: number;
  modelPicker?: ReactNode;
  footerStart?: ReactNode;
  wrapperRef?: Ref<HTMLDivElement>;
  className?: string;
  /** Optional native resize handle rendered immediately above the composer. */
  resizeHandle?: ReactNode;
  /** Fixed textarea height for desktop shells with a draggable resize handle. */
  fixedTextareaHeight?: number;
  sendLabel?: string;
  cancelLabel?: string;
}

const DEFAULT_MAX_INPUT_CHARS = 2000;

function resizeTextarea(element: HTMLTextAreaElement): void {
  element.style.height = "auto";
  element.style.height = `${Math.min(240, Math.max(80, element.scrollHeight))}px`;
  element.style.overflowY = element.scrollHeight > 240 ? "auto" : "hidden";
}

export default function ChatComposerPresentation({
  input, setInput, onSend, onCancel, onKeyDown, placeholder,
  blocked = false, blockedPlaceholder = placeholder, blockedLabel = "Blocked",
  disabled = false, streaming = false, maxInputChars = DEFAULT_MAX_INPUT_CHARS,
  modelPicker, footerStart, wrapperRef, className = "", sendLabel = "Send message", cancelLabel = "Cancel",
  resizeHandle, fixedTextareaHeight,
}: ChatComposerPresentationProps) {
  const canSend = Boolean(input.trim()) && !disabled;
  return (
    <>
    {resizeHandle}
    <div ref={wrapperRef} className={`${styles.wrap} ${className}`}>
      <textarea
        className={styles.textarea}
        style={fixedTextareaHeight === undefined ? undefined : {
          height: `${fixedTextareaHeight}px`,
          minHeight: `${fixedTextareaHeight}px`,
          maxHeight: `${fixedTextareaHeight}px`,
          overflowY: "auto",
        }}
        value={input}
        onChange={(event) => {
          setInput(event.target.value.slice(0, maxInputChars));
          if (fixedTextareaHeight === undefined) resizeTextarea(event.currentTarget);
        }}
        onKeyDown={onKeyDown}
        placeholder={blocked ? blockedPlaceholder : placeholder}
        disabled={blocked || disabled}
        maxLength={maxInputChars}
        aria-label={blocked ? blockedPlaceholder : placeholder}
      />
      <div className={styles.footer}>
        {modelPicker}
        {footerStart}
        <span className={input.length >= maxInputChars ? styles.charWarn : styles.charOk}>
          {input.length}/{maxInputChars}
        </span>
        <span className={styles.spacer}>
          {blocked ? (
            <span className={styles.statusTextBlocked}>{blockedLabel}</span>
          ) : streaming ? (
            <button type="button" onClick={onCancel} title={cancelLabel}
              aria-label={cancelLabel} className={styles.cancelBtn}>
              <span className={styles.cancelIcon}>✕</span>
            </button>
          ) : (
            <button type="button" onClick={onSend} onMouseDown={(event) => event.preventDefault()}
              disabled={!canSend} title={sendLabel} aria-label={sendLabel}
              className={canSend ? styles.sendActive : styles.sendDisabled}>
              <span className={styles.sendIcon}>↑</span>
            </button>
          )}
        </span>
      </div>
    </div>
    </>
  );
}
