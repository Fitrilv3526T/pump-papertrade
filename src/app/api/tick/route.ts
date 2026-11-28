import { NextRequest, NextResponse } from "next/server";
import { spawn } from "node:child_process";
import path from "node:path";

export const dynamic = "force-dynamic";
export const maxDuration = 300;

const ROOT = process.env.PT_ROOT || process.cwd();

export async function POST(req: NextRequest) {
  return new Promise<NextResponse>((resolve) => {
    const py = spawn(
      "python3",
      [path.join(ROOT, "engine", "run_tick.py"), "--json"],
      { cwd: ROOT, env: { ...process.env, PT_ROOT: ROOT } }
    );
    let out = "";
    let err = "";
    const timer = setTimeout(() => py.kill("SIGKILL"), 240000);
    py.stdout.on("data", (d: Buffer) => (out += d.toString()));
    py.stderr.on("data", (d: Buffer) => (err += d.toString()));
    py.on("error", (e: Error) => {
      clearTimeout(timer);
      resolve(NextResponse.json(
        { ok: false, error: `spawn failed: ${e.message}` }, { status: 500 }));
    });
    py.on("close", (code: number | null) => {
      clearTimeout(timer);
      try {
        const parsed = JSON.parse(out.trim().split("\n").pop() || "{}");
        resolve(NextResponse.json(parsed));
      } catch {
        resolve(NextResponse.json(
          { ok: false, error: (err || out || `exit ${code}`).slice(-400) }, { status: 200 }));
      }
    });
  });
}
