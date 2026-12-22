// Yol alanı: elle yazılır ya da masaüstünde Windows'un seçme penceresinden alınır. Tarayıcıda yalnız alan görünür.
import { useState } from "react";
import type { InputHTMLAttributes } from "react";
import { insideTauri, pickPath } from "../lib/daemon";
import { t } from "../lib/dil";
import { Button, Input } from "./ui";

type Props = Omit<InputHTMLAttributes<HTMLInputElement>, "value" | "onChange"> & {
  value: string; onChange(path: string): void; kind?: "folder" | "file";
};

export function PathInput({ value, onChange, kind = "folder", disabled, ...rest }: Props) {
  const [failed, setFailed] = useState(false);
  const browse = () => {
    setFailed(false);
    pickPath(kind).then((p) => { if (p) onChange(p); }, () => setFailed(true));
  };
  const input = <Input {...rest} value={value} disabled={disabled} spellCheck={false} onChange={(e) => onChange(e.target.value)} />;
  if (!insideTauri()) return input;
  return (
    <span className="path-input">
      {input}
      <Button disabled={disabled} onClick={browse}
        aria-label={kind === "folder" ? t("Klasör seç", "Choose a folder") : t("Dosya seç", "Choose a file")}>{t("Gözat", "Browse")}</Button>
      {failed && <span className="meta error-text" role="alert">{t("Seçme penceresi açılamadı. Yolu elle yaz.", "Could not open the picker. Type the path instead.")}</span>}
    </span>
  );
}
