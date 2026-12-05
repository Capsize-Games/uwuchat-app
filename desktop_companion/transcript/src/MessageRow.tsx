import React from "react";
import { Copy, Trash2 } from "lucide-react";
import ChatMarkdown from "@/components/markdown/ChatMarkdown";
import Avatar from "./Avatar";
import GeneratedImage from "./GeneratedImage";
import type { Message } from "./types";

function formatTime(value?: string): string {
  if (!value) return "";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "" : date.toLocaleString();
}

type Props = {
  message: Message; name: string; profilePicture: string;
  failed: boolean; deleteDisabled: boolean; conversationIndex: number;
};

function MessageRow({
  message, name, profilePicture, failed, deleteDisabled, conversationIndex,
}: Props) {
  const role = message.role === "user" ? "user" : "assistant";
  const rowId = Number(message.conversation_row_id);
  return <div className={`row ${role}${failed ? " failed" : ""}`}>
    <Avatar role={role} name={name} profilePicture={profilePicture} />
    <article className={`message ${role}`}>
      <header>{name}</header>
      <div className="content"><ChatMarkdown content={message.content ?? ""} /></div>
      {message.image_data_url && message.generated_image_id &&
        <GeneratedImage dataUrl={message.image_data_url}
          imageId={message.generated_image_id}
          prompt={message.generated_image_prompt} />}
      {message.created_at && <time>{formatTime(message.created_at)}</time>}
      <div className="message-actions">
        <button type="button" aria-label="Copy message" title="Copy message"
          onClick={() => window.nativeClipboard?.copyText(message.content ?? "", () => {})}>
          <Copy size={13} aria-hidden="true" />
        </button>
        <button type="button" aria-label="Delete this and later messages"
          title="Delete this message and all later messages"
          disabled={deleteDisabled || rowId <= 0}
          onClick={() => {
            if (rowId > 0) window.nativeMessages?.deleteMessage(rowId, conversationIndex);
          }}>
          <Trash2 size={13} aria-hidden="true" />
        </button>
      </div>
    </article>
  </div>;
}

export default React.memo(MessageRow);
