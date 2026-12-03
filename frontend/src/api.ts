const API_BASE_URL =
  import.meta.env.VITE_API_BASE_URL ||
  "http://localhost:8001";


export type JobType =
  | "NG"
  | "Intern"
  | "Non-NG";


export type ResumeType =
  | "AI Backend"
  | "Backend"
  | "AI Fullstack"
  | "Fullstack";


export type ApplicationStatus =
  | "Applied"
  | "Wishlist"
  | "Assessment Received"
  | "Assessment Completed"
  | "Interview Scheduling"
  | "Interview Scheduled"
  | "Interview Completed"
  | "Rejected"
  | "Withdraw"
  | "Offer";


export type FeedbackCategory =
  | "wrong_recommendation"
  | "wrong_resume"
  | "hard_blocker"
  | "job_expired"
  | "wrong_job_type"
  | "wrong_work_mode"
  | "other";


/* ==========================================================================
   Errors
   ========================================================================== */

export class ApiError extends Error {
  readonly status: number;

  constructor(
    status: number,
    message: string,
  ) {
    super(message);

    this.name = "ApiError";
    this.status = status;
  }
}


/* ==========================================================================
   Types
   ========================================================================== */

export interface TrackData {
  job_id: number;

  company: string;
  title: string;
  location: string | null;

  linkedin_url: string;
  application_url: string | null;

  defaults: {
    job_type: JobType | null;
    resume: ResumeType;
    status: ApplicationStatus;
    notes: string | null;
  };
}


export interface TrackSubmitResult {
  application_id: string;
  job_id: number;
  status: string;
  notion_page_url: string | null;
}


export interface FeedbackData {
  job_id: number;

  company: string;
  title: string;
  location: string | null;

  recommendation: string;
  resume: string;
  reason: string;

  linkedin_url: string;
  application_url: string | null;
}


export interface FeedbackSubmitResult {
  feedback_id: string;
  job_id: number;
  category: string;
}


/* ==========================================================================
   URL
   ========================================================================== */

function buildUrl(
  path: string,
  token: string,
): string {
  const url = new URL(
    path,
    API_BASE_URL,
  );

  url.searchParams.set(
    "token",
    token,
  );

  return url.toString();
}


/* ==========================================================================
   Request
   ========================================================================== */

async function request<T>(
  path: string,
  token: string,
  options?: RequestInit,
): Promise<T> {
  const response = await fetch(
    buildUrl(
      path,
      token,
    ),
    {
      ...options,

      headers: {
        "Content-Type": "application/json",
        ...(options?.headers ?? {}),
      },
    },
  );

  if (!response.ok) {
    let message =
      `Request failed (${response.status}).`;

    try {
      const body = await response.json();

      if (
        body
        && typeof body.detail === "string"
      ) {
        message = body.detail;
      }
    } catch {
      // Keep the default error.
    }

    throw new ApiError(
      response.status,
      message,
    );
  }

  return response.json();
}


/* ==========================================================================
   Track
   ========================================================================== */

export function loadTrack(
  jobId: number,
  token: string,
): Promise<TrackData> {
  return request(
    `/api/jobs/${jobId}/track`,
    token,
  );
}


export function submitTrack(
  jobId: number,
  token: string,
  body: {
    job_type: JobType;
    resume: ResumeType;
    status: ApplicationStatus;
    notes: string | null;
  },
): Promise<TrackSubmitResult> {
  return request(
    `/api/jobs/${jobId}/track`,
    token,
    {
      method: "POST",

      body: JSON.stringify(body),
    },
  );
}


/* ==========================================================================
   Feedback
   ========================================================================== */

export function loadFeedback(
  jobId: number,
  token: string,
): Promise<FeedbackData> {
  return request(
    `/api/jobs/${jobId}/feedback`,
    token,
  );
}


export function submitFeedback(
  jobId: number,
  token: string,
  body: {
    category: FeedbackCategory;
    comment: string | null;
  },
): Promise<FeedbackSubmitResult> {
  return request(
    `/api/jobs/${jobId}/feedback`,
    token,
    {
      method: "POST",

      body: JSON.stringify(body),
    },
  );
}