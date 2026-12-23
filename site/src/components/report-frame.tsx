'use client';

import Image from 'next/image';
import { useState } from 'react';
import poster from '../../public/report-poster.jpg';

export function ReportFrame() {
  const [open, setOpen] = useState(false);
  if (open) return <iframe className="report" src="/report" title="Sambuk Energy report, running in NusaBI" />;
  return (
    <div className="poster">
      <div className="buttons">
        <button type="button" className="button solid here" onClick={() => setOpen(true)}>
          Open it on this page
        </button>
        <a className="button" href="/report">
          Open it full screen
        </a>
      </div>
      <Image src={poster} alt="First page of the report: unit cost, production, on-time delivery and a waterfall of what went over budget in March 2026" sizes="(max-width: 1296px) 100vw, 1180px" placeholder="blur" />
    </div>
  );
}
