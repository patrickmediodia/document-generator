/* What the control of every kind of field is given. */

export interface ControlProps<Value> {
  value: Value;
  onAnswer: (value: Value) => void;
}
