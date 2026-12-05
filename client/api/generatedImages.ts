import { getRequestHeaders } from "virtual:extensions";
import { BASE_URL } from "../types/api";

const IMAGES_PATH = "/api/v1/uwuchat/images";

/**
 * Build the images-route path for a generated image id, or null
 * when the id is not a safe "<YYYYMMDD>/chat_*.png" reference.
 * Mirrors the server guard in generated_image_routes.py.
 */
export function generatedImagePath(imageId: string): string | null {
  const slash = imageId.indexOf("/");
  if (slash < 0) return null;
  const date = imageId.slice(0, slash);
  const name = imageId.slice(slash + 1);
  if (!/^\d{8}$/.test(date)) return null;
  if (!name.startsWith("chat_") || !name.endsWith(".png")) return null;
  if (name.includes("/") || name.includes("\\")) return null;
  if (name.includes("..")) return null;
  const encDate = encodeURIComponent(date);
  const encName = encodeURIComponent(name);
  return `${IMAGES_PATH}/${encDate}/${encName}`;
}

/**
 * Fetch one generated image through the authenticated API and
 * return an object URL for it. The route requires a Bearer token,
 * so the bytes must come from fetch — never a bare <img src>.
 * Callers own the URL and must revoke it when done.
 */
export async function fetchGeneratedImageObjectUrl(
  imageId: string,
): Promise<string> {
  const path = generatedImagePath(imageId);
  if (path === null) throw new Error("Invalid generated image id");
  const headers = { ...getRequestHeaders(), Accept: "image/png" };
  const response = await fetch(`${BASE_URL}${path}`, { headers });
  if (!response.ok) {
    throw new Error(`Generated image fetch failed: ${response.status}`);
  }
  const blob = await response.blob();
  return URL.createObjectURL(blob);
}
