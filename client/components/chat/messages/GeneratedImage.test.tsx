// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";

const mocks = vi.hoisted(() => ({
  fetchObjectUrl: vi.fn(),
}));
vi.mock("../../../api/generatedImages", () => ({
  fetchGeneratedImageObjectUrl: mocks.fetchObjectUrl,
}));

import GeneratedImage from "./GeneratedImage";

describe("GeneratedImage", () => {
  const revokeObjectURL = vi.fn((_url: string) => {});
  beforeEach(() => {
    revokeObjectURL.mockClear();
    // jsdom does not implement revokeObjectURL; install a stub.
    Object.defineProperty(URL, "revokeObjectURL", {
      value: revokeObjectURL,
      configurable: true,
    });
  });

  it("renders the fetched object URL, never the JWT route", async () => {
    mocks.fetchObjectUrl.mockResolvedValue("blob:mock-9");
    render(
      <GeneratedImage
        imageId="20240102/chat_11_ab12cd34.png"
        prompt="a fox"
      />,
    );
    const img = await screen.findByAltText("a fox");
    expect(img.getAttribute("src")).toBe("blob:mock-9");
    expect(mocks.fetchObjectUrl).toHaveBeenCalledWith(
      "20240102/chat_11_ab12cd34.png",
    );
  });

  it("renders nothing when the fetch fails", async () => {
    mocks.fetchObjectUrl.mockRejectedValue(new Error("401"));
    const { container } = render(
      <GeneratedImage imageId="20240102/chat_11_ab12cd34.png" />,
    );
    await vi.waitFor(() => expect(mocks.fetchObjectUrl).toHaveBeenCalled());
    expect(container.querySelector("img")).toBeNull();
  });

  it("revokes the object URL on unmount", async () => {
    mocks.fetchObjectUrl.mockResolvedValue("blob:mock-9");
    const { unmount } = render(
      <GeneratedImage imageId="20240102/chat_11_ab12cd34.png" />,
    );
    await screen.findByAltText("Generated image");
    unmount();
    expect(revokeObjectURL).toHaveBeenCalledWith("blob:mock-9");
  });
});
