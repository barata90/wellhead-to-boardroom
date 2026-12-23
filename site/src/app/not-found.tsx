import { Bottom, Top } from '@/components/top';

export default function NotFound() {
  return (
    <>
      <Top />
      <main id="main">
        <section className="note">
          <div className="wrap stack">
            <h1>This page was never ordered</h1>
            <p className="lead">The address does not exist on this site. The work sample starts on the first page.</p>
            <p>
              <a className="button solid" href="/">
                Go to the first page
              </a>
            </p>
          </div>
        </section>
      </main>
      <Bottom />
    </>
  );
}
