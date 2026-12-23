import type { Metadata } from 'next';
import { Bottom, Top } from '@/components/top';
import { LINKEDIN, inRepo } from '@/lib/data';

export const metadata: Metadata = {
  title: 'A note for the hiring team at Crescent Petroleum',
  description: 'What this work sample has to do with the data analyst opening in Sharjah.',
  robots: { index: false, follow: false },
};

const NEWS_2024 = 'https://news.sap.com/mena/2024/09/crescent-petroleum-extends-sap-deployment/';
const NEWS_2020 = 'https://news.sap.com/mena/2020/03/sap-powers-crescent-petroleums-digital-transformation/';

const ROWS: Array<[known: string, here: string, href: string, question: string]> = [
  ['Upstream hydrocarbon accounting, with mass balancing, runs in S/4HANA.', 'A daily balance of twelve meters that names the one that drifts.', '/#operations', 'Which corrections in the balance are still made by hand, and who signs them?'],
  ['Deferment management came with the second phase.', 'Every deferred barrel is tied to a maintenance order and valued per day.', '/#order', 'Can you link a deferred barrel to the purchase order it waited for?'],
  ['Plant maintenance and procurement went live together in the first phase.', 'A forecast of critical spares, which only works with both.', '/#procurement', 'How far do planners trust the required date on a reservation?'],
  ['Trucking connects loading docks, SAP MII and invoicing.', 'Truck tickets mirrored into Fabric and compared with the plant meters.', inRepo('microsoft-fabric/open_mirroring.py'), 'Where would a difference between the dock and the invoice show up today?'],
  ['HSE was part of the first phase.', 'Near misses with a band for chance, next to TRIR.', '/#hse', 'Do managers read one month as a trend?'],
  ['The roll-out covered the UAE and the Kurdistan Region of Iraq.', 'Three company codes in dirhams and dollars, converted once and checked every night.', '/#break', 'Is the group currency taken from SAP, or computed after extraction?'],
];

export default function Crescent() {
  return (
    <>
      <Top />
      <main id="main">
        <section className="note">
          <div className="wrap">
            <h1>A note for the hiring team at Crescent Petroleum</h1>
            <div className="letter">
              <p>
                You are looking for a data analyst in Sharjah who can take a number from SAP to a dashboard and stand behind it. I built this work sample for that opening. The company in it is invented. What I know about your systems comes from two public
                pages, one from <a href={NEWS_2020}>March 2020</a> and one from <a href={NEWS_2024}>September 2024</a>, and I used them to decide what was worth building.
              </p>
            </div>
            <div className="numbers wide-table" tabIndex={0} role="region" aria-label="Public facts, the matching part of this work sample, and a question">
              <table>
                <thead>
                  <tr>
                    <th scope="col">What is public</th>
                    <th scope="col">What this work sample has for it</th>
                    <th scope="col">What I would ask you</th>
                  </tr>
                </thead>
                <tbody>
                  {ROWS.map(([known, here, href, question]) => (
                    <tr key={known}>
                      <td>{known}</td>
                      <td>
                        <a href={href}>{here}</a>
                      </td>
                      <td>{question}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="split even">
              <div className="stack">
                <h2>If you have ten minutes</h2>
                <ol className="steps">
                  <li>
                    <a href="/#break">Break the data</a> and watch which rule stops it. Two minutes.
                  </li>
                  <li>
                    <a href="/#role">Read the role table</a>. It follows your job description and says how far each part was tested. Three minutes.
                  </li>
                  <li>
                    <a href={inRepo('docs/decisions/001-extraction-path.md')}>Read the decision on extraction</a>. It covers the end of ODP over RFC for other vendors on 31 December 2026, in case one of your pipelines still depends on it. Five minutes.
                  </li>
                </ol>
              </div>
              <div className="stack">
                <h2>Where I come from</h2>
                <p>
                  My background is official statistics. For more than ten years I have worked at Statistics Indonesia, where a number needs a definition, an owner and a reconciliation before it is published. My work on SAP and Fabric is in this repository, and
                  the main page says openly what has not run on a real system.
                </p>
                <p>I would be glad to walk you through any part of it, or to be wrong about one of the questions above.</p>
                <div className="buttons">
                  <a className="button solid" href={LINKEDIN}>
                    Write to me on LinkedIn
                  </a>
                  <a className="button" href="/">
                    See the whole work sample
                  </a>
                </div>
              </div>
            </div>
          </div>
        </section>
      </main>
      <Bottom />
    </>
  );
}
