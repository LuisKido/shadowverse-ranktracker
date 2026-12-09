import type { RecordStatus, Result, TurnOrder } from "./api";

export const TURN_ORDER_LABEL: Record<TurnOrder, string> = { first: "Primero", second: "Segundo" };
export const RESULT_LABEL: Record<Result, string> = { win: "Victoria", loss: "Derrota" };
export const RECORD_STATUS_LABEL: Record<RecordStatus, string> = {
  complete: "Completa",
  incomplete: "Incompleta",
  invalid: "Inválida",
};

/** How often the history and the statistics ask again: the detector may be recording a match. */
export const REFRESH_MS = 5000;

export function percent(value: number): string {
  return `${Math.round(value * 100)} %`;
}

export function dateTime(iso: string): string {
  return new Date(iso).toLocaleString("es", { day: "2-digit", month: "2-digit", hour: "2-digit", minute: "2-digit" });
}
