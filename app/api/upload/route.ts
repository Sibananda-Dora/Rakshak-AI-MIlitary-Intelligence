import { NextResponse } from "next/server";
import path from "path";
import fs from "fs/promises";

export async function POST(req: Request) {
  try {
    const formData = await req.formData();
    const file = formData.get("file") as File;

    if (!file) {
      return NextResponse.json({ error: "No file uploaded" }, { status: 400 });
    }

    const bytes = await file.arrayBuffer();
    const buffer = Buffer.from(bytes);

    // Path to model/data/incoming
    const incomingDir = path.join(process.cwd(), "model", "data", "incoming");
    
    // Ensure directory exists
    await fs.mkdir(incomingDir, { recursive: true });

    const filePath = path.join(incomingDir, file.name);
    await fs.writeFile(filePath, buffer);

    console.log(`File saved to ${filePath}`);

    return NextResponse.json({ 
      success: true, 
      message: "File uploaded successfully to incoming directory",
      filename: file.name
    });

  } catch (error) {
    console.error("UPLOAD ERROR:", error);
    return NextResponse.json(
      { error: "Upload failed" },
      { status: 500 }
    );
  }
}

export async function GET() {
   return NextResponse.json({ ok: true, mode: "local-filesystem" });
}
