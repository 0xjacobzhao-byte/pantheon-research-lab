import { useMemo, useRef } from "react";
import { pieces, type Mark } from "./marks";

interface Props {
  id: string;
  title: string;
  hint: string;
  placeholder: string;
  value: string;
  marks: Mark[];
  selected: string | null;
  limit: number;
  onChange(value: string): void;
  onSelect(key: string): void;
  onSubmit(): void;
}

/** An editable text with the result drawn behind it. */
export function Sheet(props: Props) {
  const { id, title, hint, placeholder, value, marks, selected, limit } = props;
  const area = useRef<HTMLTextAreaElement>(null);
  const parts = useMemo(() => pieces(value, marks), [value, marks]);
  const tooLong = value.length > limit;

  function pick() {
    const box = area.current;
    if (!box || box.selectionStart !== box.selectionEnd) return;
    const at = box.selectionStart;
    const hit = marks
      .filter((m) => m.keys.length && m.start <= at && at <= m.end)
      .sort((a, b) => a.end - a.start - (b.end - b.start))[0];
    if (hit) props.onSelect(hit.keys[0]);
  }

  return (
    <section className="sheet">
      <div className="sheet-head">
        <label htmlFor={id}>{title}</label>
        <span id={`${id}-hint`}>{hint}</span>
      </div>
      <div className="sheet-body">
        <div className="page">
          <div className="ink" aria-hidden="true">
            {parts.map((part) => {
              if (!part.marks.length) return part.text;
              const active = selected && part.marks.some((m) => m.keys.includes(selected));
              const label = part.marks
                .filter((m) => m.start === part.start && m.label)
                .map((m) => m.label)
                .join(" ");
              return (
                <mark
                  key={part.start}
                  className={`${part.marks.map((m) => m.tone).join(" ")}${active ? " active" : ""}`}
                  data-label={label || undefined}
                >
                  {part.text}
                </mark>
              );
            })}
            {/* A last empty line needs a character to take up space. */}
            {"\u200b"}
          </div>
          <textarea
            id={id}
            ref={area}
            value={value}
            placeholder={placeholder}
            aria-describedby={`${id}-hint${tooLong ? ` ${id}-limit` : ""}`}
            aria-invalid={tooLong || undefined}
            spellCheck={false}
            autoComplete="off"
            onChange={(event) => props.onChange(event.target.value)}
            onClick={pick}
            onKeyDown={(event) => {
              if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
                event.preventDefault();
                props.onSubmit();
              }
            }}
          />
        </div>
      </div>
      {tooLong && (
        <p className="limit" id={`${id}-limit`} role="alert">
          This box holds up to {limit.toLocaleString("en")} characters. The text has{" "}
          {value.length.toLocaleString("en")}.
        </p>
      )}
    </section>
  );
}
