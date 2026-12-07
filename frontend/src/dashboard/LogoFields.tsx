import type { Draft } from "./changes";

interface Props {
  logo: string | null;
  draft: Draft;
  onChange: (change: Partial<Draft>) => void;
}

export function LogoFields({ logo, draft, onChange }: Props) {
  return (
    <>
      <label>
        Logo
        <input
          type="file"
          accept="image/*"
          onChange={(event) => {
            onChange({ logoFile: event.target.files?.[0] ?? null });
          }}
        />
      </label>
      {logo !== null && (
        <label className="check">
          <input
            type="checkbox"
            checked={draft.removeLogo}
            onChange={(event) => {
              onChange({ removeLogo: event.target.checked });
            }}
          />
          Remove the current logo
        </label>
      )}
    </>
  );
}
