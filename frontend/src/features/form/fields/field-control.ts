/* The controlled props passed to each Fluent field. */
export interface ControlProps<Value> {
  value: Value;
  onChange: (value: Value) => void;
  onBlur: () => void;
  ref: (element: HTMLElement | null) => void;
}
