"use client"

import Link from "next/link";
import { useState } from "react";

// Components
import ImageAgent from "../components/imageAgent";
import VideoAgent from "../components/videoAgent"
import AudioAgent from "../components/audioAgent";
import TextAgent from "../components/textAgent";

// Sidebar Data Feeds
import ImageData from "../components/imageData";
import VideoData from "../components/videoData";
import TextData from "../components/textData";
import AudioData from "../components/audioData";
import Aggrigator from "../components/aggregator"; // Keeping your spelling
import BulkDeleteButton from "../components/BulkDeleteButton";

import bgImg from "../../public/bgImg.jpg"

export default function Home() {

  // 1. STATE: Track when the last upload started for each type
  const [uploadTimes, setUploadTimes] = useState({
    image: 0,
    video: 0,
    audio: 0,
    text: 0
  });

  // 2. STATE: Track upload progress
  const [isUploading, setIsUploading] = useState(false);
  const [uploadProgress, setUploadProgress] = useState({ current: 0, total: 0 });

  // 3. HELPER: Determine file category based on MIME type
  const getFileType = (file: File): "image" | "video" | "audio" | "text" => {
    if (file.type.startsWith("image/")) return "image";
    if (file.type.startsWith("video/")) return "video";
    if (file.type.startsWith("audio/")) return "audio";
    return "text"; // Default to text for .txt, .csv, .json, etc.
  };

  return (
    <div className="w-full h-full flex text-white">
      {/* LEFT SIDEBAR */}
      <aside
        style={{
          backgroundImage: `url(${bgImg.src})`,
          backgroundSize: "auto",
          backgroundRepeat: "repeat",
          backgroundPosition: "center",
        }}
        className="w-80 border-r border-[#1E2A3E] p-2 flex flex-col gap-4 overflow-y-scroll custom-scroll"
      >
        <h2 className="text-xl font-semibold tracking-wide">
          DATA SOURCES
        </h2>

        <div className="bg-[#111413] p-4 rounded-xl mt-5">
          <p className="text-sm opacity-70 mb-2">UPLOAD TO DATABASE</p>

          <div className="flex gap-2">
            {/* Upload Button */}
            <label
              htmlFor="fileUpload"
              className={`
                flex-1
                inline-flex items-center justify-center gap-2
                bg-[#1A2333] hover:bg-[#1F2A3D]
                text-white px-4 py-2 
                rounded-lg cursor-pointer
                border border-[#2A3A55]
                transition-all duration-200
                shadow-[0_0_10px_rgba(0,0,0,0.3)]
                ${isUploading ? 'opacity-50 cursor-not-allowed' : ''}
              `}
            >
              <span className={`material-symbols-outlined ${isUploading ? 'animate-spin' : ''}`}>
                {isUploading ? 'sync' : 'upload'}
              </span>
              {isUploading ? 'Uploading...' : 'Upload Files'}
            </label>

            {/* Delete All Button - Inline */}
            <button
              onClick={() => {
                // Trigger bulk delete modal
                const event = new CustomEvent('open-bulk-delete');
                window.dispatchEvent(event);
              }}
              disabled={isUploading}
              className="
                px-3 py-2
                bg-red-900/30 hover:bg-red-800/50
                border border-red-700
                text-red-300 hover:text-red-200
                rounded-lg
                transition-all
                flex items-center gap-1
                disabled:opacity-50 disabled:cursor-not-allowed
              "
              title="Delete all files"
            >
              <span className="material-symbols-outlined text-base">delete_sweep</span>
            </button>
          </div>

          {/* Upload Progress Bar */}
          {isUploading && (
            <div className="mt-3">
              <div className="flex justify-between text-xs text-gray-400 mb-1">
                <span>Uploading files...</span>
                <span>{uploadProgress.current} / {uploadProgress.total}</span>
              </div>
              <div className="w-full h-2 bg-gray-800 rounded-full overflow-hidden">
                <div 
                  className="h-full bg-blue-500 transition-all duration-300"
                  style={{ width: `${(uploadProgress.current / uploadProgress.total) * 100}%` }}
                />
              </div>
            </div>
          )}

          <input
            id="fileUpload"
            type="file"
            multiple
            className="hidden"
            onChange={async (e: React.ChangeEvent<HTMLInputElement>) => {
              const fileList = e.target.files;
              if (!fileList || fileList.length === 0) return;

              const files = Array.from(fileList);
              setIsUploading(true);
              setUploadProgress({ current: 0, total: files.length });

              console.log(`📂 Uploading ${files.length} file(s)...`);

              // Upload all files sequentially
              for (let i = 0; i < files.length; i++) {
                const file = files[i];
                const category = getFileType(file);
                
                console.log(`📤 [${i + 1}/${files.length}] Uploading: ${file.name} (${category})`);
                
                // Update upload time for this category
                setUploadTimes(prev => ({
                  ...prev,
                  [category]: Date.now()
                }));

                try {
                  // Upload the file
                  const form = new FormData();
                  form.append("file", file);

                  const res = await fetch("/api/upload", {
                    method: "POST",
                    body: form,
                  });

                  const data = await res.json();
                  
                  if (data.success) {
                    console.log(`✅ [${i + 1}/${files.length}] Uploaded: ${file.name}`);
                    
                    // Notify UI of new file
                    if (typeof window !== "undefined") {
                      const eventName = category === "image" ? "images-updated" : 
                                       category === "video" ? "video-updated" :
                                       category === "audio" ? "audio-updated" : "texts-updated";
                      
                      window.dispatchEvent(
                        new CustomEvent(eventName, { detail: { key: data.filename } })
                      );
                    }
                  } else {
                    console.error(`❌ [${i + 1}/${files.length}] Failed: ${file.name}`);
                  }
                } catch (error) {
                  console.error(`❌ [${i + 1}/${files.length}] Error uploading ${file.name}:`, error);
                }

                // Update progress
                setUploadProgress({ current: i + 1, total: files.length });
              }

              // Reset upload state
              setIsUploading(false);
              console.log(`✅ All ${files.length} file(s) uploaded successfully!`);
              
              // Reset file input
              e.target.value = '';
            }}
          />
        </div>
       
        {/* Bulk Delete Button - Invisible component, controlled by event */}
        <BulkDeleteButton
          onDeleteSuccess={() => {
            // Trigger a page reload or refetch all data
            window.location.reload();
          }}
        />

        <TextData />        
        <ImageData /> 
        <AudioData />
        <VideoData />

      </aside>


      {/* MAIN CONTENT */}
      <main className="flex-1 overflow-y-auto custom-scroll bg-[#202222]">
        <div
          style={{
            backgroundImage: `url(${bgImg.src})`,
            backgroundSize: "auto",
            backgroundRepeat: "repeat",
            backgroundPosition: "center",
          }}
          className="pt-3 pb-0.5 text-center">
          <h1 className="text-3xl font-bold tracking-wide mb-6">TACTICAL ANALYSIS STREAM</h1>
        </div>

        <div className="space-y-8">

          {/* 3. PASS THE UPLOAD TIME TO EACH AGENT */}
          
          {/* TEXT AGENT */}
          <TextAgent uploadTime={uploadTimes.text} />
          
          {/* IMAGE AGENT */}
          <ImageAgent uploadTime={uploadTimes.image} />


          {/* AUDIO AGENT */}
          <AudioAgent uploadTime={uploadTimes.audio} />

          {/* VIDEO AGENT */}
          <VideoAgent uploadTime={uploadTimes.video} />

        </div>
      </main>

      {/* RIGHT PANEL */}
      <aside
        style={{
          backgroundImage: `url(${bgImg.src})`,
          backgroundSize: "auto",
          backgroundRepeat: "repeat",
          backgroundPosition: "center",
        }}
        className="w-80 border-l border-[#1E2A3E] p-4 flex flex-col overflow-y-auto custom-scroll bg-[#202222]">
        <h2 className="text-xl font-semibold tracking-wide ">INTELLIGENCE SUMMARY</h2>

        <Aggrigator />

      </aside>

    </div>
  );
}