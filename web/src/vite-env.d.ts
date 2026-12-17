/// <reference types="vite/client" />

interface TwitterWidgets {
  widgets: {
    load: (el?: HTMLElement) => Promise<unknown>;
  };
}

declare global {
  interface Window {
    twttr?: TwitterWidgets;
  }
}

export {};
