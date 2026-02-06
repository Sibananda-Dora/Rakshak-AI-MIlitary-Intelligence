import uvicorn

if __name__ == "__main__":
    uvicorn.run(
        "api:app",
        host="127.0.0.1",
        port=8000,
        reload=True,
        # Explicitly tell Uvicorn to ignore these folders
        reload_excludes=["data/*", ".venv/*", "*/__pycache__/*"]
    )