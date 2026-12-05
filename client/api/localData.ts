import { getRequestHeaders } from "virtual:extensions";
import { BASE_URL } from "../types/api";

export interface LocalDataInfo {
  data_dir: string;
  log_path: string | null;
}

export interface RestoreResult {
  restored: boolean;
  backup_created_at: string;
}

const LOCAL_DATA = `${BASE_URL}/api/v1/uwuchat/local-data`;

export class LocalDataRequestError extends Error {
  readonly status: number;
  constructor(status: number) {
    super("Your data request failed.");
    this.status = status;
  }
}

export async function getLocalDataInfo(): Promise<LocalDataInfo> {
  const response = await fetch(`${LOCAL_DATA}/info`, {
    headers: { ...getRequestHeaders() },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new LocalDataRequestError(response.status);
  }
  return response.json() as Promise<LocalDataInfo>;
}

export async function downloadBackup(): Promise<Blob> {
  const response = await fetch(`${LOCAL_DATA}/backup`, {
    headers: { ...getRequestHeaders() },
    cache: "no-store",
  });
  if (!response.ok) {
    throw new LocalDataRequestError(response.status);
  }
  return response.blob();
}

export async function restoreBackup(
  file: File,
): Promise<RestoreResult> {
  const body = new FormData();
  body.append("upload", file);
  const response = await fetch(`${LOCAL_DATA}/restore`, {
    method: "POST",
    headers: { ...getRequestHeaders() },
    body,
    cache: "no-store",
  });
  if (!response.ok) {
    throw new LocalDataRequestError(response.status);
  }
  return response.json() as Promise<RestoreResult>;
}
