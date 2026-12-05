import { request } from "@/api/client-base";

export interface ChatModel {
  model_id: string;
  display_name: string;
}

export interface ChatModelsResponse {
  models: ChatModel[];
  selected: string | null;
  default: string | null;
}

export function listChatModels(): Promise<ChatModelsResponse> {
  return request<ChatModelsResponse>("GET", "/api/v1/llm/models");
}

export function saveChatModel(
  model: string,
): Promise<{ selected: string | null }> {
  return request<{ selected: string | null }>(
    "POST", "/api/v1/llm/model", { model },
  );
}
