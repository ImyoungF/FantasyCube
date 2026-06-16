import { create } from 'zustand';

export const usePipelineStore = create((set) => ({
  steps: [],
  running: false,
  currentStep: -1,
  
  addStep: (tool) => set(state => ({
    steps: [...state.steps, { ...tool, params: {} }]
  })),
  
  removeStep: (idx) => set(state => ({
    steps: state.steps.filter((_, i) => i !== idx)
  })),
  
  moveStep: (from, to) => set(state => {
    const steps = [...state.steps];
    const [item] = steps.splice(from, 1);
    steps.splice(to, 0, item);
    return { steps };
  }),
  
  updateStepParam: (idx, key, value) => set(state => ({
    steps: state.steps.map((s, i) => 
      i === idx ? { ...s, params: { ...s.params, [key]: value } } : s
    )
  })),
  
  clear: () => set({ steps: [], running: false, currentStep: -1 }),
  setRunning: (v) => set({ running: v }),
  setCurrentStep: (v) => set({ currentStep: v }),
}));
