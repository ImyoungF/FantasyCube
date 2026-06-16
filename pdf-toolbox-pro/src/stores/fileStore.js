import { create } from 'zustand';

export const useFileStore = create((set) => ({
  files: [],
  activeFile: null,
  processing: false,
  
  addFiles: (newFiles) => set(state => ({
    files: [...state.files, ...newFiles.map(f => ({
      id: crypto.randomUUID(),
      file: f,
      name: f.name,
      size: f.size,
      pages: null,
      thumbnail: null,
    }))],
    activeFile: state.activeFile || 0,
  })),
  
  removeFile: (id) => set(state => {
    const files = state.files.filter(f => f.id !== id);
    return { files, activeFile: files.length ? 0 : null };
  }),
  
  clearFiles: () => set({ files: [], activeFile: null }),
  
  setActiveFile: (id) => set({ activeFile: id }),
  
  setProcessing: (v) => set({ processing: v }),

  updateFile: (id, data) => set(state => ({
    files: state.files.map(f => f.id === id ? {...f, ...data} : f)
  })),
}));
