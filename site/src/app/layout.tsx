import type { Metadata, Viewport } from 'next';
import localFont from 'next/font/local';
import type { ReactNode } from 'react';
import './globals.css';

const archivo = localFont({
  src: '../../node_modules/@fontsource-variable/archivo/files/archivo-latin-standard-normal.woff2',
  weight: '100 900',
  declarations: [{ prop: 'font-stretch', value: '62% 125%' }],
  variable: '--font-archivo',
  display: 'swap',
  fallback: ['Arial', 'sans-serif'],
});
const typewriter = localFont({
  src: '../../node_modules/@fontsource-variable/martian-mono/files/martian-mono-latin-standard-normal.woff2',
  weight: '100 800',
  declarations: [{ prop: 'font-stretch', value: '75% 112.5%' }],
  variable: '--font-typed',
  display: 'swap',
  fallback: ['Courier New', 'monospace'],
});

const base = process.env.VERCEL_PROJECT_PRODUCTION_URL ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}` : 'http://localhost:3000';
const title = 'Wellhead to boardroom: one late order, followed from SAP to the board report';
const description = 'A work sample by Barata Amrin for SAP S/4HANA, Datasphere, Microsoft Fabric, Power BI and Power Automate. Fictional gas company, real code, live report.';

export const metadata: Metadata = {
  metadataBase: new URL(base),
  title: { default: title, template: '%s | Wellhead to boardroom' },
  description,
  authors: [{ name: 'Barata Amrin', url: 'https://github.com/barata90' }],
  openGraph: { title, description, type: 'website', siteName: 'Wellhead to boardroom', locale: 'en_US' },
  twitter: { card: 'summary_large_image', title, description },
};
export const viewport: Viewport = { themeColor: '#fff4b0', colorScheme: 'light' };

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={`${archivo.variable} ${typewriter.variable}`}>
      <body>
        <a className="skip" href="#main">
          Skip to the content
        </a>
        {children}
      </body>
    </html>
  );
}
