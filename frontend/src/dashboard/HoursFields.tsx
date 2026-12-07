import { DAYS } from "../format";
import type { Hours } from "./changes";

const capital = (word: string) => word.charAt(0).toUpperCase() + word.slice(1);
const ENDS = ["opens", "closes"] as const;

export function HoursFields({
  hours,
  onChange,
}: {
  hours: Hours;
  onChange: (next: Hours) => void;
}) {
  return (
    <fieldset className="hours">
      <legend>Opening hours</legend>
      <div className="hours-row hours-head" aria-hidden="true">
        <span />
        <span>Opens</span>
        <span>Closes</span>
      </div>
      {DAYS.map((day) => (
        <div className="hours-row" key={day}>
          <span>{capital(day)}</span>
          {ENDS.map((end) => (
            <input
              key={end}
              type="time"
              aria-label={`${capital(day)} ${end}`}
              value={hours[day][end]}
              onChange={(event) => {
                onChange({ ...hours, [day]: { ...hours[day], [end]: event.target.value } });
              }}
            />
          ))}
        </div>
      ))}
    </fieldset>
  );
}
