import {
  Route,
  Routes,
  useParams,
} from "react-router-dom";

import TrackPage from "./TrackPage";
import FeedbackPage from "./FeedbackPage";


function InvalidJob() {
  return (
    <main className="page">
      <div className="shell state-shell error-text">
        Invalid job ID.
      </div>
    </main>
  );
}


function TrackRoute() {
  const { jobId } = useParams();

  const id = Number(jobId);

  if (
    !Number.isInteger(id)
    || id <= 0
  ) {
    return <InvalidJob />;
  }

  return <TrackPage jobId={id} />;
}


function FeedbackRoute() {
  const { jobId } = useParams();

  const id = Number(jobId);

  if (
    !Number.isInteger(id)
    || id <= 0
  ) {
    return <InvalidJob />;
  }

  return <FeedbackPage jobId={id} />;
}


export default function App() {
  return (
    <Routes>
      <Route
        path="/jobs/:jobId/track"
        element={<TrackRoute />}
      />

      <Route
        path="/jobs/:jobId/feedback"
        element={<FeedbackRoute />}
      />
    </Routes>
  );
}