"use client";

import { useState } from "react";
import ConfirmationModal from "./ConfirmationModal";

interface DeleteButtonProps {
  filename: string;
  fileType: "image" | "video" | "audio" | "text";
  threatScore?: number;
  onDeleteSuccess?: () => void;
}

export default function DeleteButton({
  filename,
  fileType,
  threatScore,
  onDeleteSuccess,
}: DeleteButtonProps) {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [showToast, setShowToast] = useState(false);
  const [toastMessage, setToastMessage] = useState("");
  const [toastType, setToastType] = useState<"success" | "error">("success");

  const handleDelete = async () => {
    try {
      const response = await fetch(
        `http://localhost:8000/files?filename=${encodeURIComponent(filename)}`,
        {
          method: "DELETE",
        }
      );

      const data = await response.json();

      if (data.success) {
        // Show success toast
        setToastMessage(`Successfully deleted ${filename}`);
        setToastType("success");
        setShowToast(true);

        // Close modal
        setIsModalOpen(false);

        // Call success callback
        if (onDeleteSuccess) {
          onDeleteSuccess();
        }

        // Hide toast after 5 seconds
        setTimeout(() => setShowToast(false), 5000);
      } else {
        throw new Error(data.error || "Deletion failed");
      }
    } catch (error) {
      // Show error toast
      setToastMessage(
        error instanceof Error ? error.message : "Failed to delete file"
      );
      setToastType("error");
      setShowToast(true);

      // Hide toast after 5 seconds
      setTimeout(() => setShowToast(false), 5000);

      throw error; // Re-throw to let modal handle it
    }
  };

  return (
    <>
      {/* Delete Button */}
      <button
        onClick={() => setIsModalOpen(true)}
        className="
          flex items-center gap-1 px-3 py-1.5
          bg-red-900/20 hover:bg-red-900/40
          border border-red-800/50 hover:border-red-700
          text-red-400 hover:text-red-300
          rounded transition-all
          text-sm
        "
        title="Delete file"
      >
        <span className="material-symbols-outlined text-base">delete</span>
        <span>Delete</span>
      </button>

      {/* Confirmation Modal */}
      <ConfirmationModal
        isOpen={isModalOpen}
        filename={filename}
        fileType={fileType}
        threatScore={threatScore}
        onConfirm={handleDelete}
        onCancel={() => setIsModalOpen(false)}
      />

      {/* Toast Notification */}
      {showToast && (
        <div className="fixed bottom-4 right-4 z-50 animate-slide-up">
          <div
            className={`
              px-4 py-3 rounded-lg shadow-lg border
              flex items-center gap-3 min-w-[300px]
              ${
                toastType === "success"
                  ? "bg-green-900/90 border-green-700 text-green-100"
                  : "bg-red-900/90 border-red-700 text-red-100"
              }
            `}
          >
            <span className="material-symbols-outlined">
              {toastType === "success" ? "check_circle" : "error"}
            </span>
            <span className="flex-1 text-sm">{toastMessage}</span>
            <button
              onClick={() => setShowToast(false)}
              className="text-white/70 hover:text-white"
            >
              <span className="material-symbols-outlined text-sm">close</span>
            </button>
          </div>
        </div>
      )}
    </>
  );
}
