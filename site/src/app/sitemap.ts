import type { MetadataRoute } from 'next';

export default function sitemap(): MetadataRoute.Sitemap {
  const host = process.env.VERCEL_PROJECT_PRODUCTION_URL;
  return [{ url: host ? `https://${host}/` : 'http://localhost:3000/', priority: 1 }];
}
