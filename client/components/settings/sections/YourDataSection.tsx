import { useRef, type ChangeEvent } from "react";
import { useTranslation } from "react-i18next";
import type { LocalDataInfo } from "../../../api/localData";
import type { YourDataStatus } from "../../../hooks/useYourData";
import { SettingsButton } from "../SettingsButton";

interface YourDataSectionProps {
  info: LocalDataInfo | null;
  status: YourDataStatus;
  backUp: () => void;
  restore: (file: File) => void;
}

export default function YourDataSection(props: YourDataSectionProps) {
  const { t } = useTranslation();
  const { info, status, backUp, restore } = props;
  const fileRef = useRef<HTMLInputElement>(null);
  const busy = status === "working" || !info;
  function onPickFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = "";
    if (file && window.confirm(t("settings.your_data.restore_ask"))) {
      restore(file);
    }
  }
  return (
    <div>
      <h6 className="text-uppercase small mb-3">
        {t("settings.your_data.heading")}
      </h6>
      <p className="small">{t("settings.your_data.where")}</p>
      {info && <p className="small"><code>{info.data_dir}</code></p>}
      {info?.log_path && (
        <p className="small">
          {t("settings.your_data.log")} <code>{info.log_path}</code>
        </p>
      )}
      <p className="small">{t("settings.your_data.keep_safe")}</p>
      <div className="d-flex gap-2 mb-3">
        <SettingsButton onClick={backUp} disabled={busy}>
          {t("settings.your_data.back_up")}
        </SettingsButton>
        <SettingsButton
          onClick={() => fileRef.current?.click()}
          disabled={busy}
        >
          {t("settings.your_data.restore")}
        </SettingsButton>
      </div>
      <input ref={fileRef} type="file" accept=".tar,.tar.gz,.tgz"
        hidden onChange={onPickFile} />
      {status !== "ready" && (
        <p className="small" role="status">
          {t(`settings.your_data.status.${status}`)}
        </p>
      )}
    </div>
  );
}
