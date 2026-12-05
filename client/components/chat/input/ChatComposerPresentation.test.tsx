// @vitest-environment jsdom
import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { fireEvent, render, screen } from "@testing-library/react";
import ChatComposerPresentation from "./ChatComposerPresentation";

function ControlledComposer({ onSend }: { onSend: (text: string) => void }) {
  const [input, setInput] = useState("");
  return <ChatComposerPresentation input={input} setInput={setInput}
    onSend={() => onSend(input)} placeholder="Write a message" maxInputChars={5} />;
}

describe("ChatComposerPresentation", () => {
  it("limits typed text and reports the same draft to its send owner", () => {
    const onSend = vi.fn();
    render(<ControlledComposer onSend={onSend} />);
    fireEvent.change(screen.getByRole("textbox"), { target: { value: "hello world" } });
    expect((screen.getByRole("textbox") as HTMLTextAreaElement).value).toBe("hello");
    expect(screen.getByText("5/5")).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Send message" }));
    expect(onSend).toHaveBeenCalledWith("hello");
  });
});
