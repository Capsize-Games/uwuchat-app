import { createRoot } from "react-dom/client";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import LandingPage from "../client/components/landing/LandingPage";
import "../../../extensions/auth/client/components/auth.scss";
import "./review.css";

function DestinationNotice() {
  return <main className="review-notice"><h1>Design review only</h1><p>Authentication and billing remain in the application. This preview does not connect to those services.</p><a href="./">Back to the landing page</a><a href="http://127.0.0.1:5173/">Open the local application</a></main>;
}

createRoot(document.getElementById("root")!).render(
  <MemoryRouter><Routes><Route path="/" element={<LandingPage />} /><Route path="*" element={<DestinationNotice />} /></Routes></MemoryRouter>,
);
