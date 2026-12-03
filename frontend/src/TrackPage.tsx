import {
  useEffect,
  useState,
  type FormEvent,
} from "react";

import {
  useSearchParams,
} from "react-router-dom";

import ForbiddenPage from "./ForbiddenPage";

import {
  ApiError,
  loadTrack,
  submitTrack,
  type ApplicationStatus,
  type JobType,
  type ResumeType,
  type TrackData,
} from "./api";


interface Props {
  jobId: number;
}


const JOB_TYPES: Array<{
  value: JobType | "";
  label: string;
}> = [
  {
    value: "",
    label: "Not specified",
  },
  {
    value: "NG",
    label: "NG",
  },
  {
    value: "Intern",
    label: "Intern",
  },
  {
    value: "Non-NG",
    label: "Non-NG",
  },
];


const RESUME_TYPES: ResumeType[] = [
  "AI Backend",
  "Backend",
  "AI Fullstack",
  "Fullstack",
];


const STATUS_VALUES: ApplicationStatus[] = [
  "Applied",
  "Wishlist",
  "Assessment Received",
  "Assessment Completed",
  "Interview Scheduling",
  "Interview Scheduled",
  "Interview Completed",
  "Rejected",
  "Withdraw",
  "Offer",
];


export default function TrackPage({
  jobId,
}: Props) {
  const [searchParams] =
    useSearchParams();

  const token =
    searchParams.get("token");


  const [data, setData] =
    useState<TrackData | null>(null);

  const [jobType, setJobType] =
    useState<JobType | null>(null);

  const [resume, setResume] =
    useState<ResumeType>("AI Backend");

  const [status, setStatus] =
    useState<ApplicationStatus>("Applied");

  const [notes, setNotes] =
    useState("");

  const [loading, setLoading] =
    useState(true);

  const [submitting, setSubmitting] =
    useState(false);

  const [error, setError] =
    useState<string | null>(null);

  const [forbidden, setForbidden] =
    useState(false);

  const [success, setSuccess] =
    useState(false);

  const [notionUrl, setNotionUrl] =
    useState<string | null>(null);


  // ===========================================================================
  // Load
  // ===========================================================================

  useEffect(() => {
    let cancelled = false;

    async function load() {
      if (!token) {
        setForbidden(true);
        setLoading(false);

        return;
      }

      try {
        setLoading(true);
        setError(null);
        setForbidden(false);

        const result =
          await loadTrack(
            jobId,
            token,
          );

        if (cancelled) {
          return;
        }

        setData(result);

        setJobType(
          result.defaults.job_type,
        );

        setResume(
          result.defaults.resume,
        );

        setStatus(
          result.defaults.status,
        );

        setNotes(
          result.defaults.notes ?? "",
        );
      } catch (err) {
        if (!cancelled) {
          if (
            err instanceof ApiError
            && err.status === 403
          ) {
            setForbidden(true);
            setError(null);
          } else {
            setError(
              err instanceof Error
                ? err.message
                : "Failed to load job.",
            );
          }
        }
      } finally {
        if (!cancelled) {
          setLoading(false);
        }
      }
    }

    void load();

    return () => {
      cancelled = true;
    };
  }, [
    jobId,
    token,
  ]);


  // ===========================================================================
  // Submit
  // ===========================================================================

  async function handleSubmit(
    event: FormEvent<HTMLFormElement>,
  ) {
    event.preventDefault();

    if (!token) {
      setForbidden(true);

      return;
    }

    if (jobType === null) {
      setError(
        "Please select a job type before submitting.",
      );

      return;
    }

    try {
      setSubmitting(true);
      setError(null);

      const result =
        await submitTrack(
          jobId,
          token,
          {
            job_type: jobType,
            resume,
            status,
            notes:
              notes.trim() || null,
          },
        );

      setNotionUrl(
        result.notion_page_url,
      );

      setSuccess(true);
    } catch (err) {
      if (
        err instanceof ApiError
        && err.status === 403
      ) {
        setForbidden(true);
        return;
      }

      setError(
        err instanceof Error
          ? err.message
          : "Failed to submit application.",
      );
    } finally {
      setSubmitting(false);
    }
  }


  // ===========================================================================
  // Forbidden
  // ===========================================================================

  if (forbidden) {
    return (
      <ForbiddenPage />
    );
  }


  // ===========================================================================
  // Loading
  // ===========================================================================

  if (loading) {
    return (
      <main className="page">
        <div className="shell state-shell">
          Loading job...
        </div>
      </main>
    );
  }


  // ===========================================================================
  // Load failure
  // ===========================================================================

  if (!data) {
    return (
      <main className="page">
        <div className="shell state-shell error-text">
          {error ?? "Job not found."}
        </div>
      </main>
    );
  }


  // ===========================================================================
  // Success
  // ===========================================================================

  if (success) {
    return (
      <main className="page">
        <div className="shell">
          <header className="header">
            <div className="brand">
              JOBALERT
            </div>

            <h1>
              Application Tracked
            </h1>

            <div className="job-id">
              job #{data.job_id}
            </div>
          </header>

          <div className="content">
            <div className="success-panel">
              <div className="success-icon">
                ✓
              </div>

              <h2>
                Saved successfully
              </h2>

              <p>
                <strong>
                  {data.company}
                </strong>

                <br />

                {data.title}
              </p>

              {notionUrl && (
                <a
                  href={notionUrl}
                  target="_blank"
                  rel="noreferrer"
                  className="button button-secondary"
                >
                  Open in Notion ↗
                </a>
              )}
            </div>
          </div>
        </div>
      </main>
    );
  }


  // ===========================================================================
  // Track form
  // ===========================================================================

  return (
    <main className="page">
      <div className="shell">

        <header className="header">
          <div className="brand">
            JOBALERT
          </div>

          <h1>
            Track Application
          </h1>

          <div className="job-id">
            job #{data.job_id}
          </div>
        </header>


        <div className="content">
          <section className="job-card">
            <div className="company">
              {data.company}
            </div>

            <div className="position">
              {data.title}
            </div>

            {data.location && (
              <div className="location">
                {data.location}
              </div>
            )}

            <div className="links">
              <a
                href={data.linkedin_url}
                target="_blank"
                rel="noreferrer"
              >
                LinkedIn ↗
              </a>

              {data.application_url && (
                <a
                  href={data.application_url}
                  target="_blank"
                  rel="noreferrer"
                >
                  Application ↗
                </a>
              )}
            </div>
          </section>


          <form
            className="form"
            onSubmit={handleSubmit}
          >
            <div className="section-title">
              APPLICATION
            </div>


            <label className="field">
              <span>
                Type
              </span>

              <select
                value={jobType ?? ""}
                onChange={(event) => {
                  const value =
                    event.target.value;

                  setJobType(
                    value === ""
                      ? null
                      : value as JobType,
                  );

                  if (
                    value !== ""
                    && error ===
                      "Please select a job type before submitting."
                  ) {
                    setError(null);
                  }
                }}
              >
                {JOB_TYPES.map(
                  (option) => (
                    <option
                      value={option.value}
                      key={
                        option.value
                        || "not-specified"
                      }
                    >
                      {option.label}
                    </option>
                  ),
                )}
              </select>
            </label>


            <label className="field">
              <span>
                Resume
              </span>

              <select
                value={resume}
                onChange={(event) =>
                  setResume(
                    event.target.value as ResumeType,
                  )
                }
              >
                {RESUME_TYPES.map(
                  (value) => (
                    <option
                      value={value}
                      key={value}
                    >
                      {value}
                    </option>
                  ),
                )}
              </select>
            </label>


            <label className="field">
              <span>
                Status
              </span>

              <select
                value={status}
                onChange={(event) =>
                  setStatus(
                    event.target.value as ApplicationStatus,
                  )
                }
              >
                {STATUS_VALUES.map(
                  (value) => (
                    <option
                      value={value}
                      key={value}
                    >
                      {value}
                    </option>
                  ),
                )}
              </select>
            </label>


            <label className="field">
              <span>
                Notes

                <small>
                  OPTIONAL
                </small>
              </span>

              <textarea
                value={notes}
                rows={5}
                maxLength={4000}
                placeholder="Add a note..."
                onChange={(event) =>
                  setNotes(
                    event.target.value,
                  )
                }
              />
            </label>


            {error && (
              <div className="error-box">
                {error}
              </div>
            )}


            <button
              type="submit"
              className="button button-primary"
              disabled={submitting}
            >
              {submitting
                ? "Submitting..."
                : "Submit Application"}
            </button>
          </form>
        </div>


        <footer className="footer">
          JobAlert · Application Tracking Portal
        </footer>
      </div>
    </main>
  );
}