import { NextResponse } from "next/server";

export async function POST(req: Request) {
  try {
    console.log("Signup API hit"); // Debug

    const { armyId, militaryEmail, password } = await req.json();

    if (!armyId || !militaryEmail || !password) {
      return NextResponse.json({ error: "Missing required fields" }, { status: 400 });
    }

    // MOCK SIGNUP (Database Removed)
    // In a real app without DB, we can't really "create" a user, 
    // so we just return success.
    
    return NextResponse.json(
      { message: "Signup successful", user: { armyId, militaryEmail } },
      { status: 201 }
    );
  } catch (error) {
    console.error("SIGNUP ERROR:", error); // Shows error in terminal
    return NextResponse.json({ error: "Server error" }, { status: 500 });
  }
}
