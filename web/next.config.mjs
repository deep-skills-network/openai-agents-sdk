// Static export: the build is plain HTML/JS that S3 + CloudFront can serve (ADR-0008).
// So there is no Next.js server, no middleware and no server-side auth here. The page signs
// in with Clerk in the browser and sends the session token to FastAPI, which makes every
// access decision (ADR-0006, ADR-0007).
/** @type {import('next').NextConfig} */
const nextConfig = {
  output: "export",
  reactStrictMode: true,
  poweredByHeader: false,
  images: { unoptimized: true },
};

export default nextConfig;
