import botAvatarUrl from "./assets/bot-avatar.png";

function initial(name: string): string {
  const letter = name.trim().charAt(0);
  return letter ? letter.toUpperCase() : "?";
}

export default function Avatar({ role, name, active = false, profilePicture = "" }: {
  role: string; name: string; active?: boolean; profilePicture?: string;
}) {
  const className = `avatar${active ? " active" : ""}`;
  if (role === "user") return <span className="avatar initial" aria-hidden="true">
    {profilePicture ? <img src={profilePicture} alt="" /> : initial(name)}
  </span>;
  return <span className={className}><img src={botAvatarUrl} alt="" /></span>;
}
