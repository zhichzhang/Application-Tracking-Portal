interface Props {
  message?: string;
}


export default function ForbiddenPage({
  message = "You do not have permission to access this page.",
}: Props) {
  return (
    <main className="page">
      <div className="shell">
        <header className="header">
          <div className="brand">
            JOBALERT
          </div>

          <h1>
            Access Denied
          </h1>

          <div className="job-id">
            HTTP 403
          </div>
        </header>

        <div className="content">
          <div className="forbidden-panel">
            <div className="forbidden-code">
              403
            </div>

            <h2>
              Forbidden
            </h2>

            <p>
              {message}
            </p>

            <div className="forbidden-hint">
              Please use the private link provided
              by JobAlert.
            </div>
          </div>
        </div>

        <footer className="footer">
          JobAlert · Private Portal
        </footer>
      </div>
    </main>
  );
}