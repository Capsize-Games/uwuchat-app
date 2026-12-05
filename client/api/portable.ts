import { getRequestHeaders } from "virtual:extensions";
import { BASE_URL } from "../types/api";

export interface PortableCharacter {
  portable_id: string;
  chatbot_id: number;
  name: string;
  botname: string;
  updated_at: string;
}

export interface PortableCharactersResponse {
  schema_version: number;
  characters: PortableCharacter[];
}

export interface PortableBundle extends Record<string, unknown> {
  format: "uwuchat.character";
  schema_version: number;
  revision: string;
  character: Record<string, unknown>;
  memory: Record<string, unknown> | null;
  conversations: Record<string, unknown>[];
}

export class PortableRequestError extends Error {
  readonly status: number;
  constructor(status: number) {
    super("Portable UwU request failed.");
    this.status = status;
  }
}

async function portableRequest<T>(
  method: string,
  path: string,
  body?: PortableBundle,
): Promise<T> {
  const headers = { ...getRequestHeaders() };
  if (body) headers["Content-Type"] = "application/json";
  const response = await fetch(`${BASE_URL}${path}`, {
    method,
    headers,
    body: body ? JSON.stringify(body) : undefined,
  });
  if (!response.ok) throw new PortableRequestError(response.status);
  return response.json() as Promise<T>;
}

export function listPortableCharacters(): Promise<PortableCharactersResponse> {
  return portableRequest("GET", "/api/v1/uwuchat/portable/characters");
}

export function getPortableBundle(portableId: string): Promise<PortableBundle> {
  const id = encodeURIComponent(portableId);
  return portableRequest("GET", `/api/v1/uwuchat/portable/characters/${id}/bundle`);
}

export function importPortableBundle(bundle: PortableBundle): Promise<unknown> {
  return portableRequest("POST", "/api/v1/uwuchat/portable/import", bundle);
}

export function isPortableBundle(value: unknown): value is PortableBundle {
  if (!value || typeof value !== "object") return false;
  const bundle = value as Partial<PortableBundle>;
  return bundle.format === "uwuchat.character" &&
    bundle.schema_version === 1 &&
    typeof bundle.revision === "string" &&
    typeof bundle.character === "object" &&
    bundle.character !== null &&
    Array.isArray(bundle.conversations);
}
