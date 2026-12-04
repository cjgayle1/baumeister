import { useLayoutEffect, useRef, useState, type RefObject } from "react";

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

export function CopyButton({ source, code, label }: {
  source: string;
  code: RefObject<HTMLElement | null>;
  label: string;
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
    code.current.parentElement?.focus({ preventScroll: true });
    const range = document.createRange();
    range.selectNodeContents(code.current);
    const selection = window.getSelection();
    selection?.removeAllRanges();
    selection?.addRange(range);
    setCopy("manual");
  }

  return (
    <div className="file-actions">
      <span className="warning" role="status">{copy === "manual" ? "Press Cmd+C to copy" : ""}</span>
      <button className="control" onClick={copySource}>{copy === "copied" ? "Copied" : label}</button>
    </div>
  );
}
