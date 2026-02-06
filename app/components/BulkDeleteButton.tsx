"use client";

import { useState, useEffect } from "react";
import ConfirmationModal from "./ConfirmationModal";

interface BulkDeleteButtonProps {
  onDeleteSuccess?: () => void;
}

export default function BulkDeleteButton({
  onDeleteSuccess,
}: BulkDeleteButtonProps) {
  const [isModalOpen, setIsModalOpen] = useState(false);
  const [fileCount, setFileCount] = useState(0);
  const [showToast, setShowToast] = useState(false);
  const [toastMessage, setToastMessage] = useState("");
  const [toastType, setToastType] = useState<"success" | "error">("success");

  // Listen for custom event to open modal
  useEffect(() => {
    const handleOpenModal = () => {
      setIsModalOpen(true);
    };

    window.addEventListener('open-bulk-delete', handleOpenModal);
    return () => window.removeEventListener('open-bulk-delete', handleOpenModal);
  }, []);

  // Fetch file count when modal is about to open
  useEffect(() => {
    if (isModalOpen) {
      fetchFileCount();
    }
  }, [isModalOpen]);

  const fetchFileCount = async () => {
    try {
      const response = await fetch("http://localhost:8000/files/count");
      const data = await response.json();
      if (data.success) {
        setFileCount(data.count);
      }
    } catch (error) {
      console.error("Failed to fetch file count:", error);
      setFileCount(0);
    }
  };

  const handleBulkDelete = async () => {
    try {
      const response = await fetch("http://localhost:8000/files?bulk=true", {
        method: "DELETE",
      });

      const data = await response.json();

      if (data.success) {
        // Show success toast
        setToastMessage(
          `Successfully deleted ${data.deleted.files} file(s) and all associated data`
        );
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
        throw new Error(data.error || "Bulk deletion failed");
      }
    } catch (error) {
      // Show error toast
      setToastMessage(
        error instanceof Error ? error.message : "Failed to delete files"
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
      {/* Confirmation Modal - No visible button, triggered by event */}
      <ConfirmationModal
        isOpen={isModalOpen}
        filename="" // Not used for bulk
        fileType="image" // Not used for bulk
        onConfirm={handleBulkDelete}
        onCancel={() => setIsModalOpen(false)}
        isBulk={true}
        fileCount={fileCount}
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
