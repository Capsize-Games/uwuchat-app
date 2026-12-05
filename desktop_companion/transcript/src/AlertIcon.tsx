// Lucide "triangle-alert" paths (ISC). See LUCIDE_LICENSE.txt
// in projects/uwuchat/desktop_companion; vendored like
// lucide_icons.py so the offline webview needs no new dep.
const TRIANGLE = "m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 "
  + "14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z";

interface AlertIconProps {
  size?: number;
  className?: string;
}

export default function AlertIcon({
  size = 14,
  className = "",
}: AlertIconProps) {
  return (
    <svg
      className={`alertIcon ${className}`.trim()}
      width={size}
      height={size}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
    >
      <path d={TRIANGLE} />
      <path d="M12 9v4" />
      <path d="M12 17h.01" />
    </svg>
  );
}
