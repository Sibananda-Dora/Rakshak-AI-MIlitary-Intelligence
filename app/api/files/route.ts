import { NextResponse } from "next/server";
import path from "path";
import fs from "fs/promises";

export async function GET(req: Request) {
  try {
    const { searchParams } = new URL(req.url);
    const type = searchParams.get("type");

    const processedDir = path.join(process.cwd(), "model", "data", "processed");
    
    // Ensure directory exists
    try {
      await fs.access(processedDir);
    } catch {
      return NextResponse.json({ files: [] });
    }

    const allFiles = await fs.readdir(processedDir);
    const fileStats = await Promise.all(
      allFiles.map(async (filename) => {
        const filePath = path.join(processedDir, filename);
        const stats = await fs.stat(filePath);
        return {
          filename,
          lastModified: stats.mtime.toISOString(),
          size: stats.size,
        };
      })
    );

    const filteredFiles = fileStats.filter(f => {
      const ext = path.extname(f.filename).toLowerCase();
      if (type === "image") return [".jpg", ".jpeg", ".png", ".bmp", ".gif"].includes(ext);
      if (type === "video") return [".mp4", ".avi", ".mov", ".mkv", ".webm"].includes(ext);
      if (type === "audio") return [".mp3", ".wav", ".flac", ".m4a", ".ogg"].includes(ext);
      if (type === "text") return [".txt", ".pdf", ".csv", ".md"].includes(ext);
      return true;
    });

    const mockFiles = filteredFiles.map(f => ({
      key: `processed/${f.filename}`,
      // We'll need a way to serve these. For now, we'll return a relative path or a specialized route
      url: `/api/files/serve?file=${encodeURIComponent(f.filename)}`,
      lastModified: f.lastModified
    }));

    return NextResponse.json({ files: mockFiles });
  } catch (error) {
    console.error("Error fetching files:", error);
    return NextResponse.json({ error: "Failed to fetch files" }, { status: 500 });
  }
}