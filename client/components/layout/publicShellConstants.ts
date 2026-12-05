export const GITHUB_URL =
  "https://github.com/Capsize-Games/uwuchat-oss";

export interface PublicNavEvent {
  preventDefault(): void;
}

export type PublicGo =
  (path: string) => (e: PublicNavEvent) => void;
