import { MetadataRoute } from 'next'

export default function robots(): MetadataRoute.Robots {
  const baseUrl = process.env.NEXT_PUBLIC_SITE_URL || 'http://localhost:3000'

  return {
    rules: {
      userAgent: '*',
      allow: '/',
      disallow: [
        '/api/',
        '/admin/',
        // The admin dashboard (#120). No trailing slash, so it also covers /mission-control itself.
        '/mission-control',
      ],
    },
    sitemap: `${baseUrl}/sitemap.xml`,
  }
}
