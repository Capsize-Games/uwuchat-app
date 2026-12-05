import { useCallback, useEffect, useState } from "react";
import {
  downloadBackup,
  getLocalDataInfo,
  restoreBackup,
  type LocalDataInfo,
} from "../api/localData";

export type YourDataStatus =
  | "loading"
  | "ready"
  | "unavailable"
  | "working"
  | "backed-up"
  | "restored"
  | "backup-failed"
  | "restore-failed";

function saveBlob(blob: Blob): void {
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "uwuchat-backup.tar";
  link.click();
  URL.revokeObjectURL(url);
}

export function useYourData(): {
  info: LocalDataInfo | null;
  status: YourDataStatus;
  backUp: () => void;
  restore: (file: File) => void;
} {
  const [info, setInfo] = useState<LocalDataInfo | null>(null);
  const [status, setStatus] =
    useState<YourDataStatus>("loading");

  useEffect(() => {
    let cancelled = false;
    getLocalDataInfo()
      .then((found) => {
        if (cancelled) return;
        setInfo(found);
        setStatus("ready");
      })
      .catch(() => {
        if (!cancelled) setStatus("unavailable");
      });
    return () => {
      cancelled = true;
    };
  }, []);

  const backUp = useCallback((): void => {
    setStatus("working");
    downloadBackup()
      .then((blob) => {
        saveBlob(blob);
        setStatus("backed-up");
      })
      .catch(() => setStatus("backup-failed"));
  }, []);

  const restore = useCallback((file: File): void => {
    setStatus("working");
    restoreBackup(file)
      .then(() => setStatus("restored"))
      .catch(() => setStatus("restore-failed"));
  }, []);

  return { info, status, backUp, restore };
}
