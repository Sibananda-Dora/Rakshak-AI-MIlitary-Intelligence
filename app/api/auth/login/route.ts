import { NextResponse } from "next/server";
import { cookies } from "next/headers";

export async function POST(req: Request) {
  try {
    const { armyId, password } = await req.json();

    // MOCK AUTHENTICATION (Database Removed)
    if (armyId !== "admin" || password !== "password") {
       return NextResponse.json(
        { error: "Incorrect password" },
        { status: 400 }
      );
    }

    // Fake JWT for now
    const token = "dummy_jwt_token_here";

    // 🔥 FIX — MUST AWAIT cookies()
    const cookieStore = await cookies();
    cookieStore.set("token", token, {
      httpOnly: true,
      secure: process.env.NODE_ENV === "production",
      sameSite: "lax",
      path: "/",
      maxAge: 60 * 60 * 24 * 7, // 7 days
    });

    return NextResponse.json({
      message: "Login successful",
      user: { armyId: armyId },
    });

  } catch (error) {
    return NextResponse.json({ error: "Server Error" }, { status: 500 });
  }
}
