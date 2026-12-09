import type { BankTransfer } from "../api/types";

// FR-05: the account a bank transfer goes to. Until all three are set, checkout
// does not offer bank transfer at all.
const FIELDS: readonly [keyof BankTransfer, string, number][] = [
  ["bank", "Bank", 100],
  ["account_name", "Account name", 100],
  ["account_number", "Account number", 20],
];

interface Props {
  bank: BankTransfer;
  onChange: (bank: BankTransfer) => void;
}

export function BankFields({ bank, onChange }: Props) {
  return (
    <fieldset className="group">
      <legend>Bank transfer</legend>
      <p className="hint">
        Shown to customers who pay by bank transfer. Leave all three empty to offer Paystack only.
      </p>
      {FIELDS.map(([key, words, longest]) => (
        <label key={key}>
          {words}
          <input
            value={bank[key]}
            maxLength={longest}
            inputMode={key === "account_number" ? "numeric" : undefined}
            onChange={(event) => {
              onChange({ ...bank, [key]: event.target.value });
            }}
          />
        </label>
      ))}
    </fieldset>
  );
}
