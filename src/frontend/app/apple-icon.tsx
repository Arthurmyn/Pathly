import { ImageResponse } from "next/og";

// Home-screen icon (iOS and others that do not use the SVG favicon): the Pathly logo as a PNG.
export const size = { width: 180, height: 180 };
export const contentType = "image/png";

export default function AppleIcon() {
  return new ImageResponse(
    (
      <div style={{ width: "100%", height: "100%", display: "flex", background: "hsl(231, 100%, 64%)" }}>
        <svg width="180" height="180" viewBox="0 0 26 26">
          <path d="M6 18c4 0 3-8 7-8s3 5 7 5" fill="none" stroke="#ffffff" strokeWidth="2" strokeLinecap="round" />
          <circle cx="6" cy="18" r="2" fill="#ffffff" />
          <circle cx="20" cy="15" r="2" fill="#ffffff" />
        </svg>
      </div>
    ),
    size,
  );
}
