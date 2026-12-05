import { version } from "../package.json";

// The version shown to people is UwUChat's own version,
// from this client's package.json. The bundle builder
// writes the same number to the bundle's VERSION file.
// The server health reply carries the engine version
// (AIRUNNER_VERSION) instead, so it is never used here.
export function useAppVersion(): string {
  return version;
}
