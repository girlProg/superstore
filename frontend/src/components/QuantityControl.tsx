interface Props {
  name: string;
  quantity: number;
  onAdd: () => void;
  onRemoveOne: () => void;
  /** Only the basket screen offers this: at a quantity of one, the minus becomes a bin. */
  onRemove?: () => void;
}

export function QuantityControl({ name, quantity, onAdd, onRemoveOne, onRemove }: Props) {
  const bin = quantity === 1 && onRemove !== undefined;
  return (
    <span className="stepper">
      <button
        type="button"
        className="round step"
        aria-label={bin ? `Remove ${name}` : `Remove one ${name}`}
        onClick={bin ? onRemove : onRemoveOne}
      >
        <span aria-hidden="true">{bin ? "🗑" : "−"}</span>
      </button>
      <span className="step-count" aria-label={`Quantity of ${name}`}>
        {quantity}
      </span>
      <button type="button" className="round step" aria-label={`Add ${name}`} onClick={onAdd}>
        <span aria-hidden="true">+</span>
      </button>
    </span>
  );
}
