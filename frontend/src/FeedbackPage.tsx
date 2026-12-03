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
  loadFeedback,
  submitFeedback,
  type FeedbackCategory,
  type FeedbackData,
} from "./api";


interface Props {
  jobId: number;
}


const FEEDBACK_OPTIONS: Array<{
  value: FeedbackCategory;
  label: string;
}> = [
  {
    value: "wrong_recommendation",
    label: "Wrong recommendation",
  },
  {
    value: "wrong_resume",
    label: "Wrong resume",
  },
  {
    value: "hard_blocker",
    label: "Hard blocker missed",
  },
  {
    value: "job_expired",
    label: "Job expired / unavailable",
  },
  {
    value: "wrong_job_type",
    label: "Wrong job type",
  },
  {
    value: "wrong_work_mode",
    label: "Wrong work mode",
  },
  {
    value: "other",
    label: "Other",
  },
];


export default function FeedbackPage({
  jobId,
}: Props) {
  const [searchParams] =
    useSearchParams();

  const token =
    searchParams.get("token");


  const [data, setData] =
    useState<FeedbackData | null>(null);

  const [category, setCategory] =
    useState<FeedbackCategory>(
      "wrong_recommendation",
    );

  const [comment, setComment] =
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
          await loadFeedback(
            jobId,
            token,
          );

        if (!cancelled) {
          setData(result);
        }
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

    try {
      setSubmitting(true);
      setError(null);

      await submitFeedback(
        jobId,
        token,
        {
          category,
          comment:
            comment.trim() || null,
        },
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
          : "Failed to submit feedback.",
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
              Feedback Submitted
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
                Feedback saved
              </h2>

              <p>
                <strong>
                  {data.company}
                </strong>

                <br />

                {data.title}
              </p>
            </div>
          </div>
        </div>
      </main>
    );
  }


  // ===========================================================================
  // Feedback form
  // ===========================================================================

  return (
    <main className="page">
      <div className="shell">

        <header className="header">
          <div className="brand">
            JOBALERT
          </div>

          <h1>
            Job Feedback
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


          <section className="context-card">
            <div className="context-row">
              <span>
                RECOMMENDATION
              </span>

              <strong>
                {data.recommendation}
              </strong>
            </div>

            <div className="context-row">
              <span>
                RESUME
              </span>

              <strong>
                {data.resume}
              </strong>
            </div>

            <div className="reason">
              {data.reason}
            </div>
          </section>


          <form
            className="form"
            onSubmit={handleSubmit}
          >
            <div className="section-title">
              FEEDBACK
            </div>


            <label className="field">
              <span>
                Issue
              </span>

              <select
                value={category}
                onChange={(event) =>
                  setCategory(
                    event.target.value as FeedbackCategory,
                  )
                }
              >
                {FEEDBACK_OPTIONS.map(
                  (option) => (
                    <option
                      value={option.value}
                      key={option.value}
                    >
                      {option.label}
                    </option>
                  ),
                )}
              </select>
            </label>


            <label className="field">
              <span>
                Details

                <small>
                  OPTIONAL
                </small>
              </span>

              <textarea
                value={comment}
                rows={6}
                maxLength={4000}
                placeholder="What was wrong?"
                onChange={(event) =>
                  setComment(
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
                : "Submit Feedback"}
            </button>
          </form>
        </div>


        <footer className="footer">
          JobAlert · Feedback
        </footer>
      </div>
    </main>
  );
}