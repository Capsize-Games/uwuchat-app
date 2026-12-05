import React from "react";

type Props = {
  effort: string;
  onChange: (effort: string) => void;
};

export default function ResponseControls({
  effort, onChange,
}: Props) {
  return <div className="response-controls">
    <label className="effort-picker">
      <span>Effort</span>
      <select value={effort}
        onChange={(event) => onChange(event.target.value)}
        aria-label="Reasoning effort">
        <option value="off">Off</option>
        <option value="low">Low</option>
        <option value="medium">Medium</option>
        <option value="high">High</option>
      </select>
    </label>
  </div>;
}
