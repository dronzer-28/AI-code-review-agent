import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import Link from "next/link";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "AI PR Review Agent",
  description: "Dashboard for the AI-powered PR code review agent",
};

const NAV_LINKS = [
  { href: "/", label: "Dashboard" },
  { href: "/hitl", label: "HITL Queue" },
  { href: "/economics", label: "Economics" },
];

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-gray-50 text-gray-900">
        {/* Top header bar */}
        <header className="bg-gray-900 text-white px-6 py-3 flex items-center gap-4 shadow-md z-10">
          <span className="font-bold text-lg tracking-tight">
            AI PR Review Agent
          </span>
          <span className="text-gray-500 text-sm hidden sm:block">
            Code intelligence dashboard
          </span>
        </header>

        <div className="flex flex-1 overflow-hidden">
          {/* Sidebar */}
          <aside className="w-52 shrink-0 bg-gray-800 text-gray-200 flex flex-col pt-6">
            <nav className="flex flex-col gap-1 px-3">
              {NAV_LINKS.map(({ href, label }) => (
                <Link
                  key={href}
                  href={href}
                  className="flex items-center gap-2 px-3 py-2 rounded-md text-sm font-medium text-gray-300 hover:bg-gray-700 hover:text-white transition-colors"
                >
                  {label}
                </Link>
              ))}
            </nav>
          </aside>

          {/* Main content */}
          <main className="flex-1 overflow-auto p-6">{children}</main>
        </div>
      </body>
    </html>
  );
}
