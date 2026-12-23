import { GITHUB, REPO } from '@/lib/data';

export function Top() {
  return (
    <header className="top">
      <div className="wrap">
        <strong>
          <a href="/">Barata Amrin</a>
        </strong>
        <nav aria-label="Main">
          <a href="/#role">The role</a>
          <a href="/#order">The order</a>
          <a href="/#break">Break the data</a>
          <a href="/#report">Live report</a>
          <a href={REPO}>Code</a>
          <a href="/#contact">Contact</a>
        </nav>
      </div>
    </header>
  );
}

export function Bottom() {
  return (
    <footer className="bottom">
      <div className="wrap">
        <p>
          Sambuk Energy, its people and its data are invented. This site has no connection with SAP, Microsoft, Snowflake or any energy company, and their product names belong to them. Built by Barata Amrin with Claude as pair programmer.{' '}
          <a href={GITHUB}>github.com/barata90</a>
        </p>
      </div>
    </footer>
  );
}
