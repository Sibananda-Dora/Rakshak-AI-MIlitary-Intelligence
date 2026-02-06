"use client";

import useSWR from "swr";
import Link from "next/link";

type FileItem = { key?: string; url?: string; lastModified?: string | null };

const fetcher = (url: string) => fetch(url).then((res) => res.json());

export default function RecentResourcesPage() {
  const { data: imageData } = useSWR("/api/files?type=image", fetcher);
  const { data: videoData } = useSWR("/api/files?type=video", fetcher);
  const { data: audioData } = useSWR("/api/files?type=audio", fetcher);
  const { data: textData } = useSWR("/api/files?type=text", fetcher);

  const allFiles = [
    ...(imageData?.files?.map((f: FileItem) => ({ ...f, type: 'image' })) || []),
    ...(videoData?.files?.map((f: FileItem) => ({ ...f, type: 'video' })) || []),
    ...(audioData?.files?.map((f: FileItem) => ({ ...f, type: 'audio' })) || []),
    ...(textData?.files?.map((f: FileItem) => ({ ...f, type: 'pdf' })) || []),
  ];

  // Group resources by type
  const groupedResources = allFiles.reduce((acc: Record<string, any[]>, resource) => {
    if (!acc[resource.type]) acc[resource.type] = [];
    acc[resource.type].push(resource);
    return acc;
  }, {});

  return (
    <div className="p-6 bg-[#05080F] min-h-screen text-[#D8DFEA] -mt-[70px] pt-[100px]">
      <div className="flex justify-between items-center mb-8">
        <h1 className="text-4xl font-bold text-[#4CC9FF] drop-shadow-[0_0_5px_#4CC9FF]">Recent Resources</h1>
        <Link href="/home" className="px-4 py-2 bg-[#0A1220] border border-[#1A2A40] rounded hover:bg-[#111B2F] transition flex items-center gap-2">
          <span className="material-symbols-outlined">home</span>
          <span>Home</span>
        </Link>
      </div>

      {allFiles.length === 0 && (
        <div className="text-center py-20 opacity-60">
           <span className="material-symbols-outlined text-4xl mb-2">inventory_2</span>
           <p>No processed resources found in the database.</p>
        </div>
      )}

      {Object.keys(groupedResources).map((type) => (
        <div key={type} className="mb-12">
          <h2 className="text-2xl font-semibold mb-6 capitalize border-b border-[#1C2F4A] pb-2 text-[#9FD7FF]">{type}s</h2>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-3 lg:grid-cols-4 gap-6">
            {groupedResources[type].map((res) => {
              const filename = res.key?.split('/').pop();
              const detailHref = type === 'pdf' ? `/text?key=${encodeURIComponent(res.key)}` : `/${type}?key=${encodeURIComponent(res.key)}`;
              
              return (
                <div
                  key={res.key}
                  className="bg-[#0A111D] p-4 rounded-xl border border-[#1C2F4A] shadow-lg hover:border-[#3FA0FF] transition-all group"
                >
                  <Link href={detailHref} className="block mb-3 font-semibold text-sm truncate text-[#D6E6F6] hover:text-blue-300" title={filename}>
                    {filename}
                  </Link>

                  {/* Preview */}
                  <div className="w-full h-40 bg-black/40 rounded overflow-hidden mb-3 border border-white/5">
                    {type === "image" && (
                      <img src={res.url} alt={filename} className="w-full h-full object-cover group-hover:scale-110 transition duration-300" />
                    )}
                    {type === "video" && (
                      <video className="w-full h-full object-cover">
                        <source src={res.url} type="video/mp4" />
                      </video>
                    )}
                    {type === "audio" && (
                      <div className="w-full h-full flex items-center justify-center">
                        <span className="material-symbols-outlined text-4xl text-blue-400">audiotrack</span>
                      </div>
                    )}
                    {type === "pdf" && (
                      <div className="w-full h-full flex items-center justify-center">
                        <span className="material-symbols-outlined text-4xl text-orange-400">description</span>
                      </div>
                    )}
                  </div>
                  
                  <div className="text-[10px] opacity-40">
                    Modified: {new Date(res.lastModified).toLocaleString()}
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      ))}
    </div>
  );
}
