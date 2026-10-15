import Quickstart from '../../../pages/landing/Quickstart';
import { PageHeader } from '../ui';

const LINKS = [
  { title: 'API reference', text: 'Every endpoint, field and error code.', href: 'https://api.aerrand.com/docs' },
  { title: 'Verify webhook signatures', text: 'Check the Aerrand-Signature header in a few lines.', href: 'https://api.aerrand.com/docs#webhooks' },
  { title: 'Errors and retries', text: 'What 401, 402, 409, 412 and 429 mean and what to do.', href: 'https://api.aerrand.com/docs#errors' },
  { title: 'Test mode', text: 'Move a test aerrand through each status without a driver.', href: 'https://api.aerrand.com/docs#test-mode' },
];

export default function DocsPage() {
  return (
    <>
      <PageHeader title="Docs" description="Everything you need to book your first delivery from code." />

      <div className="db-docs">
        <section className="db-card">
          <div className="db-card-head">
            <h2>Quickstart</h2>
          </div>
          <ol className="db-quick">
            <li>Create a test key on the API keys page.</li>
            <li>Ask for a quote, then book with the quote ID.</li>
            <li>Add a webhook and watch the test delivery move.</li>
          </ol>
          <div className="db-docs-code">
            <Quickstart />
          </div>
        </section>

        <ul className="db-doc-links">
          {LINKS.map((l) => (
            <li key={l.title}>
              <a href={l.href} target="_blank" rel="noreferrer" className="db-card db-doc-link">
                <strong>{l.title}</strong>
                <span>{l.text}</span>
              </a>
            </li>
          ))}
        </ul>
      </div>
    </>
  );
}
