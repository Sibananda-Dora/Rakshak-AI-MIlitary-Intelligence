"use client";

import { useState, useEffect } from "react";

interface ConfirmationModalProps {
  isOpen: boolean;
  filename: string;
  fileType: string;
  threatScore?: number;
  onConfirm: () => Promise<void>;
  onCancel: () => void;
  isBulk?: boolean;
  fileCount?: number;
}

export default function ConfirmationModal({
  isOpen,
  filename,
  fileType,
  threatScore,
  onConfirm,
  onCancel,
  isBulk = false,
  fileCount = 0,
}: ConfirmationModalProps) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [confirmText, setConfirmText] = useState("");
  const [error, setError] = useState<string | null>(null);

  // Reset state when modal opens/closes
  useEffect(() => {
    if (!isOpen) {
      setIsDeleting(false);
      setConfirmText("");
      setError(null);
    }
  }, [isOpen]);

  if (!isOpen) return null;

  const handleConfirm = async () => {
    // Validate bulk deletion confirmation text
    if (isBulk && confirmText !== "DELETE ALL") {
      setError('Please type "DELETE ALL" to confirm');
      return;
    }

    setIsDeleting(true);
    setError(null);

    try {
      await onConfirm();
      // Success - modal will be closed by parent component
    } catch (err) {
      setError(err instanceof Error ? err.message : "Deletion failed");
      setIsDeleting(false);
    }
  };

  const isHighRisk = threatScore !== undefined && threatScore > 0.6;
  const canConfirm = isBulk ? confirmText === "DELETE ALL" : true;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center">
      {/* Backdrop */}
      <div
        className="absolute inset-0 bg-black/70 backdrop-blur-sm"
        onClick={isDeleting ? undefined : onCancel}
      />

      {/* Modal */}
      <div className="relative bg-gradient-to-br from-[#0A111D] to-[#0C1626] border-2 border-red-900/50 rounded-xl shadow-2xl max-w-md w-full mx-4 p-6">
        {/* Header */}
        <div className="flex items-center gap-3 mb-4">
          <span className="material-symbols-outlined text-3xl text-red-500">
            {isBulk ? "delete_sweep" : "warning"}
          </span>
          <h2 className="text-xl font-bold text-red-400">
            {isBulk ? "DELETE ALL FILES?" : "Delete Intelligence File?"}
          </h2>
        </div>

        {/* Divider */}
        <div className="h-px bg-red-900/30 mb-4" />

        {/* Content */}
        <div className="space-y-4 text-sm text-gray-300">
          {isBulk ? (
            // Bulk deletion content
            <>
              <p className="text-base font-semibold text-red-300">
                You are about to delete:
              </p>
              <ul className="space-y-1 ml-4">
                <li>• {fileCount} processed intelligence files</li>
                <li>• All analysis results</li>
                <li>• All intelligence memory</li>
                <li>• Reset threat assessment to 0%</li>
              </ul>

              <div className="bg-red-950/30 border border-red-900/50 rounded p-3 mt-4">
                <p className="text-red-400 font-semibold text-xs">
                  ⚠️ THIS ACTION CANNOT BE UNDONE
                </p>
              </div>

              <div className="mt-4">
                <label className="block text-xs text-gray-400 mb-2">
                  To confirm, type <span className="font-mono font-bold text-red-400">DELETE ALL</span> below:
                </label>
                <input
                  type="text"
                  value={confirmText}
                  onChange={(e) => setConfirmText(e.target.value)}
                  placeholder="Type here..."
                  disabled={isDeleting}
                  className="w-full px-3 py-2 bg-black/40 border border-gray-700 rounded text-white placeholder-gray-600 focus:outline-none focus:border-red-500 disabled:opacity-50"
                />
              </div>
            </>
          ) : (
            // Single file deletion content
            <>
              <div className="space-y-2">
                <div>
                  <span className="text-gray-500">Filename:</span>{" "}
                  <span className="font-mono text-white">{filename}</span>
                </div>
                <div>
                  <span className="text-gray-500">Type:</span>{" "}
                  <span className="capitalize text-white">{fileType}</span>
                </div>
                {isHighRisk && threatScore !== undefined && (
                  <div className="bg-red-950/30 border border-red-900/50 rounded p-2 mt-2">
                    <span className="text-gray-500">Threat Score:</span>{" "}
                    <span className="font-bold text-red-400">
                      {(threatScore * 100).toFixed(0)}% (High Risk)
                    </span>
                  </div>
                )}
              </div>

              <div className="mt-4">
                <p className="text-gray-400 mb-2">This will permanently delete:</p>
                <ul className="space-y-1 ml-4 text-gray-400">
                  <li>✓ The processed file</li>
                  <li>✓ Analysis results (JSON)</li>
                  <li>✓ Intelligence memory (embeddings)</li>
                  <li>✓ Will trigger threat assessment recalculation</li>
                </ul>
              </div>

              <div className="bg-yellow-950/20 border border-yellow-900/50 rounded p-3 mt-4">
                <p className="text-yellow-400 text-xs">
                  ⚠️ This action cannot be undone
                </p>
              </div>
            </>
          )}

          {/* Error message */}
          {error && (
            <div className="bg-red-950/50 border border-red-900 rounded p-3 mt-4">
              <p className="text-red-400 text-xs">{error}</p>
            </div>
          )}
        </div>

        {/* Actions */}
        <div className="flex gap-3 mt-6">
          <button
            onClick={onCancel}
            disabled={isDeleting}
            className="flex-1 px-4 py-2 bg-gray-800 hover:bg-gray-700 text-gray-300 rounded transition disabled:opacity-50 disabled:cursor-not-allowed"
          >
            Cancel
          </button>
          <button
            onClick={handleConfirm}
            disabled={isDeleting || !canConfirm}
            className="flex-1 px-4 py-2 bg-red-600 hover:bg-red-700 text-white rounded transition disabled:opacity-50 disabled:cursor-not-allowed flex items-center justify-center gap-2"
          >
            {isDeleting ? (
              <>
                <span className="material-symbols-outlined text-sm animate-spin">
                  sync
                </span>
                Deleting...
              </>
            ) : (
              <>
                <span className="material-symbols-outlined text-sm">delete</span>
                {isBulk ? "Confirm Deletion" : "Delete File"}
              </>
            )}
          </button>
        </div>
      </div>
    </div>
  );
}
