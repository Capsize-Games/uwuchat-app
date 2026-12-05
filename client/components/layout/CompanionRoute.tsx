import { useEffect } from "react";
import { useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import CompanionWindow from "./CompanionWindow";
import styles from "./CompanionRoute.module.css";

interface CompanionRouteProps {
  onCreateUwu: () => void;
  connecting: boolean;
  connectError: string | null;
}

export default function CompanionRoute({
  onCreateUwu,
  connecting,
  connectError,
}: CompanionRouteProps) {
  const { isAuthenticated } = useAuth();
  const navigate = useNavigate();

  useEffect(() => {
    document.title = "UwUChat Companion";
    return () => { document.title = "uwuchat.com"; };
  }, []);

  if (!isAuthenticated) {
    return (
      <div className={styles.signIn}>
        <div>
          <p>Sign in to open your companion window.</p>
          <button type="button" onClick={() => navigate("/login?returnTo=%2Fcompanion")}>
            Sign in
          </button>
        </div>
      </div>
    );
  }
  return (
    <CompanionWindow
      onCreateUwu={onCreateUwu}
      connecting={connecting}
      connectError={connectError}
    />
  );
}
