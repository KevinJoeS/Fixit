import type { SelectHTMLAttributes } from "react";
import { CURRENCIES } from "@/utils/labels";
import { Select } from "./ui/Field";

export function CurrencySelect(props: SelectHTMLAttributes<HTMLSelectElement>) {
  return (
    <Select {...props}>
      {Object.entries(CURRENCIES).map(([code, name]) => (
        <option key={code} value={code}>
          {name} ({code})
        </option>
      ))}
    </Select>
  );
}
