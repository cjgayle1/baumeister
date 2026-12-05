import { useLayoutEffect, useRef, useState, type RefObject } from "react";
import { Icon } from "./Icon";

async function copyText(source: string): Promise<boolean> {
  if (navigator.clipboard) {
    try {
      await navigator.clipboard.writeText(source);
      return true;
    } catch {
      // A denied Clipboard API request can still fall back to a selection.
    }
  }

  const focused = document.activeElement;
  const textarea = document.createElement("textarea");
  textarea.value = source;
  textarea.readOnly = true;
  textarea.className = "clipboard-buffer";
  document.body.append(textarea);
  textarea.select();
  try {
    return document.execCommand("copy");
  } catch {
    return false;
  } finally {
    textarea.remove();
    if (focused instanceof HTMLElement) focused.focus({ preventScroll: true });
  }
}

export function CopyButton({ source, code, label, quiet = false }: {
  source: string;
  code: RefObject<HTMLElement | null>;
  label: string;
  quiet?: boolean;
}) {
  const [copy, setCopy] = useState<"" | "copied" | "manual">("");
  const resetCopy = useRef<number>(undefined);
  useLayoutEffect(() => () => window.clearTimeout(resetCopy.current), []);

  async function copySource() {
    const copied = await copyText(source);
    if (!code.current) return;
    window.clearTimeout(resetCopy.current);
    if (copied) {
      setCopy("copied");
      resetCopy.current = window.setTimeout(() => setCopy(""), 1800);
      return;
    }
    if (!quiet) code.current.parentElement?.focus({ preventScroll: true });
    const range = document.createRange();
    range.selectNodeContents(code.current);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
    setCopy("manual");
  }

  if (quiet) {
    const name = copy === "copied" ? "Prompt copied" : label;
    return (
      <div className="quiet-copy">
        <button className="icon-button" aria-label={name} title={name} onClick={copySource}>
          <Icon name={copy === "copied" ? "picks" : "copy"} />
        </button>
        {copy === "manual" && <span className="warning" role="status">Press Cmd+C to copy</span>}
      </div>
    );
  }

  return (
    <div className="file-actions">
      <span className="warning" role="status">{copy === "manual" ? "Press Cmd+C to copy" : ""}</span>
      <button className="control" onClick={copySource}>{copy === "copied" ? "Copied" : label}</button>
    </div>
  );
}
