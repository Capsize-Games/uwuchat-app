import { request } from "@/api/client-base";

export type ModelChoiceId = "ollama" | "openrouter" | "none";

export interface ModelSetup {
  provider: ModelChoiceId;
  model: string;
  base_url: string;
  has_api_key: boolean;
  configured: boolean;
  env_managed: boolean;
}

export interface ModelChoiceInput {
  provider: ModelChoiceId;
  model: string;
  base_url: string;
  api_key?: string;
}

export interface OllamaCheck {
  ok: boolean;
  code: string;
  models: string[];
}

export function getModelSetup(): Promise<ModelSetup> {
  return request<ModelSetup>("GET", "/api/v1/uwuchat/local-model");
}

export function saveModelSetup(
  choice: ModelChoiceInput,
): Promise<ModelSetup> {
  return request<ModelSetup>(
    "PUT", "/api/v1/uwuchat/local-model", { ...choice },
  );
}

export function checkOllama(baseUrl: string): Promise<OllamaCheck> {
  return request<OllamaCheck>(
    "POST",
    "/api/v1/uwuchat/local-model/probe-ollama",
    { base_url: baseUrl },
  );
}
